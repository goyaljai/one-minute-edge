"""Private v3 job spool. Rendering is gated on the exact approved script."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import re
import secrets
from tempfile import NamedTemporaryFile
from time import time

from config import ROOT,validate_app
from branding import current_logo, logo_id, save_logo


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        json.dump(value, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


@contextmanager
def lock(path, *, wait=True):
    with path.open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield


def inherited_ids(root):
    """Both editions share a single immutable import index outside job history."""
    path = root / "inherited.json"
    if path.resolve() != path or not path.is_file():
        raise ValueError("Missing or unsafe inherited job index")
    data = read(path)
    if (not isinstance(data, dict) or set(data) != {"version", "jobs"}
            or type(data["version"]) is not int or data["version"] != 1
            or not isinstance(data["jobs"], list)
            or not all(isinstance(i, str) and re.fullmatch("[0-9a-f]{32}", i) for i in data["jobs"])
            or data["jobs"] != sorted(set(data["jobs"]))):
        raise ValueError("Invalid inherited job index")
    return frozenset(data["jobs"])


def prepare_inheritance(root):
    """Only initialize an empty installation. Never guess the origin of existing jobs."""
    index = root / "inherited.json"
    if not index.exists() and not index.is_symlink():
        with lock(root / "inherited.lock"):
            if not index.exists() and not index.is_symlink():
                if any((root / "jobs").iterdir()) or (root / "corrections").exists():
                    raise ValueError("Missing inherited job index for an existing installation")
                write(index, {"version": 1, "jobs": []})
    inherited_ids(root)


def owner_root(job):
    root = job.parent.parent
    if root.name == "corrections" and not (root / "inherited.json").exists():
        return root.parent
    return root


def writable_job(job, inherited=None):
    """Only V3 submissions may run. A partial import index must never opt old jobs in."""
    root = owner_root(job)
    if inherited is None:
        inherited = inherited_ids(root)
    if (job.name in inherited or job.parent.name != "jobs"
            or not re.fullmatch("[a-f0-9]{32}", job.name) or job.resolve() != job):
        return False
    # Corrections inherit the original's creation record, never their own eligibility.
    marker = root / "jobs" / job.name / "v3-created.json"
    return marker.is_file() and marker.resolve() == marker and read(marker) == {"id": job.name}


def require_writable(job):
    if not writable_job(job):
        raise ValueError("Inherited jobs are read-only")


def lookup(config, ident):
    folder = config.data / "jobs" / ident
    if (not re.fullmatch("[0-9a-f]{32}", ident) or folder.resolve() != folder
            or not (folder / "state.json").is_file()):
        raise KeyError("Job not found")
    return folder


def status(job, stage, message):
    write(job / "state.json", dict(id=job.name, stage=stage, message=message, updated=time()))


def new_folder(config):
    if config.preview:
        raise ValueError("Preview sessions cannot create jobs")
    job = config.data / "jobs" / secrets.token_hex(16)
    if job.name in inherited_ids(config.data):
        raise ValueError("Reserved inherited job ID")
    job.mkdir(mode=0o700)
    write(job / "v3-created.json", {"id": job.name})
    save_logo(job, current_logo(config.data))
    return job


def job_app(job, config):
    request=job/"request.json"
    custom=read(request).get("app") if request.is_file() else None
    if custom is None:
        return config.app
    result=validate_app(custom["name"],custom["storeUrl"])
    return dict(**result,icon="",screenshots=[],courses=[])


def fingerprint(job, selection, config):
    payload = [read(job / "brief.json"), read(job / "writing.json"), selection, config.wps, job_app(job,config)]
    request = job / "request.json"
    if request.is_file() and "appearance" in read(request):
        from appearance import choices
        payload.append(choices(read(request)))
    if logo := logo_id(job):
        payload.append(logo)
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def approve(job, selection, config, *, reviewer="owner"):
    require_writable(job)
    with lock(job / "state.lock"):
        if read(job / "state.json")["stage"] != "script":
            raise ValueError("This job is no longer awaiting approval")
        if type(selection) != int or selection not in range(3):
            raise ValueError("Select one of the three openings")
        write(job / "approval.json", dict(hook=selection, timestamp=time(), reviewedBy=reviewer,
                                         digest=fingerprint(job, selection, config)))
        status(job, "queued", "Waiting for direction")


def check_approval(job, config):
    approval = read(job / "approval.json")
    if approval["digest"] != fingerprint(job, approval["hook"], config):
        raise ValueError("Script or settings changed after approval")
    return approval["hook"]


def pending_owner_repair(job):
    """A repair renders in place. Its working files are not owner previews yet."""
    approval = job / "approval.json"
    return (approval.is_file() and read(approval).get("previewFirst", False)
            and any(read(path)["outcome"] == "in progress"
                    for path in (job / "visual-review").glob("attempt-*.json"))
            and writable_job(job))


def sample_manifest(job):
    """Seal the exact approved event evidence. Safe to retain when PNGs are pruned."""
    folder=job/"preflight"
    allowed={r["frame"]:folder/(r["role"]+".png") for r in read(folder/"previews.json")}
    result={}
    for n in read(folder/"evidence.json"):
        path=allowed.get(n,folder/f"{n}.png")
        if path.parent!=folder or path.resolve()!=path or not path.is_file():
            raise ValueError(f"Missing or unsafe sampled frame {n}")
        result[str(n)]=hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def render_fingerprint(job, config):
    """Bind the one render to the script, stills, scene plan and pinned art."""
    selection = check_approval(job, config)
    digest = hashlib.sha256(fingerprint(job, selection, config).encode())
    files = [job / name for name in ("scenes.json", "previews.json", "hook.png",
                                    "diagnosis.png", "result.png")]
    files.extend(sorted((job / "assets").glob("*/*")))
    if (job/"placements.json").exists():
        files.append(job/"placements.json")
    if (job/"request.json").is_file():
        from appearance import choices
        if choices(read(job/"request.json"))["animation"]:
            files.append(job/"palette.json")
    manifest=job/"evidence-index.json"
    if manifest.exists():
        if (job/"preflight").is_dir() and sample_manifest(job)!=read(manifest):
            raise ValueError("Approved event previews changed. Measure and approve the candidate again")
        files.append(manifest)
    if read(job/"approval.json").get("previewFirst"):
        files.extend(sorted((job/"preflight").glob("*")))
    for path in files:
        if path.resolve() != path or not path.is_file():
            raise ValueError("A preview or asset is missing or unsafe")
        digest.update(str(path.relative_to(job)).encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def approve_stills(job, config, expected, *, reviewer="owner"):
    require_writable(job)
    with lock(job / "state.lock"):
        if read(job / "state.json")["stage"] not in {"stills","approved_render"} or (job / "video.mp4").exists():
            raise ValueError("The job is not awaiting stills approval")
        if render_fingerprint(job, config) != expected:
            raise ValueError("The preview changed. Review the current frames before rendering.")
        write(job / "stills-approval.json", dict(digest=expected,timestamp=time(),reviewedBy=reviewer))
        status(job, "render_queued", "Stills approved · waiting to render once")


def check_render_approval(job, config):
    if read(job / "stills-approval.json")["digest"] != render_fingerprint(job,config):
        raise ValueError("Approved stills or inputs changed before rendering")
