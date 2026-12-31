"""Independent preview review and bounded direction repairs before one MP4 export."""
from copy import deepcopy
from hashlib import sha256
import json
import shutil
import subprocess
from PIL import Image
from agent import ask
from config import ROOT
from contracts import obj,array,text,validate,one
from critic import REVIEW,assess,needs_attention
from jobs import read,write,status,render_fingerprint,check_render_approval
from storyboard import note_schema,compile_notes,eligible
from contracts import PRESETS
from timeline import compile_movie
from storyboard import directed_script
from artwork import acquire

REPAIR_FILES=("direction.json","scenes.json","placements.json","previews.json",
              "stills-approval.json","hook.png","diagnosis.png","result.png")


def recover_interrupted_repair(job,config):
    """Restore the last approved preflight if a repair stopped during file replacement."""
    archives=sorted((job/"visual-review").glob("before-*"),key=lambda p:int(p.name.split("-")[-1]))
    if not archives:
        return False
    try:
        check_render_approval(job,config)
        return True
    except (ValueError,KeyError,FileNotFoundError):
        archive=archives[-1]
        for name in REPAIR_FILES:
            if (archive/name).is_file():
                shutil.copyfile(archive/name,job/name)
        for name in ("preflight","assets"):
            if (job/name).exists():shutil.rmtree(job/name)
            shutil.copytree(archive/name,job/name)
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
    chosen=[]
    for s in movie["scenes"]:
        available=sorted(n for n in files if s["start"]<=n<s["start"]+s["duration"])
        if len(available)<3:
            raise ValueError("Need three preview moments per scene")
        targets=[s["start"]+15,s["start"]+s["duration"]/2,s["start"]+s["duration"]-1]
        frames=[]
        for target in targets:
            pick=min((n for n in available if n not in frames),key=lambda n:abs(n-target))
            frames.append(pick)
        frames.sort()
        index.append(dict(sceneId=s["id"],frames=frames,line=s["line"],tag=s["tag"],layout=s["layout"],claimIds=s["claimIds"]))
        chosen.extend(files[n] for n in frames)
    pages=[]
    for first in range(0,len(chosen),9):
        page=Image.new("RGB",(1080,1920),"#332d29")
        for j,path in enumerate(chosen[first:first+9]):
            with Image.open(path) as im:
                page.paste(im.convert("RGB").resize((360,640)),(360*(j%3),640*(j//3)))
        dest=folder/f"preview-{first//9+1}.jpg"
        page.save(dest,quality=90)
        pages.append(dest)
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
    fields={s["id"]:{"anyOf":[note,{"type":"null"}]} for s in old["shots"][1:-1]}
    resources={r["slot"]:r for r in old.get("resources",[])}
    fields["artwork"]=array(obj(slot=one(*resources),subject=text(),style=text(180),
                              tags=array(text(32),2,8)),0,2)
    if "demonstrations" in schema["properties"]:
        fields["demonstrations"]=schema["properties"]["demonstrations"]
    contract=obj(**fields)
    payload=dict(script=writing,scenePlan=read(job/"scenes.json"),findings=review["findings"],
                 layouts=eligible(family),moves=PRESETS,placements=old.get("placements",{}))
    if feedback:
        payload["previousRepairFailure"]=feedback
    payload["resources"]=list(resources.values())
    prompt=(ROOT/"lesson-direction.txt").read_text()+"\n"+(ROOT/"visual-repair.txt").read_text()+"\n"+json.dumps(payload,ensure_ascii=False)
    placements=old.get("placements",{})
    def check(response):
        validate(contract,response)
        flagged={f["sceneId"] for f in review["findings"]}
        if family=="story":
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
        proposal,movie=compile_notes(read(job/"brief.json"),writing,read(job/"approval.json")["hook"],config,result)
        required=(job/"request.json").is_file() and "[code-result-required]" in read(job/"request.json").get("prompt","")
        if required:
            if not any(s.get("code") for s in movie["scenes"]):
                raise ValueError("Preserve at least one valid code/result panel required by the owner")
        current=read(job/"scenes.json")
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
        proposal["resources"]=[dict(r,**{k:v for k,v in updates[r["slot"]].items() if k!="slot"})
                               if r["slot"] in updates else r for r in proposal["resources"]]
        return proposal,movie
    return invoke(config,"visual repair director",prompt,contract,images=pages,check=check)


def review_before_encode(job,config,render,inspect,invoke=ask):
    """Review, repair twice at most, then export with an honest status."""
    folder=job/"visual-review"
    folder.mkdir(exist_ok=True,mode=0o700)
    failure=""
    for attempt in range(3):
        digest=render_fingerprint(job,config)
        saved=folder/f"round-{attempt}.json"
        if saved.exists():
            previous=read(saved)
            if previous["digest"]!=digest:
                continue
        status(job,"visual_review","Reviewing the visual explanation before export")
        index,pages=preview_sheets(job)
        payload=dict(topic=read(job/"brief.json"),rows=index,claims=read(job/"writing.json")["claims"],
                     plan=read(job/"scenes.json"),logoPresent=(job/"logo.png").is_file())
        prompt=(ROOT/"visual-review.txt").read_text()+"\n"+json.dumps(payload,ensure_ascii=False)
        result=(assess(previous["assessment"],index) if saved.exists()
                else invoke(config,"independent preview critic",prompt,REVIEW,images=pages,check=lambda r:assess(r,index)))
        if not saved.exists():write(saved,dict(digest=digest,assessment=result))
        if not needs_attention(result) or attempt==2:
            write(job/"visual-verdict.json",dict(digest=digest,passed=not needs_attention(result),rounds=attempt+1,assessment=result,**({"error":failure} if failure else {})))
            return result
        status(job,"visual_review","Correcting the rejected scenes before export")
        try:
            proposal,movie=repair(job,config,result,pages,invoke,failure)
        except TimeoutError:
            raise
        except (ValueError,RuntimeError,subprocess.SubprocessError) as exc:
            failure=str(exc)[:300]
            continue
        archive=folder/f"before-{attempt}"
        archive.mkdir(exist_ok=True)
        names=REPAIR_FILES
        for name in names:
            if (job/name).is_file():shutil.copyfile(job/name,archive/name)
        shutil.copytree(job/"preflight",archive/"preflight",dirs_exist_ok=True)
        shutil.copytree(job/"assets",archive/"assets",dirs_exist_ok=True)
        try:
            previous_resources={r["slot"]:r for r in read(job/"direction.json").get("resources",[])}
            for resource in proposal.get("resources",[]):
                if resource==previous_resources.get(resource["slot"]):
                    continue
                pinned=job/"assets"/resource["slot"]
                excluded=[]
                if (pinned/"asset.json").exists():
                    excluded=[read(pinned/"asset.json").get("hash")]
                    shutil.rmtree(pinned)
                history=job/("asset-review-"+resource["slot"]+".json")
                if history.exists():history.rename(archive/history.name)
                acquire(config,job,{k:v for k,v in resource.items() if k!="kind"},kind=resource["kind"],excluded=excluded)
                if read(pinned/"asset.json").get("fallback"):
                    raise ValueError("Replacement artwork did not pass independent review")
            write(job/"direction.json",proposal)
            write(job/"scenes.json",movie)
            write(job/"placements.json",proposal["placements"])
            status(job,"previewing","Checking the corrected scene previews")
            render(job,config,"preflight")
            inspect(job,config)
            failure=""
        except (ValueError,RuntimeError,TimeoutError,subprocess.SubprocessError) as exc:
            for name in names:
                if (archive/name).is_file():shutil.copyfile(archive/name,job/name)
            shutil.rmtree(job/"preflight")
            shutil.copytree(archive/"preflight",job/"preflight")
            shutil.rmtree(job/"assets")
            shutil.copytree(archive/"assets",job/"assets")
            if isinstance(exc,TimeoutError):
                status(job,"visual_review","Waiting for the artwork service before retrying this repair")
                raise
            failure=str(exc)[:300]
            continue
    raise ValueError("Preview review does not match the saved direction")
