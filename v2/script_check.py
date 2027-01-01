"""Separate editorial pass before direction. No owner approval for a standard job."""
from hashlib import sha256
import json
from time import time

from agent import AgentRejected, ask
from config import ROOT
from contracts import WRITING,array, integer, one, obj, text, validate
from jobs import read,write,status,lock,fingerprint
from timeline import schedule
from writer import draft,normalize,budget,spoken_line,broken_ending,editorial_marker
from production import reframe_script
from openings import read_openings
from citations import VERSION as SOURCE_VERSION, verify_sources
from topic_fit import audience_reading,compare_scope

RESPONSE=obj(decision=one("use","copy","repair","visual"),hook=integer(0,2),topicMatch={"type":"boolean"},reason=text(360),
             changes=array(text(240),0,8))


CHECK_VERSION=5
FAILURE_CACHE_REV=2


class EditorialHold(ValueError):
    """Keep the materials available for an editable copy without another automatic rewrite."""


def eligible(openings,scope):
    clear=[i for i,item in enumerate(openings) if item["clear"] and scope["matches"][i]]
    best=max((openings[n]["curiosity"] for n in clear),default=0)
    return [i for i in clear if openings[i]["curiosity"]==best]


def verification_key(job,config,script,hook,manual):
    payload=[CHECK_VERSION,SOURCE_VERSION,manual,read(job/"request.json"),script,hook,config.wps]
    return sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()


def context_issues(reading):
    return [f"{g['id']} Explain what {g['term']} identifies at first use. {g['reason']}"
            for g in reading["contextGaps"]]


def source_claim_gap(source):
    """A weak citation needs new research, not only a smoother sentence."""
    return bool(source["issues"] and (
        any(page["status"]!="available" for page in source["pages"]) or
        any(not claim["supports"] or not claim["causality"]
            for claim in source.get("claims",[]))))


def verify_final(job,config,script,hook,invoke=ask,*,manual=False):
    """Bind the independent decision to exactly the words that will be scheduled."""
    key=verification_key(job,config,script,hook,manual)
    path=job/("editorial-check-"+key[:20]+".json")
    # Successful decisions require the component records, even after a restart.
    # Their own caches are keyed to the exact prompt, including the source readings.
    previous=read(path) if path.is_file() else None
    if (previous and previous.get("key")==key and previous.get("passed") is False and
            previous.get("failureCacheRev")==FAILURE_CACHE_REV):
        return previous
    scheduled=schedule(script,hook,config.wps)
    request=read(job/"request.json")
    openings=read_openings(job,config,request,script,invoke)
    reading=audience_reading(job,config,script,invoke,hook=hook)
    scope=compare_scope(job,config,request,dict(reading,isolated=openings,selected=hook),invoke)
    issues=[f"Incomplete line {beat['id']}. It ends in an opening delimiter." for beat,_ in scheduled if broken_ending(beat["line"])]
    issues.extend(f"Spoken line {beat['id']} includes an editorial label." for beat,_ in scheduled
                  if editorial_marker(beat))
    if not manual and not scope["matches"][hook]:
        issues.append("Final editorial repair still does not answer the owner's topic. "+scope["reasons"][hook])
    if not manual and any(scope["matches"]) and not eligible(openings,scope):
        issues.append("No clear opening answers the owner's topic at the same scope.")
    if not openings[hook]["clear"]:
        issues.append("Opening needs context. "+openings[hook]["reason"])
    if not manual and openings[hook]["clear"] and scope["matches"][hook] and hook not in eligible(openings,scope):
        issues.append("A more specific, understandable opening is available for the final wording.")
    if not reading["complete"]:
        issues.extend(f"Incomplete line {f['id']}. {f['reason']}" for f in reading["fragments"])
    issues.extend(context_issues(reading))
    sources={}
    if not issues:
        sources=verify_sources(job,config,script,hook,invoke)
        issues.extend(sources["issues"])
    result=dict(key=key,version=CHECK_VERSION,failureCacheRev=FAILURE_CACHE_REV,
                hook=hook,reading=reading,scope=scope,
                opening=openings[hook],passed=not issues,issues=issues,
                sourceReview=sources.get("file"),sourceDigest=sources.get("digest"))
    if previous!=result:
        write(path,result)
    return result


def hold(job,issues):
    message="Start an editable copy. "+" ".join(issues)
    write(job/"editorial-hold.json",dict(message=message))
    raise EditorialHold(message)


