"""Single-consumer v2 worker with a one-time pilot preview checkpoint."""
import argparse
import os
import subprocess
import shutil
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
from production import prepare_script
from scene_edit import adjust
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
        status(job, "draft", "Draft · ready for your review" if (job/"logo.png").is_file()
               else "Draft · upload your app logo for future videos")


def accept_preflight(job, config):
    folder=job/"preflight"
    samples=read(folder/"layout.json")
    previews=read(folder/"previews.json")
    covered={sample["frame"] for sample in samples}
    plan=read(job/"scenes.json")
    if (0 not in covered or len(previews)!=3 or any(p["frame"] not in covered for p in previews)
            or any(not any(abs(n-(s["start"]+min(s["duration"]-1,event["offset"]+14)))<=4 for n in covered)
                   for s in plan["scenes"] for event in s["events"])):
        raise ValueError("The preview does not cover the complete event plan")
    for sample in samples:
        if sample["issues"] or not sample.get("count"):
            raise ValueError(f"Preview frame {sample['frame']} needs a layout change. {sample['issues']}")
    for role in ("hook","diagnosis","result"):
        shutil.copyfile(folder/(role+".png"),job/(role+".png"))
    write(job/"previews.json",previews)
    check_previews(job)
    if read(job/"approval.json").get("previewFirst"):
        gallery=read(folder/"scenes.json")
        if len(gallery)!=len(plan["scenes"]) or any(row["frame"] not in covered for row in gallery):
            raise ValueError("A scene preview is missing")
        write(job/"scene-check.json",dict(digest=render_fingerprint(job,config)))
        status(job,"scene_review","Check the scene stills. You can adjust individual shots before the one render.")
        return False
    status(job,"stills","Preview checks passed")
    approve_stills(job, config, render_fingerprint(job, config), reviewer="layout-check")
    return True


def process(job, config):
    try:
        stage = read(job/"state.json")["stage"]
        if stage in {"research_queued","researching","writing"}:
            prepare_script(job,config)
            return
        selection = check_approval(job, config)
        if stage=="scene_queued":
            try:
                adjust(job,config,run_renderer,accept_preflight)
            except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
                status(job,"scene_review","Scene unchanged. "+str(exc)[:320])
            return
        if stage=="approved_render":
            digest=read(job/"scene-check.json")["digest"]
            approve_stills(job,config,digest,reviewer="owner")
            stage="render_queued"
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
        direction=read(job / "direction.json")
        if "resources" in direction:
            for spec in direction["resources"]:
                acquire(config, job, {k:v for k,v in spec.items() if k!="kind"},kind=spec["kind"])
            write(job/"placements.json",direction["placements"])
        elif any(s["layout"] in ("hero", "split") for s in read(job / "scenes.json")["scenes"]):
            if not (job/"assets").is_dir():
                raise ValueError("The approved composition is missing its gallery. Request direction again.")
        status(job, "previewing", "Checking the layout at each visual change")
        run_renderer(job,config,"preflight")
        if accept_preflight(job,config):
            finish(job,config,selection,"render_queued")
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
                if state["stage"] in {"research_queued","researching","writing","queued", "directing", "previewing", "artwork",
                                      "scene_queued","approved_render","render_queued", "rendering", "checking", "reviewing"}:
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
