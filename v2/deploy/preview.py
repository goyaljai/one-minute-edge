"""Prepare a minimal read-only web snapshot under the v3 worktree."""
from pathlib import Path
import json
from hashlib import sha256
import os
import re
import secrets
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/".work/preview-web"
ENV=ROOT/".work/preview.env"


# Allowlist only web dependencies. In particular do not ship worker credentials,
# CLI state, the live spool or the Remotion build to either web sandbox.
WEB_CODE = (
    "app.py", "editor.py", "appearance.py", "critic.py", "companions.py", "artwork.py", "agent.py",
    "config.py", "contracts.py", "jobs.py", "branding.py", "brand_kit.py", "pairing.py",
    "queue_view.py", "corrections.py", "promotion.py", "posters.py", "allowance.py",
    "timeline.py", "display.py", "calculations.py", "publication.py",
    "motion/catalog.json", "motion/moves.json", "motion/display.json",
)


def publish(source,destination):
    if source.is_symlink() or not source.is_file():
        raise ValueError("Only regular preview files may be published")
    destination.parent.mkdir(parents=True,exist_ok=True)
    tmp=destination.with_name("."+destination.name+".partial")
    shutil.copyfile(source,tmp)
    tmp.chmod(0o644)
    tmp.replace(destination)


def stage(ident):
    if not re.fullmatch(r"[a-f0-9]{32}",ident):
        raise ValueError("Invalid job")
    (ROOT/".work").mkdir(exist_ok=True,mode=0o700)
    if not ENV.exists():
        with os.fdopen(os.open(ENV,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as env:
            env.write(f"STUDIO_V3_DATA=/opt/preview\nSTUDIO_V3_PREVIEW={ident}\n")
            env.write("STUDIO_V3_SECRET="+secrets.token_hex(32)+"\n")
            env.write("STUDIO_V3_ACCESS="+secrets.token_hex(32)+"\n")
    if f"STUDIO_V3_PREVIEW={ident}" not in ENV.read_text().splitlines():
        raise ValueError("Use an independent deployment for a different job")
    for path in WEB_CODE + ("templates/studio.html","static/studio.css","static/progress.js","static/preview.js"):
        publish(ROOT/path,WEB/path)
    root=WEB/"preview"
    (WEB/"deps").mkdir(exist_ok=True)
    for folder in ("jobs","tmp","library"):
        (root/folder).mkdir(parents=True,exist_ok=True)
    return root


def restage():
    """Restage the current code around a copied, already sanitized pilot."""
    root = WEB / "preview"
    jobs = list((root / "jobs").iterdir())
    if len(jobs) != 1 or jobs[0].resolve()!=jobs[0] or not jobs[0].is_dir():
        raise ValueError("Expected one private pilot snapshot")
    if any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("Unsafe pilot snapshot")
    state = json.loads((jobs[0]/"state.json").read_text())
    if jobs[0].name!=state.get("id"):
        raise ValueError("Pilot snapshot identity mismatch")
    stage(jobs[0].name)


def prepare(job):
    if job.resolve()!=job:
        raise ValueError("Invalid job")
    ident=job.name
    root=stage(ident)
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
    if state["stage"] in ("draft","review","ready","complete"):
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


def add_motion(source, ident):
    if source.resolve()!=source or source.parent!=ROOT/".work/motion-study/jobs":
        raise ValueError("Unrecognized study path")
    if json.loads((source/"approval.json").read_text())["source"]!=ident:
        raise ValueError("This exercise is for a different pilot")
    proof=json.loads((source/"proof.json").read_text())
    if proof["hash"]!=sha256((source/"motion.mp4").read_bytes()).hexdigest():
        raise ValueError("Movie changed after review")
    destination=WEB/"preview/jobs"/ident/"motion"
    for name in ["motion.mp4",*[f"still-{i}.png" for i in range(1,10)],"proof.json"]:
        publish(source/name,destination/name)


if __name__=="__main__":
    os.umask(0o022)
    if sys.argv[1:]==["--restage"]:
        restage()
        raise SystemExit(0)
    prepare(ROOT/"runtime"/"jobs"/sys.argv[1])
    if "--motion" in sys.argv:
        add_motion(ROOT/".work/motion-study/jobs"/(ROOT/".work/motion-folder").read_text().strip(),sys.argv[1])
