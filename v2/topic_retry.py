"""One fresh brief-scoped research pass after a final topic mismatch."""
from jobs import read, status, write
from source_retry import archive_script


def recover_topic_mismatch(job,reason):
    marker=job/"topic-retry.json"
    if ((job/"approval.json").exists() or (job/"video.mp4").exists()
            or not read(job/"request.json").get("automatic")):
        return False
    if marker.exists():
        record=read(marker)
        if record.get("completed"):
            return False
    else:
        if ("does not answer the owner's topic" not in str(reason).casefold()
                or not (job/"editorial-hold.json").exists()):
            return False
        record=dict(reason=str(reason)[:700],completed=False)
        write(marker,record)
    archive_script(job,job/"topic-retry-history")
    write(marker,dict(record,completed=True))
    status(job,"researching","Restoring the original question after a topic mismatch")
    return True
