"""Media may be downloaded independently of the owner's publication decision."""
from hashlib import sha256

from jobs import read, write, job_app


def file_hash(path):
    with path.open("rb") as stream:
        h=sha256()
        for block in iter(lambda:stream.read(1024*1024),b""):
            h.update(block)
        return h.hexdigest()


def controlled(job):
    # Review files from before this protocol are historical, not evidence of acceptance.
    return any((job/path).exists() for path in ("release-gate.json","evidence-index.json","review-frames.json"))


def audit(job,config):
    """Run even if a model timed out or rated every category five."""
    from mechanics import signals
    from evidence import index_for
    from quality import inspect_plan
    movie=read(job/"scenes.json")
    placements=read(job/"placements.json") if (job/"placements.json").is_file() else {}
    issues=inspect_plan(movie,placements)
    evidence=signals(job,index_for(movie,placements))
    motion=[row for row in evidence["findings"] if row["severity"]!="minor"]
    issues.extend(f'{row["sceneId"]} · {row["category"]} · {row["observation"]}' for row in motion)
    # Keep the calibrated still reviewer frozen. Audit temporal order on the actual
    # encode as a separate mandatory gate, including when an agent says "pass".
    from optical import verify
    try:
        physical=verify(job) if placements.get("instruments") else {"applicable":False,"failures":[]}
        issues.extend(row["id"]+" · "+row["issue"] for row in physical["failures"])
    except (OSError,ValueError,KeyError,TypeError,IndexError,ArithmeticError) as exc:
        physical={"failures":[{"issue":"Unable to establish optical evidence"}]}
        issues.append(f"Optical evidence could not be verified ({type(exc).__name__})")
    app=job_app(job,config)
    if not app["storeUrl"] or app["storeUrl"] not in (job/"post.txt").read_text().splitlines():
        issues.append("Post must contain the exact configured app link")
    if not app["name"] or app["name"]!=movie["appName"]:
        issues.append("Displayed app name differs from the selected app")
    result={"videoHash":file_hash(job/"video.mp4"),"ownerRequired":True,"issues":issues,
            "measurements":evidence,"optical":physical,"planHash":file_hash(job/"scenes.json")}
    write(job/"release-gate.json",result)
    return result


def blockers(job):
    if not (job/"release-gate.json").is_file():
        return ["Independent technical evidence missing"]
    verdict=read(job/"release-gate.json")
    if (verdict.get("videoHash")!=file_hash(job/"video.mp4") or
            verdict.get("planHash")!=file_hash(job/"scenes.json")):
        return ["Export or storyboard changed after technical review"]
    if not isinstance(verdict.get("issues"),list) or not isinstance(verdict.get("measurements",{}).get("findings"),list):
        return ["Incomplete technical evidence"]
    failures=list(verdict["issues"])
    for row in verdict.get("optical",{}).get("failures",[]):
        if row["issue"] not in " ".join(failures):
            failures.append(row["issue"])
    for row in verdict["measurements"]["findings"]:
        if row["severity"]!="minor" and not any(row["observation"] in item for item in failures):
            failures.append(row["observation"])
    return failures