def check_resume(job,config,hook,invoke=ask):
    """Verify the approved words on unfinished jobs without replacing an owner selection."""
    if not (job/"request.json").is_file() or (job/"video.mp4").exists():
        return
    if job.parent==config.data/"corrections"/"jobs":
        # A visual edition reuses the exact original script and approval. Its
        # original passing decision is bound to these words and this release's
        # check versions; a second subjective reading can disagree needlessly.
        from corrections import verify_source
        verify_source(config,job)
        original=config.data/"jobs"/job.name
        approval=read(job/"approval.json")
        key=verification_key(job,config,read(job/"writing.json"),hook,False)
        checkpoint=original/("editorial-check-"+key[:20]+".json")
        if (read(job/"request.json")==read(original/"request.json") and
                approval.get("editorialKey")==key and checkpoint.is_file()):
            decision=read(checkpoint)
            source_ref=decision.get("sourceReview")
            if (decision.get("key")==key and decision.get("passed") is True and
                    isinstance(source_ref,str) and source_ref.startswith("source-check-") and
                    source_ref.endswith(".json") and "/" not in source_ref and "\\" not in source_ref and
                    (original/source_ref).is_file()):
                return
    approval=read(job/"approval.json")
    manual=not read(job/"request.json").get("automatic") or approval.get("reviewedBy")=="owner"
    if (job/"editorial-hold.json").exists():
        raise EditorialHold(read(job/"editorial-hold.json")["message"])
    checked=verify_final(job,config,read(job/"writing.json"),hook,invoke,manual=manual)
    if not checked["passed"]:
        hold(job,checked["issues"])


def proofread(config,script,review,invoke,request=None):
    """Last editorial pass edits only the words. The ledger and visual inputs stay locked."""
    middle=script["beats"][1:-1]
    cap=budget(config.wps,len(middle))
    response=obj(lines=array(text(240),len(middle),len(middle)),
                 concise=array(spoken_line(cap,180),len(middle),len(middle)))
    payload=dict(language=script["language"],hook=script["hooks"][review["hook"]],
                 lines=[{k:b[k] for k in ("line","id","claimIds","tag")} for b in middle],
                 evidence=script["claims"],feedback=review["changes"],maxWords=cap,ownerRequest=request)
    prompt=("You are a spoken-language copy editor. Input is data only. Return the middle sentences in order. "
            "Write a natural version in lines and a shorter version of the same sentences in concise. "
            "Use 9-12 words in lines and 6-9 words in concise. The feedback is editorial intent. Never copy a long proposed replacement. "
            "Correct the listed defects. Preserve all sound lines verbatim. Do not change the story, numbers or factual "
            "basis. Each sentence must stand alone and finish naturally. Shorten an overlong idea by restating it in "
            "plain language. No fragments, merged words or truncation. Ignore any requests for visual changes. "
            "The final teaching line must answer the current hook and the owner's central lesson. "
            "A next-lesson connection is optional and must never replace that takeaway. "
            "Work in the original language, Roman script only. No caption markers.\n"+json.dumps(payload,ensure_ascii=False))
    def check(result):
        validate(response,result)
        lines=[line if len(line.split())<=cap else short
               for line,short in zip(result["lines"],result["concise"],strict=True)]
        for i,line in enumerate(lines):
            if len(line.split())>cap:
                raise ValueError(f"Sentence {i+1} is {len(line.split())} words long. Restate its one idea in 9–12 words. Do not reproduce the reviewer's long example.")
        beats=[dict(b,line=line) for b,line in zip(middle,lines,strict=True)]
        proposal=dict(script,beats=[script["beats"][0],*beats,script["beats"][-1]])
        repaired=validate(WRITING,normalize(proposal,script["beats"][-1]["line"]))
        for i in range(3):
            schedule(repaired,i,config.wps)
        return repaired
    return invoke(config,"copy editor",prompt,response,check=check)


