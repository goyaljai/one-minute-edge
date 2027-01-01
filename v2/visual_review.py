"""Independent preview review and bounded direction repairs before one MP4 export."""
from copy import deepcopy
from hashlib import sha256
import json
import shutil
import subprocess
from PIL import Image
from agent import ask
import outcomes
from config import ROOT
from contracts import obj,array,text,validate,one
from critic import REVIEW,assess,needs_attention,display_bindings
from jobs import job_app,read,write,status,render_fingerprint,check_render_approval
from storyboard import note_schema,compile_notes,eligible
from contracts import PRESETS
from timeline import compile_movie
from storyboard import directed_script
from artwork import acquire
from display import validate_edits, check_edit, LIMITS

from repair_history import FILES as REPAIR_FILES, recover, request_owner_review, restore
from evidence import events, sheets
from repair_loop import run

def recover_interrupted_repair(job,config):
    """Restore the last approved preflight if a repair stopped during file replacement."""
    restored=recover(job)
    if request_owner_review(job,config):
        return True
    if restored:
        check_render_approval(job,config)
        return True
    archives=sorted((job/"visual-review").glob("before-*"),key=lambda p:int(p.name.split("-")[-1]))
    if not archives:
        return False
    try:
        check_render_approval(job,config)
        return True
    except (ValueError,KeyError,FileNotFoundError):
        archive=archives[-1]
        restore(job,archive)
        check_render_approval(job,config)
        return True

def preview_sheets(job):
    movie=read(job/"scenes.json")
    report=read(job/"preflight/layout.json")
    if any(r["issues"] or not r.get("count") for r in report):
        raise ValueError("Technical layout must pass before visual review")
    covered={r["frame"] for r in report}
    files={int(p.stem):p for p in (job/"preflight").glob("*.png")
           if p.stem.isdigit() and int(p.stem) in covered}
    for p in read(job/"preflight/previews.json"):
        if p["frame"] not in covered:
            raise ValueError("A preview refers to an unmeasured frame")
        files[p["frame"]]=job/"preflight"/(p["role"]+".png")
    folder=job/"visual-review"
    folder.mkdir(exist_ok=True,mode=0o700)
    index=[]
    placements=read(job/"placements.json") if (job/"placements.json").is_file() else {}
    for s in movie["scenes"]:
        available=sorted(n for n in files if s["start"]<=n<s["start"]+s["duration"])
        if len(available)<3:
            raise ValueError("Need three preview moments per scene")
        requested=events(s,placements)
        if (job/"preflight/evidence.json").exists() and not set(requested)<=set(available):
            raise ValueError(f"{s['id']}: mandatory event still missing")
        frames=sorted({min(available,key=lambda n:abs(n-goal)) for goal in requested})
        if len(frames)<3:
            frames=available
        index.append(dict(sceneId=s["id"],frames=frames,line=s["line"],tag=s["tag"],layout=s["layout"],claimIds=s["claimIds"],
                          **display_bindings(s,len(index),placements)))
    # Never overwrite the incumbent's sheets while considering a challenger.
    stamp=sha256()
    for row in index:
        for frame in row["frames"]:
            stamp.update(sha256(files[frame].read_bytes()).digest())
    pages,_=sheets(index,files,folder/("evidence-"+stamp.hexdigest()))
    write(folder/"index.json",index)
    return index,pages


