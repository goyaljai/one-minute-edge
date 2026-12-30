"""Private v2 job spool. Rendering is gated on the exact approved script."""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import re
import secrets
from tempfile import NamedTemporaryFile
from time import time

from config import ROOT
from branding import current_logo, logo_id, save_logo
from contracts import WRITING, validate
from timeline import validate_brief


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


def lookup(config, ident):
    folder = config.data / "jobs" / ident
    if (not re.fullmatch("[0-9a-f]{32}", ident) or folder.resolve() != folder
            or not (folder / "state.json").is_file()):
        raise KeyError("Job not found")
    return folder


def status(job, stage, message):
    write(job / "state.json", dict(id=job.name, stage=stage, message=message, updated=time()))


def pilot():
    writing = validate(WRITING, read(ROOT / "fixtures/android.json"))
    briefs = read(ROOT / "fixtures/topics.json")
    brief = next(row for row in briefs if row["id"] == writing["topicId"])
    return validate_brief(brief), writing


def create(config, *, prepared=None):
    if config.preview:
        raise ValueError("Preview sessions cannot create jobs")
    brief, writing = prepared if prepared else pilot()
    validate_brief(brief)
    validate(WRITING, writing)
    if brief["id"] != writing["topicId"]:
        raise ValueError("Writing must belong to the chosen topic")
    job = config.data / "jobs" / secrets.token_hex(16)
    job.mkdir(mode=0o700)
    write(job / "brief.json", brief)
    write(job / "writing.json", writing)
    save_logo(job, current_logo(config.data))
    status(job, "script", "Choose a hook and approve the script")
    return job


def fingerprint(job, selection, config):
    payload = [read(job / "brief.json"), read(job / "writing.json"), selection, config.wps, config.app]
    if logo := logo_id(job):
        payload.append(logo)
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def approve(job, selection, config, *, reviewer="owner"):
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


def render_fingerprint(job, config):
    """Bind the one render to the script, stills, scene plan and pinned art."""
    selection = check_approval(job, config)
    digest = hashlib.sha256(fingerprint(job, selection, config).encode())
    files = [job / name for name in ("scenes.json", "previews.json", "hook.png",
                                    "diagnosis.png", "result.png")]
    files.extend(sorted((job / "assets").glob("*/*")))
    for path in files:
        if path.resolve() != path or not path.is_file():
            raise ValueError("A preview or asset is missing or unsafe")
        digest.update(str(path.relative_to(job)).encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def approve_stills(job, config, expected, *, reviewer="owner"):
    with lock(job / "state.lock"):
        if read(job / "state.json")["stage"] != "stills" or (job / "video.mp4").exists():
            raise ValueError("The job is not awaiting stills approval")
        if render_fingerprint(job, config) != expected:
            raise ValueError("The preview changed. Review the current frames before rendering.")
        write(job / "stills-approval.json", dict(digest=expected,timestamp=time(),reviewedBy=reviewer))
        status(job, "render_queued", "Stills approved · waiting to render once")


def check_render_approval(job, config):
    if read(job / "stills-approval.json")["digest"] != render_fingerprint(job,config):
        raise ValueError("Approved stills or inputs changed before rendering")
