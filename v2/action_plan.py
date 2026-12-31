"""Declarative actions, independent of the spoken language, project or example."""
from copy import deepcopy
import json

from config import ROOT
from contracts import array, obj, text, integer, one, validate
from display import copy_safety
from mechanics import repeated

LIBRARY=json.loads((ROOT/"motion/instruments.json").read_text())
VIEWS={name:(family,view) for family,spec in LIBRARY.items() for name,view in spec["modes"].items()}
INTENT=obj(subject=text(72),concept=text(72),initial=text(160),action=text(160),result=text(160),
           evidence=text(160),holdFrames=integer(15,60),view=one("native",*VIEWS),
           tags=array(text(17),0,5),direction=one("left","right","none"))
GUIDANCE="""Plan each visual as an observable change. All intent notes are private. Give the main object, concept, initial state, locally visible action, end state and evidence even if captions were covered. Hold the result at least 15 frames after its reveal. Use the same concept identifier for an intentional replay, not for a different idea. Explicitly allow an unmoving reference. Choose one capability by its mechanical meaning. The 'native' view retains the existing storyboard, code or closing and takes no tags. Use only native for code, end card or unsupported subjects. Never force an unrelated illustration. Use special views only where they match, opening views only for the hook. Do not repeat a demonstration for different claims. Supply exactly the tags in the specified order in the language of the audience, short, concrete public labels. Do not use instructions or invent numbers. For a banking view direction is the LOWER side, left or right. Keep that convention across the demonstration. All remaining views use direction none. No estimating physical quantities from illustrative geometry.
For each selected capability, only promise the parts and changes in its action. Private requirements must match the visible demonstration. For example, a command and an observed result are distinct. Keep the active input and outcome readable together. Finish teaching before the final invitation. That last view replaces the diagram with a short, specific question connected to the prior takeaway, the configured app identity and the approved action. Do not promise a lingering diagram, a feature, or availability of a course not in the supplied facts.
When code contains a calculation, prefer exact values. For a known number of uniformly sized elements you can ask the compiler to derive the packed size. Use code.kind packed_size, a short ASCII symbol naming the items, positive integer count and bits per item, an allowed byte unit, label, exact code cue and supporting claimIds from that beat. Never extrapolate storage into a benchmark. Otherwise use ordinary pseudocode or null. Use a single assignment per line for arithmetic, explicit inputs, a single numeric result with units and no approximate claim."""


def bindings(scene,intent):
    item=validate(INTENT,intent)
    sid=scene["id"]
    view=item["view"]
    req={k:v for k,v in item.items() if k not in ("tags","view","direction")}
    req["parts"]=[]
    if scene["duration"]<req["holdFrames"]+15:
        raise ValueError(sid+": reduce the hold while leaving time for the action")
    if view=="native":
        if item["tags"] or item["direction"]!="none":
            raise ValueError(sid+": remove unused view tags and direction")
        return req,None
    family,spec=VIEWS[view]
    if scene.get("code") or scene["layout"]=="end" or bool(spec.get("opening"))!=(scene["preview"]=="hook"):
        raise ValueError(sid+": selected view is unavailable on this layout")
    if bool(spec.get("bank"))!=(item["direction"]!="none"):
        raise ValueError(sid+": specify a side only for a bank")
    if len(item["tags"])!=len(spec["tags"]) or len(set(item["tags"]))!=len(item["tags"]):
        raise ValueError(sid+": distinct public labels required in order "+str(spec["tags"]))
    required={**LIBRARY[family]["parts"],**spec.get("parts",{})}
    if spec.get("bank"):
        required["body"]="rotate"
    req["parts"]=[dict(name=name,motion=motion) for name,motion in required.items()]
    return req,dict(kind=family,view=view,tags=item["tags"],direction=item["direction"])


def assigned(placements,story,intents):
    out=deepcopy(placements)
    reqs=out["requirements"]={}
    active=out["instruments"]={}
    loops=[]
    previous=None
    if set(intents)!={s["id"] for s in story["scenes"]}:
        raise ValueError("Assign one intent to each scene")
    for i,scene in enumerate(story["scenes"]):
        sid=scene["id"]
        req,art=bindings(scene,intents[sid])
        if scene["layout"]=="end":
            # The closing component replaces the teaching surface entirely.
            # Derive its contract from actual bindings, never an imagined prop.
            req.update(subject="App invitation", initial="Topic-linked heading",
                       action="Reveal the app identity and download action",
                       result=scene["line"], evidence=scene["title"])
        reqs[sid]=req
        if art:
            if art["view"]==previous:
                raise ValueError(sid+": change the composition or build on the last state")
            active[sid]=art
            loops.append(dict(id=sid,concept=req["concept"],action=art["view"],states=[art["direction"]]))
        previous=art and art["view"]
        copy_safety(scene,i,out)
    if conflicts:=repeated(loops):
        raise ValueError(f"Different concepts have identical demonstrations: {conflicts}")
    out["intent"]=intents
    return out


def schema_for(beats):
    return obj(**{s["id"]:INTENT for s in beats})
