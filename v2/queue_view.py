"""Shared queue order and owner-facing progress. Never treat a queued job as a render."""
import fcntl
from jobs import inherited_ids, owner_root, pending_owner_repair, read, writable_job

STEPS=(
    ("Research", ("research_queued","researching")),
    ("Script", ("writing","script_check")),
    ("Direction", ("queued","directing","scene_queued")),
    ("Artwork", ("artwork",)),
    ("Layout", ("previewing","approved_render","render_queued","visual_review")),
    ("Render", ("rendering",)),
    ("Review", ("checking","reviewing")),
)
ACTIVE={s:i for i,(_,stages) in enumerate(STEPS) for s in stages}
WATCHABLE={"draft","ready","review","complete"}
LABELS={"brief":"Saved brief","script":"Edit script","scene_review":"Check scenes","stills":"Check stills",
        "failed":"Needs attention","rewrite":"Script needs attention","draft":"Play draft","ready":"Play video",
        "review":"Play and check","complete":"Play final · review notes","research_queued":"Waiting","render_queued":"Render queued","queued":"Script checked"}


def repair_summary(job,stage):
    """Read the existing ledger without exposing raw feedback or unapproved artwork."""
    if stage not in WATCHABLE and stage!="scene_review":
        return None
    rows=[]
    kept="the original preview"
    reasons={"configuration":"check CLI setup", "temporary":"temporary service failure",
             "schema":"response format rejected", "timeout":"request timed out", "unknown":"cause unknown"}
    try:
        for path in sorted((job/"visual-review").glob("attempt-*.json")):
            if path.resolve()!=path or not path.is_file():
                continue
            item=read(path)
            number=item["attempt"]
            if type(number) is not int or path.name!=f"attempt-{number}.json":
                return None
            outcome=item["outcome"]
            if outcome=="in progress":
                return None
            failure=item.get("failure")
            # Old jobs have only a generic error. Do not claim a login or quota issue.
            if not failure and item.get("reason","").startswith("Codex visual repair director unavailable"):
                failure=dict(stage="proposal",category="unknown")
            if failure:
                step=failure["stage"] if failure["stage"] in {"proposal","artwork","preview","review","comparison"} else "service"
                label=f"{step} unavailable · "+reasons.get(failure["category"],"cause unknown")
            else:
                label={"accepted":"accepted", "rejected as worse":"rejected after review",
                       "no change":"no visible change", "preview rolled back":"preview rolled back",
                       "proposal failed":"proposal failed"}.get(outcome,"no decision")
            if outcome=="accepted":
                kept=f"repair {number}"
            rows.append(dict(number=number,label=label,preview=item.get("previewCompleted") is True,
                             rejected=not failure and outcome=="rejected as worse"))
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        # Missing history should never prevent playback of a finished film.
        return None
    if not rows:
        return None
    return dict(steps=rows,previews=sum(r["preview"] for r in rows),rejected=sum(r["rejected"] for r in rows),
                kept=kept)


def test_ids(config):
    # The manifest is owned by the operator. Users cannot set priority from a form.
    return {job for path in (config.data/"tests").glob("*/matrix.json") for job in read(path).values()}

def order(row,tests):
    return (row["stage"]=="research_queued",row["id"] in tests,row["updated"],row["id"])

