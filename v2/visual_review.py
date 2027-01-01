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
    placements=old.get("placements",{})
    ids=[s["id"] for s in old["shots"]]
    middle=ids[1:-1]
    flagged={f["sceneId"] for f in review["findings"]}
    may_replace_lead=any(f["sceneId"]==ids[0] and f["severity"] in {"major","critical"} for f in review["findings"])
    # Only ask for flagged rows. Share each grammar once to keep the strict
    # output schema small, even when a reviewer flags every scene.
    definitions={}
    fields={}
    def scoped(name,kind,keys,row):
        entries={k:{"$ref":"#/$defs/"+kind} for k in keys if k in flagged}
        if entries:
            definitions[kind]=row
            fields[name]=obj(**entries)
    scoped("edits","edit",ids[1:],{"anyOf":[note,{"type":"null"}]})
    resources={r["slot"]:r for r in old.get("resources",[])}
    fields["artwork"]=array(obj(slot=one(*resources),subject=text(),style=text(180),
                              tags=array(text(32),2,8)),0,2)
    current_steps={}
    if family=="story":
        views=placements.get("views",{})
        oldsteps=old.get("demonstrations",writing["diagram"]["steps"])
        current_steps={sid:dict(row,view=views.get(sid,"auto"))
                       for sid,row in zip(middle,oldsteps,strict=True)}
        force_views={"balance","pivot","resolve","project","compensate"}
        allow_forces=bool(force_views.intersection(views.values()))
        step=deepcopy(schema["properties"]["demonstrations"]["items"])
        if not allow_forces:
            options=step["properties"]["view"]["enum"]
            step["properties"]["view"]=one(*(v for v in options if v not in force_views))
        scoped("demonstrations","demonstration",middle,{"anyOf":[step,{"type":"null"}]})
        if may_replace_lead:
            fields["lead"]=schema["properties"]["lead"]
    existing_intent=placements.get("intent")
    if existing_intent:
        from action_plan import INTENT
        scoped("intent","intent",existing_intent,{"anyOf":[INTENT,{"type":"null"}]})
    prior_observations=placements.get("observations")
    if prior_observations is not None:
        scoped("observations","observation",middle,outcomes.OBSERVATION)
    contract=obj(**fields)
    if definitions:
        contract["$defs"]=definitions
    payload=dict(script=writing,scenePlan=read(job/"scenes.json"),findings=review["findings"],
                 layouts=eligible(family),moves=PRESETS,placements=placements,
                 currentDemonstrations=current_steps,lockedScenes=[sid for sid in ids if sid not in flagged])
    if feedback:
        payload["previousRepairFailure"]=feedback
    payload["resources"]=list(resources.values())
    payload["displayBindings"]={s["id"]:display_bindings(s,i,placements)
                                for i,s in enumerate(payload["scenePlan"]["scenes"])}
    payload["assetCapabilities"]=[dict(slot=p.parent.name,animation=read(p))
        for p in (job/"assets").glob("*/animation.json") if p.parent.name in resources]
    prompt=(ROOT/"lesson-direction.txt").read_text()
    if existing_intent:
        from action_plan import GUIDANCE,LIBRARY
        prompt+="\n"+GUIDANCE+"\n"+json.dumps(LIBRARY)
    if prior_observations is not None:
        prompt+="\n"+outcomes.GUIDANCE
    prompt+="\n"+(ROOT/"visual-repair.txt").read_text()+"\n"+json.dumps(payload,ensure_ascii=False)
    def check(response):
        validate(contract,response)
        edits=response.get("edits",{})
        for key in payload["displayBindings"]:
            edit=edits.get(key)
            if not edit:
                continue
            original=next(s for s in old["shots"] if s["id"]==key)
            for field in LIMITS:
                sub=field.rsplit(".",1)[-1]
                current=original["copy"][sub] if "." in field else original[sub]
                if edit[sub]!=current:
                    check_edit(key,payload["displayBindings"][key]["patchFields"],field,edit[sub])
        if family=="story":
            changes=response.get("demonstrations",{})
            steps=[changes.get(sid) or current_steps[sid] for sid in middle]
            validate(schema["properties"]["demonstrations"],steps)
            if not allow_forces and any(r["view"] in force_views for r in steps):
                raise ValueError("Preserve the demonstration family. Do not introduce force diagrams to repair a state or data comparison; use auto, detail or compare.")
            for sid,after in zip(middle,steps,strict=True):
                if sid not in flagged and after!=current_steps[sid]:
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
            edited=edits.get(s["id"])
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
            result["demonstrations"]=steps
            lead=response.get("lead")
            if lead and lead!=placements.get("cover") and not may_replace_lead:
                raise ValueError("Change the opening artwork only when the opening was flagged with a major or critical finding")
            result["lead"]=lead or placements.get("cover")
            # An implicit teaser cover follows the first demonstration's props.
            # Pin its original slot when a middle-scene edit changes those props.
            if (not result["lead"] and old["shots"][0]["layout"]=="teaser"
                    and ids[0] not in placements.get("instruments",{})
                    and any(steps[0][k]!=oldsteps[0][k] for k in ("source","target"))):
                available={a["slot"] for a in payload["assetCapabilities"] if a["animation"]}
                options=[oldsteps[0][k] for k in ("source","target")]
                result["lead"]=next((slot for slot in options if slot in available),options[0])
        if prior_observations is not None:
            changes=response.get("observations",{})
            for sid,value in changes.items():
                if sid not in flagged and value!=prior_observations.get(sid):
                    raise ValueError("Preserve observations in unflagged scenes")
            result["observations"]={sid:changes.get(sid,prior_observations.get(sid)) for sid in middle}
        if existing_intent:
            changes=response.get("intent",{})
            if any(k not in flagged and v is not None for k,v in changes.items()):
                raise ValueError("Only flagged actions can change")
            result["intent"]={k:changes.get(k) or value for k,value in existing_intent.items()}
        updates={r["slot"]:r for r in response["artwork"]}
        if len(updates)!=len(response["artwork"]):
            raise ValueError("Revise each artwork slot once")
        proposal,movie=compile_notes(read(job/"brief.json"),writing,read(job/"approval.json")["hook"],
                                     config,result,flagged,prior_direction=old,redraw=updates)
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
        if movie==current and proposal.get("placements")==placements and not updates:
            raise ValueError("No visible correction was supplied")
        # Recompiling a scene must not restore the writer's original art brief
        # over a reviewed revision. Only explicit redraw requests change it.
        for i,r in enumerate(proposal["resources"]):
            saved=dict(resources.get(r["slot"],r))
            for key in ("rotations","poses"):
                saved.pop(key,None)
                if key in r:
                    saved[key]=r[key]
            saved.update({k:v for k,v in updates.get(r["slot"],{}).items() if k!="slot"})
            proposal["resources"][i]=saved
        return proposal,movie
    return invoke(config,"visual repair director",prompt,contract,images=pages,check=check)


def review_before_encode(job,config,render,inspect,invoke=ask):
    return run(job,config,render,inspect,invoke,pack=preview_sheets,repair=repair,acquire=acquire)
