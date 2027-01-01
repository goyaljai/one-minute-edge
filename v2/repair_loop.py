"""At most two proposal attempts. Failed proposals never buy another review."""
from copy import deepcopy
import shutil
import subprocess
from time import time

from agent import AgentUnavailable
from comparison import blind, decide, eligible, select_target
from display import validate_edits
from jobs import read, write, render_fingerprint, status
from repair_history import LIMIT, RETRY_SECONDS, digest, ids, record, recover, restore, retry_allowed, retryable, snapshot
from screening import combine, grade, legacy
from mechanics import signals

ERRORS=(ValueError,RuntimeError,KeyError,OSError,subprocess.SubprocessError)


def evaluate(job,config,pack,invoke):
    """At most one critic call for each fingerprint. Benchmarks are a separate command."""
    index,pages=pack
    folder=job/"visual-review"
    saved=read(pages[0].parent/"pixels.json")
    key=render_fingerprint(job,config)
    pid=saved["pixels"]
    files=sorted(folder.glob("round-*.json"))
    for item in files:
        r=read(item)
        if r["digest"]==key:
            # A deferred job can span a release. Compare both previews under
            # today's mechanical checks without replacing the recorded review.
            placement=job/"placements.json"
            if "kinds" in r and placement.is_file() and "observations" in read(placement):
                prior=labeled(r)
                known={(f["sceneId"],f["category"]) for f in prior["findings"] if f["severity"]!="minor"}
                extra=[f for f in signals(job,index)["findings"] if (f["sceneId"],f["category"]) not in known]
                if extra:
                    updated=combine(prior,extra,index)
                    return dict(r,assessment=legacy(updated),kinds=[f["category"] for f in updated["findings"]])
            return r
    # Technical and storyboard checks run before any critic sees a candidate.
    from quality import inspect_plan
    errors=inspect_plan(read(job/"scenes.json"),read(job/"placements.json") if (job/"placements.json").exists() else {})
    if errors:
        raise ValueError("; ".join(errors))
    answer=grade(config,job,index,pages,invoke)
    result=dict(digest=key,pixels=pid,assessment=legacy(answer),
                kinds=[x.get("category","other") for x in answer["findings"]],scenePixels=saved["scenes"])
    write(folder/f"round-{len(files)}.json",result)
    return result


def labeled(saved):
    result=deepcopy(saved["assessment"])
    for f,k in zip(result["findings"],saved.get("kinds",[])):
        f["category"]=k
    return result


def stage(job,config,proposal,movie,acquire):
    previous={r["slot"]:r for r in read(job/"direction.json").get("resources",[])}
    for resource in proposal.get("resources",[]):
        slot=resource["slot"]
        if previous.get(slot)==resource:
            continue
        pinned=job/"assets"/slot
        excluded=[]
        if (pinned/"asset.json").exists():
            excluded=[read(pinned/"asset.json").get("hash")]
            shutil.rmtree(pinned)
        (job/f"asset-review-{slot}.json").unlink(missing_ok=True)
        acquire(config,job,{k:v for k,v in resource.items() if k!="kind"},kind=resource["kind"],
                excluded=excluded,repair=True)
        if read(pinned/"asset.json").get("fallback"):
            raise ValueError(f"Replacement artwork {slot} did not pass independent review")
    write(job/"direction.json",proposal)
    write(job/"scenes.json",movie)
    write(job/"placements.json",proposal["placements"])