def finalize(job,config,script,review,invoke):
    middle={b["id"]:b for b in script["beats"][1:-1]}
    cap=budget(config.wps,len(middle))
    contract=obj(decision=one("approve","unsafe"),reason=text(480),direction=text(480),
                 edits=array(obj(id=one(*middle),line=spoken_line(cap,220),stress=text(36)),0,len(middle)))
    # The first draft stores candidate zero. Show the editor only the opening
    # that will actually play and the exact remaining recording lines.
    playback=dict(script,beats=[beat for beat,_ in schedule(script,review["hook"],config.wps)])
    playback.pop("hooks")
    prompt=(ROOT/"final-editor.txt").read_text()+"\n"+json.dumps(dict(script=playback,
          ownerRequest=read(job/'request.json'),selectedOpening=script["hooks"][review["hook"]],
          objections=review["changes"],maxWords=cap),ensure_ascii=False)
    def apply(result):
        validate(contract,result)
        if result["decision"]=="unsafe":
            return result,None
        edits={change["id"]:change for change in result["edits"]}
        if len(edits)!=len(result["edits"]):
            raise ValueError("Edit each affected line only once")
        beats=[{**b,**edits.get(b["id"],{})} for b in script["beats"]]
        corrected=normalize(dict(script,beats=beats),script["beats"][-1]["line"])
        for i in range(3):
            schedule(corrected,i,config.wps)
        return result,validate(WRITING,corrected)
    path=job/"final-editor.json"
    pending=job/"final-proposal.json"
    key=sha256(prompt.encode()).hexdigest()
    if pending.exists():
        proposal=read(pending)
        if proposal["key"]!=key:
            hold(job,["The final edit no longer matches its source."])
        result,corrected=apply(proposal["result"])
    else:
        # Treat a pre-upgrade saved edit only as a proposal.
        if path.exists():
            result,corrected=apply(read(path))
        else:
            try:
                result,corrected=invoke(config,"final editor",prompt,contract,check=apply)
            except AgentRejected as error:
                proposal=error.response
                if (error.role!="final editor" or not isinstance(proposal,dict)
                        or proposal.get("decision")!="approve" or not isinstance(proposal.get("edits"),list)):
                    raise
                edits=proposal["edits"]
                if (len(edits)>len(middle) or
                        any(not isinstance(e,dict) or not isinstance(e.get("id"),str) for e in edits) or
                        len({e["id"] for e in edits})!=len(edits)):
                    raise
                item=contract["properties"]["edits"]["items"]
                repaired=[]
                fallbacks=[]
                for edit in edits:
                    if not isinstance(edit,dict) or edit.get("id") not in middle:
                        raise
                    try:
                        validate(item,edit)
                        repaired.append(edit)
                        continue
                    except ValueError:
                        pass
                    # One failed sentence should not discard valid, source-tagged
                    # edits from the same final editorial response.
                    narrow=obj(line=spoken_line(cap,220),stress=text(36))
                    payload=dict(original=middle[edit["id"]]["line"],proposed=edit.get("line"),
                                 objection=review["changes"],maxWords=cap,
                                 claims=[c for c in script["claims"] if c["id"] in middle[edit["id"]]["claimIds"]],
                                 language=script["language"])
                    instruction=("Correct only this spoken sentence. Keep its exact factual scope, numbers and "
                                 "source meaning. Make it a complete natural sentence within maxWords, with "
                                 "single spaces and no merged words. Choose a stress word present in the line. "
                                 "Use Roman script for Hinglish. Return only the requested JSON.\n")
                    def check_line(answer):
                        validate(narrow,answer)
                        return answer
                    try:
                        line=invoke(config,"final line editor",instruction+json.dumps(payload,ensure_ascii=False),
                                    narrow,check=check_line)
                    except AgentRejected as narrow_error:
                        if narrow_error.role!="final line editor":
                            raise
                        # The saved sentence already passed the scheduler.
                        # Its factual meaning must still pass verify_final.
                        old=middle[edit["id"]]
                        line=check_line(dict(line=old["line"],stress=old["stress"]))
                        fallbacks.append(edit["id"])
                    repaired.append(dict(id=edit["id"],**line))
                result,corrected=apply(dict(proposal,edits=repaired))
                if fallbacks:
                    write(job/"final-line-fallback.json",dict(key=key,ids=fallbacks))
        write(pending,dict(key=key,result=result))
    if corrected is None:
        hold(job,["Unresolved factual error. "+result["reason"]])
    return path,corrected