def running(folder):
    try:
        with (folder/"execution.lock").open("rb") as f:
            try:
                fcntl.flock(f,fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
    except FileNotFoundError:
        pass
    return False

def collections(config,rows):
    from promotion import promoted_edition
    from appearance import choices
    videos=[]
    tests=test_ids(config)
    inherited=inherited_ids(config.data)
    for row in rows:
        folder=config.data/"jobs"/row["id"]
        replaced=(folder/"superseded.json").is_file()
        try:
            promoted=promoted_edition(config,row["id"])
        except (ValueError,OSError,KeyError):
            row={**row,"stage":"failed","message":"Accepted correction needs an integrity check"}
            promoted=None
        if promoted is not None:
            folder=promoted
            row={**row,**read(promoted/"state.json")}
            row["promoted"]=True
        stage=row["stage"]
        request=folder/"request.json"
        if not request.is_file():
            request=config.data/"jobs"/row["id"]/"request.json"
        row["appearance"]=choices(read(request)) if request.is_file() else {"scenery":True,"animation":False}
        editable=writable_job(folder,inherited)
        row["live"]=editable and stage in ACTIVE and running(folder)
        row["label"]=LABELS.get(stage,stage.replace("_"," ").capitalize())
        if row.get("message")=="Accepted correction needs an integrity check":
            row["label"]=row["message"]
        if row.get("promoted"):
            row["label"]="Play final · review notes" if stage=="complete" else "Play accepted correction"
        elif stage=="draft" and (folder/"release-gate.json").is_file():
            row["label"]="Play and review"
        elif stage=="draft" and editable:
            correction=config.data/"corrections"/"jobs"/row["id"]
            if (correction/"state.json").is_file() and correction.resolve()==correction:
                next_stage=read(correction/"state.json")["stage"]
                if next_stage in ACTIVE:
                    row["label"]="Play draft · correction "+("queued" if not running(correction) else next_stage.replace("_"," "))
        row["playable"]=stage in WATCHABLE
        row["poster"]=((folder/"previews.json").is_file() and not pending_owner_repair(folder)
                       and row.get("message")!="Accepted correction needs an integrity check")
        row["bucket"]="playable" if row["playable"] else "working" if stage in ACTIVE else "attention" if stage in ("failed","rewrite") else "saved"
        if row["live"] and stage=="rendering" and (folder/"progress.json").is_file():
            row["label"]="Rendering "+str(read(folder/"progress.json")["percent"])+"%"
        if stage in ACTIVE and not row["live"]:
            row["label"]="Queued" if stage=="research_queued" else "Waiting to resume"
        if not editable and stage not in WATCHABLE and stage not in {"failed","rewrite"}:
            row["label"]="Archived · "+stage.replace("_"," ")
            row["bucket"]="saved"
        if replaced:
            continue
        elif row["id"] not in tests and not (folder/"request.json").is_file():
            continue
        else:
            videos.append(row)
    featured=sorted(videos,key=lambda r:(not r["live"],r["bucket"]=="working" and not r["live"],-r["updated"]))[:4]
    return dict(videos=videos,recent=featured,playable=sum(v["playable"] for v in videos),
                working=sum(v["bucket"]=="working" for v in videos))

def activity(config,job,state):
    stage=state["stage"]
    if stage not in ACTIVE or config.preview:
        return None
    inherited=inherited_ids(owner_root(job))
    if not writable_job(job,inherited):
        return None
    current=ACTIVE[stage]
    figures=[]
    if (job/"direction.json").is_file() and not pending_owner_repair(job):
        for spec in read(job/"direction.json").get("resources",[]):
            slot=spec["slot"]
            folder=job/"assets"/slot
            ready=(folder/"asset.json").is_file()
            figures.append(dict(slot=slot,subject=spec["subject"],kind=spec["kind"],
                                ready=ready,image=ready and (folder/"preview.png").is_file()))
    count=sum(r["ready"] for r in figures)
    ahead=0
    waiting=not running(job)
    if waiting:
        tests=test_ids(config)
        for p in (config.data/"jobs").glob("*/state.json"):
            if p.is_symlink() or not writable_job(p.parent,inherited):
                continue
            other=read(p)
            if other["stage"] in ACTIVE and (running(p.parent) or order(other,tests)<order(state,tests)):
                ahead+=1
    if waiting:
        detail=f"{ahead} ahead of this video" if ahead else "Next in the queue"
        if stage!="research_queued":
            detail+=" · "+state["message"]
    elif stage=="artwork" and figures:
        detail=f"{count} of {len(figures)} assets prepared"
    else:
        detail=state["message"]
    return dict(index=current,steps=[s for s,_ in STEPS],name="In queue" if waiting else STEPS[current][0],
                detail=detail,figures=figures,revision=[stage,count,ahead,int(waiting)])
