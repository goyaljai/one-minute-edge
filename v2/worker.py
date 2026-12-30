"""Single-consumer v2 worker with a one-time pilot preview checkpoint."""
import argparse
import os
import subprocess
import time

from config import ROOT, Settings
from companions import recording_material
from critic import needs_attention, review_export
from frame_audit import audit_movie
from director import direct
from artwork import acquire
from jobs import (approve_stills, check_approval, check_render_approval, lock,
                  lookup, read, render_fingerprint, status, write)
from timeline import NeedsRewrite, compile_movie
from verify import check_previews, check_mp4


def run_renderer(job, config, mode):
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG")}
    env.update(STUDIO_V2_DATA=str(config.data), TMPDIR=str(config.data / "tmp"),
               XDG_CACHE_HOME=str(config.data / "tmp"), XDG_CONFIG_HOME=str(config.data / "tmp"))
    result = subprocess.run(["node", "motion/render.mjs", str(job), mode], env=env,
                            cwd=ROOT, capture_output=True, text=True,
                            timeout=3600 if mode=="video" else 360)
    if result.returncode:
        (job / f"{mode}-error.txt").write_text(result.stderr[-5000:])
        raise RuntimeError(f"Could not produce {mode}. Check the job's local {mode} log.")


def finish(job, config, selection, stage):
    check_render_approval(job, config)
    check_previews(job)
    writing = read(job/"writing.json")
    written = dict(writing, shots=read(job/"direction.json")["shots"])
    movie = compile_movie(read(job/"brief.json"), written, selection, config.wps, config.app["name"])
    if movie != read(job/"scenes.json"):
        raise ValueError("Timeline does not match the approved writing and direction")
    if not (job / "video.mp4").exists():
        if stage != "render_queued" or (job / "video.partial.mp4").exists():
            raise RuntimeError("Render interrupted. Inspect the saved job before trying again.")
        status(job, "rendering", "Rendering the approved draft")
        run_renderer(job, config, "video")
    status(job, "checking", "Checking the silent video and frame layout")
    verification = check_mp4(job)
    verification["decoded"] = audit_movie(job)
    verification["recording"] = recording_material(job,config)
    write(job / "verification.json",verification)
    status(job,"reviewing","Reviewing the frames decoded from this export")
    review = review_export(job,config)
    if needs_attention(review):
        status(job,"draft","Draft · reviewer flagged issues. Check the findings before sharing.")
    else:
        status(job, "draft", "Draft · app icon and screenshots pending")


def process(job, config):
    try:
        selection = check_approval(job, config)
        stage = read(job/"state.json")["stage"]
        if stage in {"render_queued", "rendering", "checking", "reviewing"}:
            finish(job, config, selection, stage)
            return
        if stage not in {"queued","directing","artwork","previewing"}:
            return
        if not (job / "scenes.json").exists():
            status(job, "directing", "Planning the visual story")
            direction, movie = direct(job, read(job / "brief.json"), read(job / "writing.json"),
                                      selection, config)
            write(job / "direction.json", direction)
            write(job / "scenes.json", movie)
        status(job, "artwork", "Checking reusable artwork and reviewing new illustrations")
        if any(s["layout"] in ("hero", "split") for s in read(job / "scenes.json")["scenes"]):
            requests = read(job / "direction.json").get("illustrations")
            if requests is None:
                # The approved pilot predates illustration briefs in director responses.
                requests = read(ROOT / "art/requests.json")
            for slot, request in requests.items():
                acquire(config, job, {**request, "slot":slot})
        status(job, "previewing", "Preparing the three review frames")
        run_renderer(job, config, "stills")
        check_previews(job)
        status(job, "stills", "Draft · waiting for your review of the three stills")
    except NeedsRewrite as error:
        status(job, "rewrite", str(error))
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError, KeyError) as error:
        status(job, "review" if (job/"video.mp4").is_file() else "failed", str(error)[:400])


def work(config, once=False):
    if config.preview:
        raise ValueError("No worker is allowed in a read-only preview")
    config.prepare()
    with lock(config.data / "worker.lock", wait=False):
        while True:
            pending = []
            for path in (config.data / "jobs").iterdir():
                try:
                    job = lookup(config, path.name)
                except KeyError:
                    continue
                state = read(job / "state.json")
                if state["stage"] in {"queued", "directing", "previewing", "artwork",
                                      "render_queued", "rendering", "checking", "reviewing"}:
                    pending.append((state["updated"], job))
            if pending:
                process(min(pending)[1], config)
            if once:
                return
            if not pending:
                time.sleep(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    actions=parser.add_mutually_exclusive_group()
    actions.add_argument("--once", action="store_true")
    actions.add_argument("--approve-stills", metavar="JOB_ID", help="Queue the reviewed pilot once and exit")
    actions.add_argument("--verify", metavar="JOB_ID", help="Recheck an existing export without rendering")
    options = parser.parse_args()
    os.nice(max(0, 15 - os.nice(0)))
    settings=Settings.load()
    if settings.preview:
        raise SystemExit("Preview mode cannot run jobs")
    if options.verify:
        with lock(settings.data/"worker.lock",wait=False):
            folder=lookup(settings,options.verify)
            if not (folder/"video.mp4").is_file() or read(folder/"state.json")["stage"] not in {"draft","review","checking"}:
                raise ValueError("Expected an existing draft")
            status(folder,"checking","Checking the existing export")
            process(folder,settings)
            if read(folder/"state.json")["stage"]!="draft":
                raise SystemExit("Review the checks in the job before using the draft.")
    elif options.approve_stills:
        folder=lookup(settings,options.approve_stills)
        check_previews(folder)
        approve_stills(folder,settings,render_fingerprint(folder,settings))
    else:
        work(settings, options.once)
