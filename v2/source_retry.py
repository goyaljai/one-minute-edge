"""One bounded fresh-source pass when a cited article cannot be read."""
from jobs import read, status, write

SCRIPT_FILES=("research.json","outline.json","writing.json","brief.json",
              "editorial-original.json","editorial-before-polish.json",
              "editorial-commit.json","editorial-hold.json","final-editor.json",
              "final-proposal.json","resolution.json","shorten-request.json",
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
    """Keep the failed draft, then research once from the original owner request."""
    marker=job/"source-retry.json"
    if ((job/"approval.json").exists() or (job/"video.mp4").exists()
            or not read(job/"request.json").get("automatic")):
        return False
    if marker.exists():
        record=read(marker)
        if record.get("completed"):
            return False
    else:
        if not any(label in str(reason).casefold() for label in ("source inaccessible","source missing")):
            return False
        blocked,available=page_options(job)
        if not blocked or not (job/"editorial-hold.json").exists():
            return False
        record=dict(blocked=blocked,available=available,reason=str(reason)[:500],completed=False)
        # The marker precedes moves so a crash can replay the same archive.
        write(marker,record)
    archive_script(job,job/"source-retry-history")
    write(marker,dict(record,completed=True))
    status(job,"researching","Replacing a source whose article could not be read")
    return True