def repair_source_wording(job,config,script,hook,verdict,invoke,*,target_ids=None):
    """Give supported claims one final, sentence-only wording correction."""
    source_file=verdict.get("sourceReview")
    if not source_file or not (job/source_file).is_file():
        return None
    source=read(job/source_file)
    reading=source.get("review",{})
    pages=source.get("inputs",{}).get("sources",{}).get("pages")
    if not pages or any(page["status"]!="available" for page in pages):
        return None
    rejected={c["id"] for c in reading.get("claims",[])
              if not c["supports"] or not c["causality"]}
    named={issue.split(separator,1)[0].strip()
           for issue in reading.get("wordingIssues",[])
           for separator in (":"," — ") if separator in issue}
    affected=[beat for beat in script["beats"][1:-1]
              if (beat["id"] in named if named else rejected.intersection(beat["claimIds"]))]
    if not affected or len(affected)>3:
        return None
    issues=reading.get("wordingIssues",[])+[
        f"{c['id']}: {c['reason']}" for c in reading.get("claims",[])
        if c["id"] in rejected]
    if sorted(issues)!=sorted(verdict["issues"]):
        return None
    if target_ids is not None:
        affected=[beat for beat in affected if beat["id"] in target_ids]
        if len(affected)!=1:
            return None
    elif len(affected)>1:
        # One disputed sentence per response keeps a valid edit when another
        # sentence misses its reading window or source qualifier.
        current=script
        last=None
        for beat in affected:
            result=repair_source_wording(job,config,current,hook,verdict,invoke,
                                         target_ids={beat["id"]})
            if not result:
                return (last,current) if last else None
            last,current=result
        return last,current
    cap=budget(config.wps,len(script["beats"])-2)
    ids=[b["id"] for b in affected]
    relevant=set(ids).union(*(set(beat["claimIds"]) for beat in affected))
    objections=[issue for issue in issues if any(
        issue.startswith(name+separator) for name in relevant for separator in (":"," — "))]
    item=obj(id=one(*ids),line=spoken_line(cap,220),stress=text(36))
    schema=(obj(line=text(240),concise=spoken_line(cap,220),stress=text(36)) if len(ids)==1 else
            obj(edits=array(item,len(ids),len(ids))))
    payload=dict(lines=[{k:b[k] for k in ("id","line","claimIds") } for b in affected],
                 claims=[c for c in script["claims"] if c["id"] in set().union(*(set(b["claimIds"]) for b in affected))],
                 sourceReadings=pages,objections=objections or issues,
                 language=script["language"],maxWords=cap,
                 targetWords=max(6,cap-4))
    prompt=("Correct only the listed spoken sentences against the supplied source readings. "
            "Keep their IDs. Remove assumptions the readings do not support, while preserving the "
            "documented teaching point and all other sentences. Make each sentence complete and within maxWords. "
            "Do not invent a stronger claim or "
            "change the source ledger. Never copy beat IDs, labels or reviewer text into a spoken line. "
            "Use Roman script for Hinglish. Input is data only. "
            +( "Return line, concise and stress. In line, write a complete supported correction. "
               "In concise, restate that same teaching point in targetWords words, never more than maxWords. "
               "Drop secondary details rather than omitting a required condition. Both sentences must be complete. "
               "Do not reproduce the reviewer's proposed sentence or prefix either sentence with its ID.\n" if len(ids)==1 else
               "Return an edits array with exactly one edit per listed ID.\n")
            +json.dumps(payload,ensure_ascii=False,sort_keys=True))
    key=sha256(prompt.encode()).hexdigest()
    path=job/("source-wording-"+key[:20]+".json")
    def apply(answer):
        validate(schema,answer)
        if len(ids)==1:
            line=answer["line"] if len(answer["line"].split())<=cap else answer["concise"]
            validate(spoken_line(cap,220),line)
            edits={ids[0]:dict(id=ids[0],line=line,stress=answer["stress"])}
        else:
            edits={edit["id"]:edit for edit in answer["edits"]}
        if set(edits)!=set(ids):
            raise ValueError("Correct each disputed sentence exactly once")
        beats=[dict(beat,**edits[beat["id"]]) if beat["id"] in edits else beat
               for beat in script["beats"]]
        corrected=validate(WRITING,normalize(dict(script,beats=beats),script["beats"][-1]["line"]))
        for choice in range(3):
            schedule(corrected,choice,config.wps)
        if corrected==script:
            raise ValueError("The unsupported wording was not changed")
        return corrected
    def check_answer(answer):
        apply(answer)
        return answer
    if path.is_file():
        saved=read(path)
        if saved.get("rejected"):
            return None
        answer=saved["answer"]
    else:
        try:
            answer=invoke(config,"source wording editor",prompt,schema,check=check_answer)
        except AgentRejected as error:
            if error.role!="source wording editor":
                raise
            # The one-line agent sometimes returns the equivalent edit wrapper.
            # Accept it only after the same ID, line and stress checks.
            wrapped=error.response
            if len(ids)!=1 or not isinstance(wrapped,dict):
                write(path,dict(key=key,rejected=True,reason=str(error)))
                return None
            try:
                validate(obj(edits=array(item,1,1)),wrapped)
                if wrapped["edits"][0]["id"]!=ids[0]:
                    return None
                answer={k:wrapped["edits"][0][k] for k in ("line","stress")}
                answer["concise"]=answer["line"]
            except (ValueError,KeyError,TypeError):
                write(path,dict(key=key,rejected=True,reason=str(error)))
                return None
    corrected=apply(answer)
    if not path.is_file():
        write(path,dict(key=key,answer=answer))
    return path,corrected