def repair(job,config,review,pages,invoke=ask,feedback=""):
    old=read(job/"direction.json")
    writing=read(job/"writing.json")
    family=writing["diagram"].get("kind","trace")
    schema=note_schema(family,True,writing["diagram"])
    note=deepcopy(schema["properties"]["instructions"]["items"])
    note["properties"]["move"]["properties"]["target"]=one(*(
        ("subject","evidence","reading","source","destination") if family=="story" else
        ("subject","evidence","reading","thread","gesture") if family=="trace" else ("subject","evidence","reading")))
    editable=old["shots"][1:-1]
    if any(f["sceneId"]==old["shots"][-1]["id"] for f in review["findings"]):
        editable=[*editable,old["shots"][-1]]
    # Duplicating the full scene grammar per beat can exhaust the CLI's strict
    # schema compiler before it generates a proposal. Keep every constraint.
    definitions={"edit":{"anyOf":[note,{"type":"null"}]}}
    fields={s["id"]:{"$ref":"#/$defs/edit"} for s in editable}
    resources={r["slot"]:r for r in old.get("resources",[])}
    fields["artwork"]=array(obj(slot=one(*resources),subject=text(),style=text(180),
                              tags=array(text(32),2,8)),0,2)
    if "demonstrations" in schema["properties"]:
        fields["demonstrations"]=schema["properties"]["demonstrations"]
        fields["lead"]=schema["properties"]["lead"]
    existing_intent=old.get("placements",{}).get("intent")
    if existing_intent:
        from action_plan import INTENT
        definitions["intent"]={"anyOf":[INTENT,{"type":"null"}]}
        fields["intent"]=obj(**{k:{"$ref":"#/$defs/intent"} for k in existing_intent})
    prior_observations=old.get("placements",{}).get("observations")
    if prior_observations is not None:
        definitions["observation"]=outcomes.OBSERVATION
        fields["observations"]=obj(**{s["id"]:{"$ref":"#/$defs/observation"} for s in writing["beats"][1:-1]})
    contract=obj(**fields)
    contract["$defs"]=definitions
    # Do not spend one of the two proposals on a view the reviewer must reject.
    # Keep the independent local guard for stored proposals and custom invokers.
    force_views={"balance","pivot","resolve","project","compensate"}
    allow_forces=bool(force_views.intersection(old.get("placements",{}).get("views",{}).values()))
    offered=contract
    if "demonstrations" in fields and not allow_forces:
        offered=deepcopy(contract)
        step=offered["properties"]["demonstrations"]["items"]["properties"]
        step["view"]=one(*(v for v in step["view"]["enum"] if v not in force_views))
    payload=dict(script=writing,scenePlan=read(job/"scenes.json"),findings=review["findings"],
                 layouts=eligible(family),moves=PRESETS,placements=old.get("placements",{}))
    if feedback:
        payload["previousRepairFailure"]=feedback
    payload["resources"]=list(resources.values())
    payload["displayBindings"]={s["id"]:display_bindings(s,i,old.get("placements",{}))
                                for i,s in enumerate(read(job/"scenes.json")["scenes"])}
    payload["assetCapabilities"]=[dict(slot=p.parent.name,animation=read(p))
        for p in (job/"assets").glob("*/animation.json") if p.parent.name in resources]
    prompt=(ROOT/"lesson-direction.txt").read_text()+"\n"+(ROOT/"visual-repair.txt").read_text()+"\n"+json.dumps(payload,ensure_ascii=False)
    placements=old.get("placements",{})
    if existing_intent:
        from action_plan import GUIDANCE,LIBRARY
        prompt+="\n"+GUIDANCE+"\nRepair only the flagged actions. Send null for other intents. Replacing a hidden prop cannot repair an active instrument.\n"+json.dumps(LIBRARY)
    if prior_observations is not None:
        prompt+="\n"+outcomes.GUIDANCE+" Return the full set of observations. Keep unflagged bindings unchanged."
    def check(response):
        validate(contract,response)
        for key in payload["displayBindings"]:
            edit=response.get(key)
            if not edit:
                continue
            original=next(s for s in old["shots"] if s["id"]==key)
            for field in LIMITS:
                sub=field.rsplit(".",1)[-1]
                current=original["copy"][sub] if "." in field else original[sub]
                if edit[sub]!=current:
                    check_edit(key,payload["displayBindings"][key]["patchFields"],field,edit[sub])
        flagged={f["sceneId"] for f in review["findings"]}
        if family=="story":
            if not allow_forces and any(r["view"] in force_views for r in response["demonstrations"]):
                raise ValueError("Preserve the demonstration family. Do not introduce force diagrams to repair a state or data comparison; use auto, detail or compare.")
            oldsteps=old.get("demonstrations",writing["diagram"]["steps"])
            for shot,before,after in zip(old["shots"][1:-1],oldsteps,response["demonstrations"],strict=True):
                if shot["id"] not in flagged and (before!={k:v for k,v in after.items() if k!="view"}
                       or after["view"]!=placements.get("views",{}).get(shot["id"],"auto")):
                    raise ValueError("Preserve demonstrations in unflagged scenes")
        instructions=[]
        for s in old["shots"]:
            actor=s["characters"][0] if s["characters"] else dict(action="idle",emotion="calm",position="left",id="none")
            move=s.get("move",{})
            base=dict(id=s["id"],layout=s["layout"],title=s["title"] or "Opening",
                      result=s["copy"]["result"],detail=s["copy"]["detail"],
                      camera=s["camera"],transition=s["transition"],set=s["set"],
                      gesture=actor["action"],expression=actor["emotion"],position=actor["position"],
                      move={k:move.get(k,"") for k in ("preset","target","reason","cue","label")})
            base["code"]=s.get("code")
            if family=="story":base["performer"]=actor["id"]
            edited=response.get(s["id"])
            if edited is not None and edited["id"]!=s["id"]:
                raise ValueError("Keep the exact scene id")
            instructions.append(edited or base)
        result=dict(instructions=instructions,scenery={k:resources[placements["scenery"]][k] for k in ("subject","style","tags")})
        if family=="trace":
            result["gallery"]=[{k:resources[slot][k] for k in ("slot","subject","style","tags")}for slot in placements["gallery"]]
        elif family!="story":
            result["cover"]={k:resources[placements["cover"]][k] for k in ("subject","style","tags")}
        for key in ("performance","diagram"):
            if key in placements:
                at=placements[key]
                result[key]=dict(scene=at["scene"],art={k:resources[at["slot"]][k] for k in ("subject","style","tags")})
        if family=="story":
            result["demonstrations"]=response["demonstrations"]
            lead=response.get("lead")
            may_replace_lead=any(f["sceneId"]==old["shots"][0]["id"] and f["severity"] in {"major","critical"} for f in review["findings"])
            if lead and lead!=placements.get("cover") and not may_replace_lead:
                raise ValueError("Change the opening artwork only when the opening was flagged with a major or critical finding")
            result["lead"]=lead or placements.get("cover")
        if prior_observations is not None:
            for sid,value in response["observations"].items():
                if sid not in flagged and value!=prior_observations.get(sid):
                    raise ValueError("Preserve observations in unflagged scenes")
            result["observations"]=response["observations"]
        if existing_intent:
            edits=response["intent"]
            if any(k not in flagged and v is not None for k,v in edits.items()):
                raise ValueError("Only flagged actions can change")
            result["intent"]={k:edits[k] or value for k,value in existing_intent.items()}
        proposal,movie=compile_notes(read(job/"brief.json"),writing,read(job/"approval.json")["hook"],config,result)
        required=(job/"request.json").is_file() and "[code-result-required]" in read(job/"request.json").get("prompt","")
        if required:
            if not any(s.get("code") for s in movie["scenes"]):
                raise ValueError("Preserve at least one valid code/result panel required by the owner")
        current=read(job/"scenes.json")
        validate_edits(current,movie,proposal["placements"])
        if movie["frames"]!=current["frames"] or any(a["line"]!=b["line"] or a["start"]!=b["start"] for a,b in zip(movie["scenes"],current["scenes"],strict=True)):
            raise ValueError("The repair changed approved speech or timing")
        # Changing a story data row propagates the shared diagram to each scene.
        for a,b in zip(movie["scenes"],current["scenes"],strict=True):
            if a["id"] not in flagged and {k:v for k,v in a.items() if k!="diagram"}!={k:v for k,v in b.items() if k!="diagram"}:
                raise ValueError("Leave unflagged scenes unchanged")
        updates={r["slot"]:r for r in response["artwork"]}
        if len(updates)!=len(response["artwork"]):
            raise ValueError("Revise each artwork slot once")
        if movie==current and proposal.get("placements")==placements and not updates:
            raise ValueError("No visible correction was supplied")
        # Recompiling a scene must not restore the writer's original art brief
        # over a reviewed revision. Only explicit redraw requests change it.
        for i,r in enumerate(proposal["resources"]):
            saved=dict(resources.get(r["slot"],r))
            saved.pop("rotations",None)
            if "rotations" in r:
                saved["rotations"]=r["rotations"]
            saved.update({k:v for k,v in updates.get(r["slot"],{}).items() if k!="slot"})
            proposal["resources"][i]=saved
        return proposal,movie
    return invoke(config,"visual repair director",prompt,offered,images=pages,check=check)


def review_before_encode(job,config,render,inspect,invoke=ask):
    return run(job,config,render,inspect,invoke,pack=preview_sheets,repair=repair,acquire=acquire)
