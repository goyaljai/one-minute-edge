"""Bounded fresh-source passes when distinct cited articles cannot be read."""
from jobs import read, status, write

MAX_SOURCE_PASSES=3

SCRIPT_FILES=("research.json","outline.json","writing.json","brief.json",
              "editorial-original.json","editorial-before-polish.json",
              "editorial-commit.json","editorial-hold.json","final-editor.json",
              "final-proposal.json","final-line-fallback.json","resolution.json","shorten-request.json",
              "proofread-request.json","copy-repair.json","recovery.json")


def archive_script(job,folder):
    folder.mkdir(mode=0o700,exist_ok=True)
    for path in [*(job/name for name in SCRIPT_FILES),*job.glob("topic-reframe-*.json")]:
        if path.exists() and path.is_file() and not path.is_symlink():
            path.rename(folder/path.name)


def page_options(job):
    blocked=set()
    available=set()
    for path in job.glob("source-pages-*.json"):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            pages=read(path)["review"]["pages"]
            for page in pages:
                url=page["url"]
                if page["status"]=="available":
                    available.add(url)
                elif page["status"] in {"missing","inaccessible"}:
                    blocked.add(url)
        except (KeyError,TypeError,ValueError,OSError):
            continue
    return sorted(blocked-available),sorted(available)


def recover_unreadable_source(job,reason):
    """Keep each failed draft; retry only for a newly unreadable source URL."""
    marker=job/"source-retry.json"
    if ((job/"approval.json").exists() or (job/"video.mp4").exists()
            or not read(job/"request.json").get("automatic")):
        return False
    if marker.exists():
        record=read(marker)
    else:
        record=None
    if record is None or record.get("completed"):
        if not any(label in str(reason).casefold() for label in ("source inaccessible","source missing")):
            return False
        blocked,available=page_options(job)
        if not blocked or not (job/"editorial-hold.json").exists():
            return False
        prior=set(record.get("blocked",())) if record else set()
        attempt=record.get("attempt",1)+1 if record else 1
        if attempt>MAX_SOURCE_PASSES or not set(blocked)-prior:
            return False
        record=dict(blocked=sorted(prior|set(blocked)),
                    available=sorted(set(available)|(set(record.get("available",())) if record else set())),
                    attempt=attempt,reason=str(reason)[:500],completed=False)
        # The marker precedes moves so a crash can replay the same archive.
        write(marker,record)
    attempt=record.get("attempt",1)
    archive=job/("source-retry-history" if attempt==1 else f"source-retry-history-{attempt}")
    archive_script(job,archive)
    write(marker,dict(record,completed=True))
    status(job,"researching","Replacing a source whose article could not be read")
    return True