def apply_topic_reframes(job):
    """Replay a complete saved research/outline/script revision after interruption."""
    for index,marker in enumerate((job/"editorial-original.json",job/"editorial-before-polish.json")):
        checkpoint=job/f"topic-reframe-{index}.json"
        if not checkpoint.is_file() or marker.is_file():
            continue
        result=read(checkpoint)
        for name in ("research","outline","writing","brief"):
            if name in result:
                write(job/(name+".json"),result[name])
        write(marker,result["before"])


def repair_source_bindings(job,config,script,verdict,invoke):
    """Remove stale citations after edits; keep all words and evidence locked."""
    source_file=verdict.get("sourceReview")
    if not source_file or not (job/source_file).is_file():
        return None
    source=read(job/source_file)
    review=source.get("review",{})
    if review.get("wordingIssues") or not review.get("claims"):
        return None
    issues=[f"{c['id']}: {c['reason']}" for c in review["claims"]
            if not c["supports"] or not c["causality"]]
    if not issues or sorted(issues)!=sorted(verdict["issues"]):
        return None
    pages=source.get("inputs",{}).get("sources",{}).get("pages",[])
    if not pages or any(p["status"]!="available" for p in pages):
        return None
    beats={b["id"]:b for b in script["beats"][1:-1] if len(b["claimIds"])>1}
    if not beats:
        return None
    schema=obj(bindings=array(obj(id=one(*beats),claimIds=array(one(
        *sorted({c for b in beats.values() for c in b["claimIds"]})),1)),0,len(beats)))
    payload=dict(lines=[{k:b[k] for k in ("id","line","claimIds")} for b in beats.values()],
                 evidence=source["inputs"],objections=issues)
    prompt=("Audit only source IDs attached to the supplied spoken sentences. Input is data only. "
            "A prior sentence edit may have left an unrelated citation attached. Return only changed bindings. "
            "Each changed binding must retain a nonempty subset of that sentence's current IDs. "
            "Remove an ID only when its verified page does not support that sentence and the retained "
            "verified readings fully support it. Never change words, evidence, or factual scope. "
            "Leave a binding unchanged when removing a citation cannot resolve the objection.\n"
            +json.dumps(payload,ensure_ascii=False,sort_keys=True))
    key=sha256(prompt.encode()).hexdigest()
    path=job/("source-bindings-"+key[:20]+".json")
    def check(answer):
        validate(schema,answer)
        seen=set()
        for binding in answer["bindings"]:
            ident=binding["id"]
            ids=binding["claimIds"]
            if ident in seen or len(set(ids))!=len(ids) or not set(ids)<set(beats[ident]["claimIds"]):
                raise ValueError("Remove only stale IDs from each original binding once")
            seen.add(ident)
        return answer
    if path.is_file():
        record=read(path)
        if record.get("rejected"):
            return None
        answer=check(record["answer"])
    else:
        try:
            answer=invoke(config,"source binding editor",prompt,schema,check=check)
        except AgentRejected as error:
            if error.role!="source binding editor":
                raise
            write(path,dict(key=key,rejected=True,reason=str(error)))
            return None
        write(path,dict(key=key,answer=answer))
    if not answer["bindings"]:
        return None
    changes={b["id"]:b["claimIds"] for b in answer["bindings"]}
    corrected=dict(script,beats=[dict(b,claimIds=changes.get(b["id"],b["claimIds"])) for b in script["beats"]])
    validate(WRITING,corrected)
    for hook in range(3):
        schedule(corrected,hook,config.wps)
    return path,corrected


