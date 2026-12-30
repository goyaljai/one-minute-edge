"""Prepare a minimal read-only web snapshot under the v2 worktree."""
from pathlib import Path
import json
import os
import re
import secrets
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/".work/preview-web"
ENV=ROOT/".work/preview.env"


def publish(source,destination):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Only regular preview files may be published")
    destination.parent.mkdir(parents=True,exist_ok=True)
    tmp=destination.with_name("."+destination.name+".partial")
    shutil.copyfile(source,tmp)
    tmp.chmod(0o644)
    tmp.replace(destination)


def prepare(job):
    ident=job.name
    if not re.fullmatch(r"[a-f0-9]{32}",ident) or job.resolve()!=job:
        raise ValueError("Invalid job")
    (ROOT/".work").mkdir(exist_ok=True,mode=0o700)
    if not ENV.exists():
        with os.fdopen(os.open(ENV,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as env:
            env.write(f"STUDIO_V2_DATA=/opt/preview\nSTUDIO_V2_PREVIEW={ident}\n")
            env.write("STUDIO_V2_SECRET="+secrets.token_hex(32)+"\n")
            env.write("STUDIO_V2_ACCESS="+secrets.token_hex(32)+"\n")
    if f"STUDIO_V2_PREVIEW={ident}" not in ENV.read_text().splitlines():
        raise ValueError("Use an independent deployment for a different job")
    for path in ("app.py","artwork.py","agent.py","config.py","contracts.py","jobs.py","branding.py",
                 "timeline.py","motion/catalog.json","templates/studio.html",
                 "static/studio.css","static/progress.js","static/preview.js"):
        publish(ROOT/path,WEB/path)
    root=WEB/"preview"
    (WEB/"deps").mkdir(exist_ok=True)
    for folder in ("jobs","tmp","library"):
        (root/folder).mkdir(parents=True,exist_ok=True)
    for meta in (job/"assets").glob("*/asset.json"):
        asset=json.loads(meta.read_text())
        if asset["fallback"]:
            continue
        if not re.fullmatch(r"[a-f0-9]{20}-[0-9]+",asset["id"]):
            raise ValueError("Invalid versioned asset")
        for name in ("asset.json","preview.png"):
            publish(meta.parent/name,root/"library"/asset["id"]/name)
    destination=root/"jobs"/ident
    state=json.loads((job/"state.json").read_text())
    state["hasLogo"]=(job/"logo.png").is_file()
    fields=["brief.json","writing.json","previews.json","hook.png","diagnosis.png","result.png"]
    if (job/"progress.json").is_file():
        fields.append("progress.json")
    if state["stage"] in ("draft","review"):
        fields.extend(["video.mp4","verification.json","sources.json","recording_script.md",
                       "post.txt","captions.srt"])
        if (job/"review.json").is_file():
            fields.append("review.json")
    for name in fields:
        publish(job/name,destination/name)
    # No approval hash, prompts, local filesystem names, auth or working files.
    approval={"hook":json.loads((job/"approval.json").read_text())["hook"]}
    (destination/"approval.json").write_text(json.dumps(approval))
    if state["stage"]=="review":
        state["message"]="Draft · review pending"
    temp=destination/".state.partial"
    temp.write_text(json.dumps(state))
    temp.replace(destination/"state.json")
    print("Read-only snapshot:",ident,state["stage"])


if __name__=="__main__":
    os.umask(0o022)
    prepare(ROOT/"runtime"/"jobs"/sys.argv[1])
