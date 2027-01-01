"""Bounded brief-scoped research after distinct final topic failures."""
from jobs import read, status, write
from source_retry import archive_script


def recover_topic_mismatch(job,reason):
    marker=job/"topic-retry.json"
    if ((job/"approval.json").exists() or (job/"video.mp4").exists()
            or not read(job/"request.json").get("automatic")):
        return False
    record=read(marker) if marker.exists() else None
    if record is None or record.get("completed"):
        objection=str(reason).casefold()
        if (not (job/"editorial-hold.json").exists() or
                not any(phrase in objection for phrase in (
                    "does not answer the owner's topic", "no clear opening answers the owner's topic"))):
            return False
        prior=record.get("reasons",[record["reason"]]) if record else []
        attempt=record.get("attempt",1)+1 if record else 1
        if attempt>2 or str(reason)[:700] in prior:
            return False
        record=dict(reason=str(reason)[:700],reasons=[*prior,str(reason)[:700]],
                    attempt=attempt,completed=False)
        write(marker,record)
    attempt=record.get("attempt",1)
    archive_script(job,job/("topic-retry-history" if attempt==1 else "topic-retry-history-2"))
    write(marker,dict(record,completed=True))
    status(job,"researching","Restoring the original question after a topic mismatch")
    return True