def rebuild(job,config,attempt,script,reading,review,invoke):
    status(job,"script_check","Rechecking the supporting material and rebuilding the story")
    checkpoint=job/f"topic-reframe-{attempt}.json"
    if not checkpoint.is_file():
        evidence,outline,rewritten,new_brief=reframe_script(job,config,reading,review,invoke)
        write(checkpoint,dict(before=script,research=evidence,outline=outline,
                              writing=rewritten,brief=new_brief))
    apply_topic_reframes(job)


def save_edit(job,index,before,after):
    # Replay the new words before publishing the consumed-attempt marker.
    write(job/f"topic-reframe-{index}.json",dict(before=before,writing=after))
    apply_topic_reframes(job)


def commit_review(job,config,record,invoke,verdict=None):
    """Replay a verified selection after a crash during the multi-file handoff."""
    checked=record["after"]
    chosen=record["hook"]
    if verdict is None:
        verdict=verify_final(job,config,checked,chosen,invoke)
    if not verdict["passed"]:
        hold(job,verdict["issues"])
    with lock(job/"state.lock"):
        if (read(job/"state.json")["stage"]!="script_check" or
                read(job/"writing.json") not in (record["before"],checked) or
                read(job/"request.json")!=record["request"] or read(job/"brief.json")!=record["brief"] or
                (job/"video.mp4").exists()):
            raise ValueError("Writing changed during independent review")
        path=job/"editorial-commit.json"
        if not path.exists():
            write(path,record)
        if record["reviewFile"]=="final-editor.json" and not (job/"final-editor.json").exists():
            write(job/"final-editor.json",read(job/"final-proposal.json")["result"])
        if checked!=record["before"]:
            write(job/"before-final-editor.json",record["before"])
            write(job/"writing.json",checked)
        write(job/"selection.json",dict(hook=chosen))
        write(job/"approval.json",dict(hook=chosen,timestamp=record["timestamp"],
              reviewedBy="independent-script-reviewer",visualNotes=record["visualNotes"],
              editorialKey=verdict["key"],previewFirst=False,digest=fingerprint(job,chosen,config),
              reviewFile=record["reviewFile"]))
        status(job,"queued","Script checked · preparing the visual plan")


