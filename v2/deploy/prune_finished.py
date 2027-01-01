"""Remove obsolete repair checkpoints from verified, completed v3 jobs."""
from hashlib import sha256
from pathlib import Path
import argparse
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from config import Settings
from jobs import inherited_ids, lock, read, writable_job


def candidates(job):
    paths=[job/name for name in ("resume-layout","layout-correction")]
    paths.extend((job/"visual-review").glob("before-[0-9]*"))
    paths.extend((job/"visual-review").glob("evidence-*"))
    # Owner-requested scene previews remain reviewable. Automatic jobs have
    # already passed their preflight and never serve those frames after export.
    if not read(job/"approval.json").get("previewFirst"):
        paths.append(job/"preflight")
    return [p for p in paths if p.is_dir() and not p.is_symlink() and p.resolve()==p]


def prune_job(job,*,apply=False):
    if not writable_job(job):
        return 0
    state=read(job/"state.json")
    if state["stage"] not in {"draft","ready","complete"}:
        return 0
    video=job/"video.mp4"
    if not (video.is_file() and (job/"verification.json").is_file() and (job/"review.json").is_file()):
        return 0
    if read(job/"review.json")["videoHash"]!=sha256(video.read_bytes()).hexdigest():
        raise ValueError("The final video changed after review")
    parts=candidates(job)
    size=sum(p.stat().st_size for folder in parts for p in folder.rglob("*") if p.is_file())
    if apply:
        for folder in parts:shutil.rmtree(folder)
    return size


def run(config,*,apply=False):
    totals=[]
    inherited=inherited_ids(config.data)
    for root in (config.data/"jobs",config.data/"corrections"/"jobs"):
        for state in root.glob("*/state.json"):
            job=state.parent
            if not writable_job(job,inherited):continue
            try:
                with lock(job/"execution.lock",wait=False),lock(job/"state.lock"):
                    amount=prune_job(job,apply=apply)
                    if amount:totals.append((job.name,round(amount/1048576)))
            except BlockingIOError:
                continue
    return totals


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--apply",action="store_true")
    options=parser.parse_args()
    result=run(Settings.load(),apply=options.apply)
    print("Removed" if options.apply else "Would remove",len(result),"sets of old repair checkpoints; MiB",sum(n for _,n in result))
