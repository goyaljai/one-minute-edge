"""Use the same calibrated reviewer for acceptance footage and isolated scene previews."""
from copy import deepcopy
import json
from pathlib import Path

from agent import ask
from config import ROOT
from contracts import array, obj, one, text, validate
from openings import saved_profile
from storyboard import check_opening
from critic import REVIEW, FINDING, assess
from evidence import sheets, material
from mechanics import attached, signals
from jobs import job_app, read
from outcomes import transfer_cue

KINDS=("math","part","empty","repeat","binding","comparison","direction_copy","occlusion",
       "opening","missing_caption","missing_change","missing_subject","ending","other")
ISSUE=obj(**FINDING["properties"],category=one(*KINDS))
SCHEMA=obj(**{**REVIEW["properties"],"findings":array(ISSUE,0,18)})


# Ask for the phone-size check within the existing call. Keep saved reviews compatible.
OPENING=obj(question=text(180),firstShot=text(220),answer=text(220),
            clear={"type":"boolean"},answered={"type":"boolean"})
GRADE=obj(**SCHEMA["properties"],opening=OPENING)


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
    schematic=(placements.get("diagram") or {}).get("slot")
    drawn=False
    for a in sorted((job/"assets").glob("*/animation.json")):
        asset=read(a.parent/"asset.json")
        if asset.get("fallback"):
            continue
        if a.parent.name==schematic:
            drawn=True
        if asset.get("kind")=="prop":
            props[a.parent.name]=read(a)
    # When the assigned schematic falls back, Story renders its ordinary slots.
    native=placements if drawn else dict(placements,diagram=None)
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
            elif movement:=transfer_cue(s,step,native):
                note["movement"]=movement
                note["camera"]=(s.get("move") or {}).get("preset")
        if binding:=placements.get("observations",{}).get(s["id"]):
            note["observation"]=binding
            if binding["kind"]=="subject" and binding["slot"] in props:
                note["changingLayers"]=[part["name"] for part in attached(props[binding["slot"]])
                                        if part["visible"]!="both" or part["dx"] or part["dy"]]
        notes.append(note)
    writing=read(job/"writing.json")
    first=movie["scenes"][0]
    if (job/"approval.json").is_file():
        selection=read(job/"approval.json")["hook"]
        if type(selection) is not int or selection not in range(len(writing["hooks"])):
            raise ValueError("Invalid approved opening")
        check_opening(first,writing["hooks"][selection])
    request=read(job/"request.json") if (job/"request.json").is_file() else {}
    return dict(fps=movie["fps"],rows=notes,claims=writing["claims"],
                language=movie["language"],audience=saved_profile(job,request) or "general",
                appName=movie["appName"],tracks=props,
                trackLegend="dx,dy are local translation. 'both' with 0,0 is fixed on the body, before/after replace poses. An anchor identifies an independently rotating layer attached to its parent pivot in artwork coordinates. Only rotation observations actuate these layers. Use the visible angle relative to the body, including intermediate poses, to judge the result. A view can rotate the whole assembly. When an explicit instrument is present it animates independently instead of using the prop tracks.")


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
    prompt=(ROOT/"visual-evidence.txt").read_text()+"""
Movement and changingLayers describe renderer capabilities. Verify visibility in the sampled frames.
An attention ring or fixed symbol cannot demonstrate packet travel. Check source, target, direction
and whether the packet arrives or stops short against the line and intended action. An unresolved
inspection can be valid without a packet. A check alone does not show a return trip.
Static and handoff hold both prop poses fixed. For subject, check the
named changing layers against the promised part and both poses. Reverse plays the same change backward.
"""+json.dumps(evidence,ensure_ascii=False)
    def check(answer):
        validate(GRADE,answer)
        opening=answer["opening"]
        review={k:v for k,v in answer.items() if k!="opening"}
        assess(legacy(review),index)
        if not opening["clear"] and not any(f["sceneId"]==index[0]["sceneId"] and f["category"]=="opening"
                                            for f in review["findings"]):
            raise ValueError("Flag unclear wording or imagery on a sampled opening frame with a null patch")
        if not opening["answered"] and not any(f["category"] in {"opening","ending"}
                                                for f in review["findings"]):
            raise ValueError("Flag the unanswered question as an opening or ending finding")
        return review,opening
    raw,opening=invoke(config,"independent evidence critic",prompt,GRADE,images=pages,check=check)
    if audit is not None:
        audit.update(model=raw,measured=measurements,opening=opening)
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