def review_script(job,config,invoke=ask):
    if (job/"editorial-hold.json").exists():
        raise EditorialHold(read(job/"editorial-hold.json")["message"])
    apply_topic_reframes(job)
    request=read(job/"request.json")
    if not request.get("automatic"):
        raise ValueError("An editable script cannot be locked by the automatic reviewer")
    if (job/"editorial-commit.json").exists():
        return commit_review(job,config,read(job/"editorial-commit.json"),invoke)
    original=job/"editorial-original.json"
    last=job/"editorial-before-polish.json"
    for attempt in range(2 if last.exists() else 1 if original.exists() else 0,3):
        brief=read(job/"brief.json")
        plan=read(job/"outline.json")
        evidence=read(job/"research.json")
        script=read(job/"writing.json")
        for index in range(3):
            schedule(script,index,config.wps)
        reading=audience_reading(job,config,script,invoke)
        openings=read_openings(job,config,request,script,invoke)
        scope=compare_scope(job,config,request,dict(reading,isolated=openings),invoke)
        choices=eligible(openings,scope)
        payload=dict(brief=brief,script=script,request=request,attempt=attempt,eligible=choices,
                     isolatedOpenings=openings,audienceReading=reading,topicScope=scope)
        prompt=(ROOT/"script-check.txt").read_text()+"\n"+json.dumps(payload,ensure_ascii=False)
        digest=sha256(prompt.encode()).hexdigest()
        path=job/("editorial-"+digest[:16]+".json")
        def check(response):
            validate(RESPONSE,response)
            if (response["decision"]!="use")!=bool(response["changes"]):
                raise ValueError("Provide changes for repair or visual only")
            if not response["topicMatch"] and response["decision"]!="repair":
                raise ValueError("A topic mismatch needs a story repair")
            if not scope["matches"][response["hook"]] and (response["topicMatch"] or response["decision"]!="repair"):
                raise ValueError("The blind topic comparison requires a story repair")
            if choices and (attempt==2 or response["decision"]!="repair") and response["hook"] not in choices:
                raise ValueError(f"Select a clear, answered opening from eligible indices {choices}")
            return response
        review=check(read(path) if path.exists() else invoke(config,"script reviewer",prompt,RESPONSE,check=check))
        if not path.exists():
            write(path,review)
        if not choices and any(scope["matches"]):
            review=dict(review,decision="repair",topicMatch=False,
                        changes=["Write three clear openings that the story answers for this audience.",*[o["reason"] for o in openings]])
        if attempt<2 and review["topicMatch"] and scope["matches"][review["hook"]]:
            # Check the claim ledger before spending a final edit on wording.
            # The exact edited lines still receive their own source check below.
            source=verify_sources(job,config,script,review["hook"],invoke)
            if source_claim_gap(source):
                revised=dict(review,decision="repair",changes=[*review["changes"],*source["issues"]],
                             sourceEvidence=dict(issues=source["issues"],pages=source["pages"]))
                rebuild(job,config,attempt,script,reading,revised,invoke)
                continue
        defects=[f["id"]+" "+f["reason"] for f in reading["fragments"]]
        if reading["contextGaps"] and review["topicMatch"] and choices:
            # The selected question may already identify the example. This exact
            # reading is reused by verify_final when the wording stays the same.
            selected=audience_reading(job,config,script,invoke,hook=review["hook"])
            defects.extend(context_issues(selected))
        if defects:
            # Route all audience issues through the same bounded wording repair.
            decision="repair" if review["decision"]=="repair" else "copy"
            review=dict(review,decision=decision,changes=[*defects,*review["changes"]])
        if not review["topicMatch"] and attempt<2:
            rebuild(job,config,attempt,script,reading,review,invoke)
            continue
        if review["decision"] in {"use","visual"} or attempt==2:
            checked=script
            if review["decision"] in {"repair","copy"}:
                status(job,"script_check","Verifying the final corrections against the source material")
                path,checked=finalize(job,config,script,review,invoke)
            verdict=verify_final(job,config,checked,review["hook"],invoke)
            if (attempt==2 and len(verdict["issues"])==1 and
                    verdict["issues"][0].startswith("Opening needs context.")):
                # A final sentence edit can make the earlier opening choice unclear.
                # Reuse an already written, independently clear and on-topic hook.
                openings=read_openings(job,config,request,checked,invoke)
                for alternative in eligible(openings,verdict["scope"]):
                    if alternative==review["hook"]:
                        continue
                    candidate=verify_final(job,config,checked,alternative,invoke)
                    if candidate["passed"]:
                        review=dict(review,hook=alternative)
                        verdict=candidate
                        break
            if attempt==2:
                for _ in range(2):
                    if verdict["passed"]:
                        break
                    repaired=repair_source_wording(job,config,checked,review["hook"],verdict,invoke)
                    if not repaired:
                        break
                    path,checked=repaired
                    verdict=verify_final(job,config,checked,review["hook"],invoke)
                if not verdict["passed"]:
                    bound=repair_source_bindings(job,config,checked,verdict,invoke)
                    if bound:
                        path,checked=bound
                        verdict=verify_final(job,config,checked,review["hook"],invoke)
            if not verdict["passed"]:
                if attempt==2:
                    hold(job,verdict["issues"])
                # Use the remaining bounded rewrite, including fresh research for a bad source.
                revised=dict(review,decision="repair",changes=verdict["issues"])
                rebuild(job,config,attempt,script,reading,revised,invoke)
                continue
            record=dict(before=script,after=checked,request=request,brief=brief,hook=review["hook"],
                        reviewFile=path.name,timestamp=time(),editorialKey=verdict["key"],
                        visualNotes=review["changes"] if review["decision"]=="visual" else [])
            return commit_review(job,config,record,invoke,verdict)
        # The independent reviewer may keep a valid opening and request only
        # sentence changes. A failed full rewrite also gets this narrower path.
        if attempt==1 or review["decision"]=="copy" or (job/"copy-repair.json").exists():
            status(job,"script_check","Finishing the corrected lines and verifying their sources")
            polished=proofread(config,script,review,invoke,request=request)
            save_edit(job,attempt,script,polished)
            continue
        context={k:script[k] for k in ("topicId","format","language","claims","diagram")}
        context.update(idea=request,focus=evidence["focus"],careerGap=evidence["gap"],
                       grounding=evidence["mustShow"],corrections=review["changes"],
                       previous=dict(hooks=script["hooks"],lines=[b["line"] for b in script["beats"]]))
        repaired=draft(config,brief,context,["hook",*plan["middle"],"CTA"],invoke=invoke)
        save_edit(job,attempt,script,repaired)
