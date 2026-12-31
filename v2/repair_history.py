"""Bounded repair ledger with an incumbent snapshot, including pinned artwork."""
import json
from hashlib import sha256
from pathlib import Path
import shutil
from jobs import read,write

LIMIT=2
FILES=("direction.json","scenes.json","placements.json","previews.json","scene-check.json",
       "stills-approval.json","hook.png","diagnosis.png","result.png","evidence-index.json","review-frames.json")
TREES=("preflight","assets")


def paths(job):
    return [*FILES,*(p.name for p in job.glob("asset-review-*.json"))]


def snapshot(job,n):
    folder=job/"visual-review"
    archive=folder/f"before-{n}"
    tmp=folder/f".snapshot-{n}"
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(mode=0o700)
    for name in paths(job):
        if (job/name).is_file():
            shutil.copyfile(job/name,tmp/name)
    for name in TREES:
        if (job/name).is_dir():
            shutil.copytree(job/name,tmp/name)
    if archive.exists():
        shutil.rmtree(archive)
    tmp.rename(archive)
    return archive


def restore(job,archive):
    for name in set(paths(archive)+paths(job)):
        if (archive/name).is_file():
            shutil.copyfile(archive/name,job/name)
        else:
            (job/name).unlink(missing_ok=True)
    for name in TREES:
        if (job/name).exists():
            shutil.rmtree(job/name)
        if (archive/name).is_dir():
            shutil.copytree(archive/name,job/name)


def record(path,row,outcome,reason,**extra):
    row.update(outcome=outcome,reason=str(reason),**extra)
    write(path,row)


def recover(job):
    # A crash after writing stills-approval but before the blind vote must never win.
    changed=False
    for path in sorted((job/"visual-review").glob("attempt-*.json")):
        row=read(path)
        if row["outcome"]!="in progress":
            continue
        archive=path.parent/f"before-{row['attempt']}"
        if archive.is_dir():
            restore(job,archive)
            outcome="preview rolled back"
        else:
            outcome="proposal failed"
        record(path,row,outcome,"Interrupted before both comparisons finished")
        changed=True
    return changed


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def ids(job):
    return dict(storyboard=digest(read(job/"scenes.json")),direction=digest(read(job/"direction.json")),
                placements=digest(read(job/"placements.json") if (job/"placements.json").exists() else {}))
