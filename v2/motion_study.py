"""An isolated excerpt for review. It can never create a queue entry or a publishable film."""
from pathlib import Path
from uuid import uuid4
import os
import shutil
import subprocess
import sys

from config import ROOT, Settings
from contracts import CATALOG, PRESETS, SCENE, validate
from jobs import check_render_approval, lookup, read, write
from timeline import caption_groups,verify_illustration


def study(source, test):
    base=read(source/"scenes.json")
    data=base["scenes"][0]["diagram"]
    scenes=[]
    samples=[]
    cursor=0
    for i,b in enumerate(test["beats"]):
        item=CATALOG[b["layout"]]
        line=" ".join(b["groups"])
        verify_illustration(data,[line])
        frames=b["frames"]
        m={**PRESETS[b["move"]["preset"]],**b["move"]}
        actors=[dict(id="bit",action="point",emotion="shocked",position="right")] if item.get("presenter") else []
        events=[dict(action=k,offset=t) for k,t in zip(item["sequence"],b["offsets"],strict=True)]
        s=dict(id=f"beat-{i}",start=cursor,duration=frames,layout=b["layout"],title=b["title"],line=line,
            tag="fiction" if i<2 else "fact",claimIds=[] if i<2 else ["refresh"],
            stress=b["stress"],delivery=m["reason"],diagram=data,format="B",characters=actors,events=events,
            captions=caption_groups(b["groups"],b["stress"],frames),move=m,preview=item.get("preview"),
            camera="locked",transition="match",set="phone",
            copy=dict(label="Illustrative trace",result=b["result"],detail=b["detail"]))
        scenes.append(validate(SCENE,s))
        first=cursor+m["start"]
        # For an unfolding object, maximum deformation is halfway through the move.
        peak=first+(m["duration"]//2 if m["preset"]=="morph" else m["duration"])
        samples.append(dict(move=m["preset"],frames=[max(cursor,first-1),peak,cursor+frames-1]))
        cursor+=frames
    if cursor!=360 or scenes[0]["line"]!=base["scenes"][0]["line"]:
        raise ValueError("Study must keep the approved hook and run for 12 seconds")
    return dict(base,frames=cursor,scenes=scenes,topic=test["title"]),samples


def run(folder,mode):
    subprocess.run(["node","motion/render.mjs",str(folder),mode,"--test"],check=True,cwd=ROOT,
        env=dict(os.environ,STUDIO_V2_DATA=str(folder.parent.parent)),timeout=900)


if __name__=="__main__":
    config=Settings.load()
    pointer=ROOT/".work/motion-folder"
    if sys.argv[1]=="prepare":
        source=lookup(config,sys.argv[2])
        check_render_approval(source,config)
        movie,samples=study(source,read(ROOT/"fixtures/motion-study.json"))
        job=ROOT/".work/motion-study/jobs"/uuid4().hex
        job.mkdir(mode=0o700,parents=True)
        shutil.copytree(source/"assets",job/"assets")
        write(job/"scenes.json",movie)
        write(job/"samples.json",samples)
        write(job/"approval.json",dict(scope="excerpt only",source=source.name))
        pointer.write_text(job.name)
        run(job,"exercise-check")
    else:
        job=ROOT/".work/motion-study/jobs"/pointer.read_text().strip()
        if sys.argv[1]!="render" or (job/"motion.mp4").exists():
            raise ValueError("Only one reviewed excerpt is allowed per prepared study")
        run(job,"exercise")
