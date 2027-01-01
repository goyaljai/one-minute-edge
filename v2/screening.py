"""Use the same calibrated reviewer for acceptance footage and isolated scene previews."""
from copy import deepcopy
import json
from pathlib import Path

from agent import ask
from config import ROOT
from contracts import array, obj, one, validate
from critic import REVIEW, FINDING, assess
from evidence import sheets, material
from mechanics import signals
from jobs import job_app, read

KINDS=("math","part","empty","repeat","binding","comparison","direction_copy","occlusion",
       "opening","missing_caption","missing_change","missing_subject","ending","other")
ISSUE=obj(**FINDING["properties"],category=one(*KINDS))
SCHEMA=obj(**{**REVIEW["properties"],"findings":array(ISSUE,0,18)})


def legacy(response):
    result=deepcopy(response)
    for finding in result["findings"]:
        finding.pop("category",None)
    return result


def readings(job,rows):
    """Neutral facts about actual part tracks, never the history, job name or benchmark."""
    movie=read(job/"scenes.json")
    placements=read(job/"placements.json") if (job/"placements.json").exists() else {}
    diagrams=movie["scenes"][0].get("diagram",{})
    props={}
    for a in sorted((job/"assets").glob("*/animation.json")):
        if read(a.parent/"asset.json").get("kind")=="prop":
            props[a.parent.name]=read(a)
    notes=[]
    for i,(s,row) in enumerate(zip(movie["scenes"],rows,strict=True)):
        note=dict(**row,number=i+1,start=s["start"],duration=s["duration"])
        if (track:=placements.get("instruments",{}).get(s["id"])):
            note["instrument"]=track
        elif s["preview"]=="hook":
            note["lead"]=placements.get("cover")
        elif not s.get("code") and 0<i<=len(diagrams.get("steps",[])):
            step=diagrams["steps"][i-1]
            note.update(subjects=[step["source"],step["target"]],mode=placements.get("views",{}).get(s["id"],"auto"))
            if note["mode"]=="queue":
                note["relationship"]=("Illustrative arrivals join one growing line and stay visible through the hold. "
                    "The source and destination are fixed references. No exact count, rejection or completion is implied. "
                    "Check that the approved line supports accumulation, beyond a busy resource or a single delay.")
        if binding:=placements.get("observations",{}).get(s["id"]):
            note["observation"]=binding
        notes.append(note)
    return dict(fps=movie["fps"],rows=notes,claims=read(job/"writing.json")["claims"],
                appName=movie["appName"],tracks=props,
                trackLegend="dx,dy are local translation. 'both' with 0,0 is fixed on the body, before/after replace poses. A view can rotate the whole assembly. When an explicit instrument is present it animates independently instead of using the prop tracks.")


def grade(config,job,index,pages,invoke=ask,*,audit=None):
    evidence=readings(job,index)
    if (job/"request.json").is_file():
        app=job_app(job,config)
        evidence["approvedApp"]={k:app[k] for k in ("name","storeUrl")}
        if (job/"post.txt").is_file():
            evidence["storeLinkInPost"]=bool(app["storeUrl"] and
                app["storeUrl"] in (job/"post.txt").read_text().splitlines())
    measurements=signals(job,index)
    evidence["localEvidence"]=dict(groups={k:v["groups"] for k,v in measurements["local"].items() if v},
                                   actions=measurements["observations"])
    requirements=read(job/"placements.json").get("requirements",{}) if (job/"placements.json").is_file() else {}
    if requirements:
        evidence["intendedAction"]=requirements
    prompt=(ROOT/"visual-evidence.txt").read_text()+"\n"+json.dumps(evidence,ensure_ascii=False)
    def check(answer):
        validate(SCHEMA,answer)
        assess(legacy(answer),index)
        return answer
    raw=invoke(config,"independent evidence critic",prompt,SCHEMA,images=pages,check=check)
    if audit is not None:
        audit.update(model=raw,measured=measurements)
    return combine(raw,measurements["findings"],index)


def combine(raw,mechanical,index):
    """Prioritize verified results. Preserve all additional model evidence and fail closed on overflow."""
    if not mechanical:
        return raw
    verified={(f["sceneId"],f["category"]) for f in mechanical}
    answer=deepcopy(raw)
    answer["findings"]=[*mechanical,*(f for f in raw["findings"] if (f["sceneId"],f["category"]) not in verified)]
    validate(SCHEMA,answer)
    assess(legacy(answer),index)
    return answer


def review_bytes(config,job,directory,invoke=ask):
    index,paths=material(job,directory)
    pages,checksum=sheets(index,paths,directory)
    answer=grade(config,job,index,pages,invoke)
    return dict(digest=checksum["pixels"],assessment=answer)
