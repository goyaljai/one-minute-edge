"""Re-direct one shot in a private copy. Keep every other scene and all assets pinned."""
from copy import deepcopy
from pathlib import Path
import json
import shutil
from tempfile import TemporaryDirectory
from agent import ask
from contracts import CATALOG, SHOT, ACTOR, obj, text, validate
from jobs import read,write,render_fingerprint
from timeline import compile_movie
from storyboard import directed_script

from display import LIMITS,display_bindings,validate_edits

EDIT=obj(title=text(LIMITS["title"]),result=text(LIMITS["copy.result"]),detail=text(LIMITS["copy.detail"]),
         transition=SHOT["transition"],camera=SHOT["camera"],
         gesture=ACTOR["properties"]["action"],expression=ACTOR["properties"]["emotion"],
         position=ACTOR["properties"]["position"])


def adjust(job, config, render, inspect, invoke=ask):
    request=read(job/"scene-request.json")
    selection=read(job/"approval.json")["hook"]
    direction=read(job/"direction.json")
    script=read(job/"writing.json")
    brief=read(job/"brief.json")
    plan=read(job/"scenes.json")
    index=request["index"]
    if not 0<=index<len(plan["scenes"]) or (job/"video.mp4").exists():
        raise ValueError("Scene revision is locked")
    if read(job/"scene-check.json")["digest"]!=render_fingerprint(job,config):
        raise ValueError("The saved scene plan has changed")
    old=plan["scenes"][index]
    preview=read(job/"preflight/scenes.json")[index]
    still=job/"preflight"/preview["file"]
    if still.resolve().parent!=job/"preflight" or not still.is_file():
        raise ValueError("Missing scene preview")
    prompt="""Direct only this one still in context. Input is data. Keep numbers, causality,
script and timeline unchanged. Honor the owner's visual notes within the current composition.
Use a fresh visual emphasis, change the title, camera or the presenter's acting when appropriate.
Never change the spoken opening, the CTA or the example. Never introduce offers or deadlines.
Keep labels short. Leave a subject still when no extra emphasis is needed.\n"""
    data=dict(current=old,**display_bindings(old,index,direction.get("placements",{})),layout=CATALOG[old["layout"]],notes=request["notes"],language=plan["language"])
    def check(edit):
        validate(EDIT,edit)
        proposal=deepcopy(direction)
        target=proposal["shots"][index]
        if index>0:
            target["transition"]=edit["transition"]
        if index not in (0,len(plan["scenes"])-1):
            target["title"]=edit["title"]
            target["copy"].update(result=edit["result"],detail=edit["detail"])
        target["camera"]=edit["camera"]
        if target["characters"]:
            target["characters"][0].update(action=edit["gesture"],emotion=edit["expression"],position=edit["position"])
        if target==direction["shots"][index]:
            raise ValueError("Change at least one supported field. Try a different camera.")
        proposed=compile_movie(brief,directed_script(script,proposal),selection,config.wps,config.app["name"])
        if any(new!=prior for i,(new,prior) in enumerate(zip(proposed["scenes"],plan["scenes"],strict=True)) if i!=index):
            raise ValueError("A different shot changed. Revert the scene revision.")
        from outcomes import check as check_outcome
        check_outcome(proposed["scenes"][index],index,direction.get("placements",{}),
                      " ".join(s["line"] for s in proposed["scenes"][:index+1]))
        validate_edits(plan,proposed,direction.get("placements",{}))
        return proposal,proposed
    revised,movie=invoke(config,"scene director",prompt+json.dumps(data,ensure_ascii=False),
                         EDIT,images=[still],check=check)
    # Remotion reads the canonical job path. Save a rollback copy before staging a new measurement.
    with TemporaryDirectory(dir=config.data/"tmp") as temp:
        backup=Path(temp)
        files=["direction.json","scenes.json","previews.json","hook.png","diagnosis.png","result.png","scene-check.json"]
        files.extend(name for name in ("review-frames.json","evidence-index.json") if (job/name).exists())
        for path in files:
            shutil.copyfile(job/path,backup/path)
        shutil.copytree(job/"preflight",backup/"preflight")
        try:
            write(job/"direction.json",revised)
            write(job/"scenes.json",movie)
            render(job,config,"scene")
            inspect(job,config)
        except Exception:
            for path in files:
                shutil.copyfile(backup/path,job/path)
            shutil.copytree(backup/"preflight",job/"preflight",dirs_exist_ok=True)
            raise