def run(job,config,render,inspect,invoke,*,pack,repair,acquire):
    folder=job/"visual-review"
    folder.mkdir(exist_ok=True,mode=0o700)
    recover(job)
    status(job,"visual_review","Reviewing rendered evidence before export")
    original=pack(job)
    best=evaluate(job,config,original,invoke)
    feedback=""
    previous=None
    for n in range(1,LIMIT+1):
        path=folder/f"attempt-{n}.json"
        if path.exists():
            previous=read(path)
            feedback=previous["reason"]
            continue
        if previous and not retry_allowed(previous):
            break
        target=select_target(labeled(best))
        if not target or target["severity"]=="minor":
            break
        # Make the debit durable before calling the model. Recovery keeps this slot used.
        entry=dict(attempt=n,target=target,baseline=ids(job),fingerprint=best["digest"],
                   baselinePixels=best.get("pixels"),previewStarted=False,previewCompleted=False)
        record(path,entry,"in progress","Requesting a bounded proposal")
        status(job,"visual_review",f"Repair {n} of {LIMIT} · {target['sceneId']}")
        archive=None
        outcome="proposal failed"
        keep=False
        timeout=None
        phase="proposal"
        try:
            before=read(job/"scenes.json")
            proposal,movie=repair(job,config,best["assessment"],original[1],invoke,feedback)
            validate_edits(before,movie,proposal["placements"])
            from quality import inspect_plan
            problems=inspect_plan(movie,proposal["placements"])
            if problems:
                raise ValueError("; ".join(problems))
            entry["proposed"]=dict(storyboard=digest(movie),direction=digest(proposal),placements=digest(proposal["placements"]))
            other=[read(p) for p in folder.glob("attempt-*.json") if p!=path]
            duplicate=next((a for a in other if a.get("proposed")==entry["proposed"] and a.get("previewStarted")),None)
            if duplicate:
                outcome="no change"
                raise ValueError("Same proposal already tried. "+duplicate["reason"])
            if proposal==read(job/"direction.json") and movie==before:
                outcome="no change"
                raise ValueError("Proposal leaves the approved direction and storyboard identical")
            archive=snapshot(job,n)
            outcome="preview rolled back"
            phase="artwork"
            stage(job,config,proposal,movie,acquire)
            phase="preview"
            entry["previewStarted"]=True
            record(path,entry,"in progress","Checking the candidate render")
            status(job,"previewing","Measuring repaired scenes")
            render(job,config,"preflight")
            entry["previewCompleted"]=True
            inspect(job,config)
            candidate=pack(job)
            visual=read(candidate[1][0].parent/"pixels.json")
            key=render_fingerprint(job,config)
            entry.update(candidateFingerprint=key,candidatePixels=visual["pixels"])
            if key==best["digest"] or visual["pixels"]==best.get("pixels"):
                outcome="no change"
                raise ValueError("Unchanged fingerprint or rendered evidence. Change the displayed object or its state")
            if best.get("scenePixels",{}).get(target["sceneId"])==visual["scenes"].get(target["sceneId"]):
                outcome="no change"
                raise ValueError(f"The targeted scene {target['sceneId']} is visually unchanged")
            if any(a.get("candidatePixels")==visual["pixels"] or a.get("candidateFingerprint")==key
                   for a in other):
                outcome="no change"
                raise ValueError("These preview frames were already rejected. Use a materially different repair")
            # Do not expose the candidate until both orders have been decided.
            phase="review"
            reviewed=evaluate(job,config,candidate,invoke)
            allow,reason=eligible(labeled(best),labeled(reviewed),target)
            if allow:
                phase="comparison"
                votes=blind(config,original,candidate,target,invoke)
                entry["votes"]=votes
                allow,reason=decide(votes)
            if allow:
                outcome="accepted"
                best=reviewed
                original=candidate
                keep=True
                feedback=""
            else:
                outcome="rejected as worse"
                feedback=reason
                entry["candidateFindings"]=reviewed["assessment"]["findings"]
        except ERRORS as exc:
            reason=str(exc) or type(exc).__name__
            if isinstance(exc,(AgentUnavailable,TimeoutError,subprocess.TimeoutExpired)):
                outcome="unavailable"
                if isinstance(exc,AgentUnavailable):
                    category=exc.category
                    if n<LIMIT and retryable(category):
                        entry["retryAfter"]=time()+RETRY_SECONDS
                else:
                    # Existing service timeout handling already pauses the worker queue.
                    category="timeout"
                    reason=f"The {phase} request timed out."
                    timeout=TimeoutError(reason)
                entry["failure"]=dict(stage=phase,category=category)
            elif "No visible correction" in reason:
                outcome="no change"
            feedback=reason
        if not keep and archive:
            restore(job,archive)
            if render_fingerprint(job,config)!=entry["fingerprint"]:
                raise ValueError("Rollback could not restore the approved inputs")
        write(folder/"index.json",original[0])
        record(path,entry,outcome,reason,retained=ids(job),retainedFingerprint=render_fingerprint(job,config))
        status(job,"visual_review",f"Repair {n} · {outcome}")
        if timeout:
            raise timeout
        previous=entry
    result=best["assessment"]
    final=render_fingerprint(job,config)
    write(job/"visual-verdict.json",dict(digest=final,passed=not any(f["severity"]!="minor" for f in result["findings"]),
        rounds=len(list(folder.glob("round-*.json"))),attempts=len(list(folder.glob("attempt-*.json"))),
        publication="owner review required",pixels=best.get("pixels"),assessment=result,
        **({"error":feedback} if feedback else {})))
    return result
