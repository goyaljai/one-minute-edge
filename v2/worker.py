"""Single-consumer v3 worker with a one-time pilot preview checkpoint."""
import argparse
import os
import subprocess
import shutil
import time
import sys
from dataclasses import replace
from jobs import inherited_ids, job_app, pending_owner_repair, require_writable, writable_job
from repair_history import RepairDeferred, request_owner_review
from threading import Thread
from allowance import refresh

from config import ROOT, Settings
from agent import rejected_by
from companions import recording_material
from critic import DIMENSIONS, needs_attention, review_export
from frame_audit import audit_movie
from director import direct
from storyboard import directed_script
from artwork import acquire
from asset_requests import reconcile_assets
from branding import current_logo
from jobs import (approve_stills, check_approval, check_render_approval, lock,
                  lookup, read, render_fingerprint, status, write)
from timeline import NeedsRewrite, compile_movie
from production import prepare_script
from appearance import ensure_palette
from script_check import review_script,check_resume,EditorialHold
from source_retry import recover_unreadable_source
from topic_retry import recover_topic_mismatch
from scene_edit import adjust
from verify import check_previews, check_mp4
from queue_view import ACTIVE,order,test_ids
from visual_review import review_before_encode,recover_interrupted_repair
from corrections import edition,edition_settings,pending_editions,queue_correction,queue_reviewed_drafts,verify_source
from deploy.prune_finished import prune_job
from promotion import promote_ready,reconcile


def run_renderer(job, config, mode):
    require_writable(job)
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG")}
    root=config.data
    if job.parent!=root/"jobs":
        if job!=edition(config,job.name):
            raise ValueError("Unexpected export path")
        root=edition_settings(config).data
    env.update(STUDIO_V3_DATA=str(root), TMPDIR=str(config.data / "tmp"),
               XDG_CACHE_HOME=str(config.data / "tmp"), XDG_CONFIG_HOME=str(config.data / "tmp"))
    if mode in {"preflight","scene"}:
        from evidence import events
        placements=read(job/"placements.json") if (job/"placements.json").exists() else {}
        frames=[n for shot in read(job/"scenes.json")["scenes"] for n in events(shot,placements)]
        write(job/"review-frames.json",frames)
    result = subprocess.run(["node", "motion/render.mjs", str(job), mode], env=env,
                            cwd=ROOT, capture_output=True, text=True,
                            timeout=3600 if mode in {"video","proof"} else 360)
    if result.returncode:
        (job / f"{mode}-error.txt").write_text(result.stderr[-5000:])
        raise RuntimeError(f"Could not produce {mode}. Check the job's local {mode} log.")


def service_timeout(job,config,error):
    """Bound provider retries per job so an outage cannot spend tokens forever."""
    require_writable(job)
    state=read(job/"state.json")
    stage=state["stage"]
    if stage=="visual_review" and request_owner_review(job,config):
        return
    history=job/"service-timeouts.json"
    counts=read(history) if history.is_file() else {}
    counts[stage]=counts.get(stage,0)+1
    write(history,counts)
    limit=2 if stage=="visual_review" else 4
    if counts[stage]<=limit:
        write(job/"state.json",{**state,"message":str(error)[:320],
                                 "retryAfter":time.time()+180,"updated":time.time()})
        return
    if stage=="visual_review":
        # The checked stills remain valid. Export one labelled draft when the
        # independent service cannot return a verdict after bounded retries.
        try:
            check_render_approval(job,config)
            assessment=dict(scores={name:1 for name in DIMENSIONS},
                            verdict="Independent visual review unavailable",
                            limits="Provider timed out after bounded attempts; inspect before publishing.",
                            findings=[])
            write(job/"visual-verdict.json",dict(digest=render_fingerprint(job,config),
                                                   passed=False,rounds=0,assessment=assessment,
                                                   error=str(error)[:300]))
            status(job,"render_queued","Review service unavailable · rendering a labelled draft")
        except (ValueError,OSError,KeyError) as invalid:
            status(job,"failed","Preview approval could not be verified: "+str(invalid)[:300])
    else:
        status(job,"failed","Artwork service unavailable after bounded attempts. Retry this job explicitly.")


def resume_export(job,config):
    """Restart only uncommitted bytes once, after rechecking every pinned input."""
    require_writable(job)
    with lock(job/"state.lock"):
        state=read(job/"state.json")
        if state["stage"] not in {"rendering","failed"} or (job/"video.mp4").exists():
            return False
        if not (job/"stills-approval.json").is_file() or (job/"interruption").exists():
            return False
        check_render_approval(job,config)
        check_previews(job)
        history=job/"interruption"
        history.mkdir(mode=0o700)
        for item in ["progress.json","video.partial.mp4"]:
            path=job/item
            if path.exists():
                path.rename(history/item)
        status(job,"render_queued","Resuming export with verified previews")
        return True


def finish(job, config, selection, stage):
    require_writable(job)
    check_render_approval(job, config)
    check_previews(job)
    writing = read(job/"writing.json")
    written = directed_script(writing,read(job/"direction.json"))
    movie = compile_movie(read(job/"brief.json"), written, selection, config.wps, config.app["name"])
    if movie != read(job/"scenes.json"):
        raise ValueError("Timeline does not match the approved writing and direction")
    if not (job / "video.mp4").exists():
        if stage=="rendering" and resume_export(job,config):
            stage="render_queued"
        if stage != "render_queued" or (job / "video.partial.mp4").exists():
            raise RuntimeError("Render interrupted. Inspect the saved job before trying again.")
        if (job/"request.json").is_file():
            verdict=job/"visual-verdict.json"
            if not verdict.exists() or read(verdict)["digest"]!=render_fingerprint(job,config):
                review_before_encode(job,config,run_renderer,accept_preflight)
                if request_owner_review(job,config):
                    return
            check_render_approval(job,config)
        status(job, "rendering", "Rendering the approved draft")
        run_renderer(job, config, "video")
    status(job, "checking", "Checking the silent video and frame layout")
    verification = check_mp4(job)
    verification["decoded"] = audit_movie(job)
    verification["recording"] = recording_material(job,config)
    write(job / "verification.json",verification)
    from publication import audit
    gate=audit(job,config)
    status(job,"reviewing","Reviewing the frames decoded from this export")
    review = review_export(job,config)
    preview=read(job/"visual-verdict.json") if (job/"visual-verdict.json").is_file() else None
    unapproved=any(read(p).get("fallback") for p in (job/"assets").glob("*/asset.json"))
    app=job_app(job,config)
    if gate["issues"]:
        status(job,"draft","Publication blocked · "+gate["issues"][0])
    elif needs_attention(review) or (preview and not preview["passed"]):
        status(job,"draft","Draft · reviewer flagged issues. Check the findings before sharing.")
    elif unapproved:
        status(job,"draft","Draft · replacement artwork needs review.")
    elif not current_logo(job) or not app["name"] or not app["storeUrl"]:
        status(job,"draft","Draft · upload your app logo or complete the app details.")
    else:
        status(job,"draft","Download available · waiting for your publication review")
    if job.parent==config.data/"corrections"/"jobs" and not gate["ownerRequired"]:
        if read(job/"state.json")["stage"]=="draft":
            status(job,"complete","Final · correction finished. Review notes remain visible before publishing.")
        try:
            promote_ready(config,job)
        except (BlockingIOError,OSError,KeyError,ValueError) as error:
            write(job/"promotion-error.json",dict(message=str(error)[:300],updated=time.time()))
    try:
        prune_job(job,apply=True)
    except (ValueError,OSError) as error:
        print("Finished job storage cleanup skipped for",job.name,str(error)[:180],flush=True)


class PreviewLayoutError(ValueError):
    """A measured conflict needs a changed layout, never a blind retry."""
    def __init__(self,samples):
        self.problems=[s for s in samples if s["issues"] or not s.get("count")]
        first=self.problems[0]
        super().__init__(f"Preview frame {first['frame']} needs a layout change. {first['issues']}")


def presenter_retry(job, problems):
    require_writable(job)
    """Reserve one local reflow, independent of script and agent retries."""
    marker=job/"presenter-reflow.json"
    if marker.exists() or not (job/"approval.json").is_file() or read(job/"approval.json").get("previewFirst"):
        return False
    if any(not s.get("count") or s.get("repair")!="compact-presenter" for s in problems):
        return False
    scenes=read(job/"scenes.json")["scenes"]
    ids=set()
    for row in problems:
        scene=next((s for s in scenes if s["start"]<=row["frame"]<s["start"]+s["duration"]),None)
        if not scene or not scene["characters"]:
            return False
        ids.add(scene["id"])
    write(marker,dict(scenes=sorted(ids),frames=[s["frame"] for s in problems]))
    status(job,"previewing","Giving the presenter more room and rechecking the layout")
    return True


def initial_preflight(job,config):
    require_writable(job)
    marker=job/"presenter-reflow.json"
    if marker.is_file():
        path=job/"placements.json"
        placements=read(path) if path.exists() else {}
        write(path,dict(placements,compactPresenters=read(marker)["scenes"]))
    run_renderer(job,config,"preflight")
    return accept_preflight(job,config)


def accept_preflight(job, config):
    require_writable(job)
    folder=job/"preflight"
    samples=read(folder/"layout.json")
    previews=read(folder/"previews.json")
    covered={sample["frame"] for sample in samples}
    plan=read(job/"scenes.json")
    if (0 not in covered or len(previews)!=3 or any(p["frame"] not in covered for p in previews)
            or any(not any(abs(n-(s["start"]+min(s["duration"]-1,event["offset"]+14)))<=4 for n in covered)
                   for s in plan["scenes"] for event in s["events"])):
        raise ValueError("The preview does not cover the complete event plan")
    if any(s["issues"] or not s.get("count") for s in samples):
        raise PreviewLayoutError(samples)
    for role in ("hook","diagnosis","result"):
        shutil.copyfile(folder/(role+".png"),job/(role+".png"))
    write(job/"previews.json",previews)
    if (folder/"evidence.json").exists():
        from jobs import sample_manifest
        write(job/"evidence-index.json",sample_manifest(job))
    check_previews(job)
    if read(job/"approval.json").get("previewFirst"):
        gallery=read(folder/"scenes.json")
        if len(gallery)!=len(plan["scenes"]) or any(row["frame"] not in covered for row in gallery):
            raise ValueError("A scene preview is missing")
        if pending_owner_repair(job):
            # Only inspect the candidate. Both blind comparisons must finish first.
            return False
        write(job/"scene-check.json",dict(digest=render_fingerprint(job,config)))
        status(job,"scene_review","Check the scene stills. You can adjust individual shots before the one render.")
        return False
    status(job,"stills","Preview checks passed")
    approve_stills(job, config, render_fingerprint(job, config), reviewer="layout-check")
    return True


def recover(job,reason):
    """One bounded repair in place. Reuse the last good checkpoint, never re-encode a movie."""
    require_writable(job)
    if (job/"editorial-hold.json").exists():
        return False
    with lock(job/"state.lock"):
        if (not (job/"request.json").is_file() or not read(job/"request.json").get("automatic")
                or (job/"video.mp4").exists() or (job/"video.partial.mp4").exists()
                or (job/"stills-approval.json").exists()):
            return False
        stage=read(job/"state.json")["stage"]
        if stage not in {"failed","rewrite","writing","researching","research_queued","script_check",
                         "directing","queued","previewing","artwork"}:
            return False
        if isinstance(reason,PreviewLayoutError):
            return stage=="previewing" and presenter_retry(job,reason.problems)
        if (job/"editorial-original.json").exists() and not (job/"approval.json").exists():
            if (job/"editorial-before-polish.json").exists():
                if (job/"final-editor.json").exists() or (job/"resolution.json").exists():
                    return False
                write(job/"resolution.json",dict(reason=str(reason)[:500]))
                status(job,"script_check","Checking the final source-backed wording")
                return True
            if (job/"proofread-request.json").exists():
                if (job/"shorten-request.json").exists():
                    return False
                write(job/"shorten-request.json",dict(reason=str(reason)[:500]))
                status(job,"script_check","Shortening the lines that missed their reading windows")
                return True
            write(job/"proofread-request.json",dict(reason=str(reason)[:500]))
            status(job,"script_check","Correcting incomplete lines before direction")
            return True
        if (not (job/"approval.json").exists() and (job/"writing.json").is_file()
                and (job/"brief.json").is_file() and not (job/"editorial-original.json").exists()
                and rejected_by(reason,"writer")
                and not (job/"copy-repair.json").exists()):
            write(job/"copy-repair.json",dict(reason=str(reason)[:500]))
            status(job,"script_check","Keeping the checked opening and correcting the remaining lines")
            return True
        if (job/"recovery.json").exists():
            return False
        if (job/"approval.json").exists():
            resume="queued"
        elif (job/"writing.json").exists() and (job/"brief.json").exists():
            resume="script_check"
        else:
            resume="writing" if (job/"research.json").exists() else "researching"
        write(job/"recovery.json",dict(stage=stage,resume=resume,reason=str(reason)[:500]))
        status(job,resume,"Repairing the plan using saved work")
        return True


def retry_failed(job,config):
    """Explicit operator retry on a tested release, with the previous failure retained."""
    require_writable(job)
    from hashlib import sha256
    files=('worker.py','calculations.py','topic-scope.txt','lesson-direction.txt',
           'motion/Capacity.jsx','motion/StudioSurface.jsx','motion/label.mjs',
           'storyboard.py','quality.py','display.py','asset_requests.py',
           'writer.py','agent.py','citations.py','production.py','source_retry.py',
           'topic_retry.py','corrections.py','script_check.py','final-editor.txt')
    release=sha256(b''.join((ROOT/p).read_bytes() for p in files)).hexdigest()
    with lock(job/'execution.lock',wait=False),lock(job/'state.lock'):
        state=read(job/'state.json')
        if (state['stage'] not in {'failed','rewrite'} or
                not read(job/'request.json').get('automatic') or
                any((job/p).exists() for p in ('video.mp4','video.partial.mp4'))):
            raise ValueError('Only failed, unexported automatic jobs can retry')
        invalid=[]
        if (job/'scenes.json').is_file():
            from quality import inspect_plan
            invalid=inspect_plan(read(job/'scenes.json'),read(job/'placements.json') if (job/'placements.json').is_file() else {})
        if (job/'stills-approval.json').exists() and not invalid:
            raise ValueError('Verified render previews must use the export recovery path')
        history=job/'release-retries'
        history.mkdir(exist_ok=True,mode=0o700)
        record=history/(release+'.json')
        if record.exists():
            raise ValueError('This job already retried on this release')
        if (job/'approval.json').exists():
            check_approval(job,config)
            target='queued'
        elif (job/'writing.json').exists() and (job/'brief.json').exists():
            target='script_check'
        elif (job/'research.json').exists():
            target='writing'
        else:
            raise ValueError('No validated script checkpoint to resume')
        write(record,dict(previous=state,resume=target,release=release,planErrors=invalid))
        if invalid:
            # Keep the rejected plan as evidence. Regenerate through the director,
            # preserving the approved speech and reusable artwork.
            from repair_history import FILES
            archive=history/release
            archive.mkdir(mode=0o700)
            for name in (*FILES,'preflight','visual-review','visual-verdict.json'):
                path=job/name
                if path.exists():
                    path.rename(archive/name)
        hold=job/'editorial-hold.json'
        if hold.exists():
            archive=history/release
            archive.mkdir(exist_ok=True,mode=0o700)
            hold.rename(archive/hold.name)
        status(job,target,'Retrying saved work after a tested release fix')


def resume_layout(job,config,*,recall=False):
    """Recheck interrupted automatic work. Preserve the script, pinned assets and old measurements."""
    require_writable(job)
    with lock(job/"execution.lock",wait=False),lock(job/"state.lock"):
        state=read(job/"state.json")
        history=job/("recalled-assets" if recall else "layout-correction")
        if (state["stage"] not in {"rendering","failed","previewing"} or (job/"video.mp4").exists()
                or not read(job/"request.json").get("automatic") or history.exists()):
            raise ValueError("Only unfinished automatic layouts can resume")
        check_approval(job,config)
        if not (job/"scenes.json").is_file():
            raise ValueError("No saved layout")
        recalled=[]
        if recall:
            for path in (job/"assets").glob("*/asset.json"):
                info=read(path)
                if not info.get("id") or info.get("fallback"):
                    continue
                entry=config.data/"library"/info["id"]/"asset.json"
                if entry.is_file() and not read(entry)["enabled"]:
                    recalled.append(path.parent)
            if not recalled:
                raise ValueError("No disabled artwork to replace")
        history.mkdir(mode=0o700)
        for folder in recalled:
            folder.rename(history/folder.name)
        for item in ["preflight","stills-approval.json","previews.json","progress.json","video.partial.mp4"]:
            p=job/item
            if p.exists():
                p.rename(history/item)
        status(job,"queued","Replacing withdrawn artwork" if recalled else "Rechecking the camera before the final export")


def process(job, config):
    # Outside the error handler, which can itself recover or change a job's state.
    require_writable(job)
    source_retry=job/"source-retry.json"
    if source_retry.exists() and not read(source_retry).get("completed"):
        if recover_unreadable_source(job,"Interrupted source refresh"):
            return
    topic_retry=job/"topic-retry.json"
    if topic_retry.exists() and not read(topic_retry).get("completed"):
        if recover_topic_mismatch(job,"Interrupted topic refresh"):
            return
    try:
        if job.parent!=config.data/"jobs":
            verify_source(config,job)
        config=replace(config,app=job_app(job,config))
        stage = read(job/"state.json")["stage"]
        if stage in {"visual_review","previewing"} and recover_interrupted_repair(job,config):
            if read(job/"state.json")["stage"] not in {"visual_review","previewing"}:
                return
            status(job,"visual_review","Resuming the last verified visual preview")
            stage="visual_review"
        if stage in {"research_queued","researching","writing"}:
            prepare_script(job,config)
            stage=read(job/"state.json")["stage"]
            if stage=="script":
                return
        if stage=="script_check":
            review_script(job,config)
            stage=read(job/"state.json")["stage"]
        selection = check_approval(job, config)
        check_resume(job,config,selection)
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
        if stage=="visual_review":
            stage="render_queued"
        if stage in {"render_queued", "rendering", "checking", "reviewing"}:
            finish(job, config, selection, stage)
            return
        if stage not in {"queued","directing","artwork","previewing"}:
            return
        ensure_palette(job,config)
        if not (job / "scenes.json").exists():
            status(job, "directing", "Planning the visual story")
            direction, movie = direct(job, read(job / "brief.json"), read(job / "writing.json"),
                                      selection, config)
            write(job / "direction.json", direction)
            write(job / "scenes.json", movie)
        status(job, "artwork", "Checking reusable artwork and reviewing new illustrations")
        direction=read(job / "direction.json")
        if "resources" in direction:
            reconcile_assets(job,direction['resources'])
            for spec in direction["resources"]:
                acquire(config, job, {k:v for k,v in spec.items() if k!="kind"},kind=spec["kind"])
            write(job/"placements.json",direction["placements"])
        elif any(s["layout"] in ("hero", "split") for s in read(job / "scenes.json")["scenes"]):
            if not (job/"assets").is_dir():
                raise ValueError("The approved composition is missing its gallery. Request direction again.")
        status(job, "previewing", "Checking the layout at each visual change")
        if initial_preflight(job,config):
            finish(job,config,selection,"render_queued")
    except EditorialHold as error:
        if not (recover_unreadable_source(job,error) or recover_topic_mismatch(job,error)):
            status(job,"rewrite",str(error)[:400])
    except RepairDeferred as error:
        write(job/"state.json",dict(id=job.name,stage="visual_review",message=str(error),
                                    retryAfter=error.until,updated=time.time()))
    except TimeoutError as error:
        state=read(job/"state.json")
        if state["stage"] in {"artwork","visual_review"}:
            service_timeout(job,config,error)
        elif not recover(job,error):
            status(job,"review" if (job/"video.mp4").is_file() else "failed",str(error)[:400])
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError, KeyError) as error:
        if not recover(job,error):
            failed="rewrite" if isinstance(error,NeedsRewrite) else "failed"
            status(job, "review" if (job/"video.mp4").is_file() else failed, str(error)[:400])


def work(config, once=False):
    if config.preview:
        raise ValueError("No worker is allowed in a read-only preview")
    config.prepare()
    with lock(config.data / "worker.lock", wait=False):
        last_reconcile=0
        if not once:
            Thread(target=refresh,args=(config,),daemon=True).start()
        while True:
            if time.time()-last_reconcile>=60:
                reconcile(config)
                last_reconcile=time.time()
            pending = []
            waiting_for_service = False
            tests=test_ids(config)
            inherited=inherited_ids(config.data)
            for path in (config.data / "jobs").iterdir():
                if not writable_job(path,inherited):
                    continue
                try:
                    job = lookup(config, path.name)
                except KeyError:
                    continue
                state = read(job / "state.json")
                if state["stage"] in ACTIVE:
                    if state.get("retryAfter",0)>time.time():
                        waiting_for_service = True
                        continue
                    pending.append((order(state,tests),job))
            if not pending and not waiting_for_service:
                queue_reviewed_drafts(config,tests)
                pending=[((waiting,stamp),folder) for waiting,stamp,folder in pending_editions(config)]
            if pending:
                selected=min(pending)[1]
                with lock(selected/"execution.lock"):
                    process(selected, config)
            if once:
                return
            if pending and os.getenv("STUDIO_V3_RELOAD")=="1":
                os.execv(sys.executable,[sys.executable,"-B","-u",str(ROOT/"worker.py")])
            if not pending:
                time.sleep(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    actions=parser.add_mutually_exclusive_group()
    actions.add_argument("--once", action="store_true")
    actions.add_argument("--queue-correction",metavar="JOB_ID",help="Prepare one visually corrected edition of a verified draft")
    actions.add_argument("--queue-all-drafts",action="store_true",help="Queue one corrected edition of each verified draft")
    parser.add_argument("--corrected",action="store_true",help="Target the existing corrected edition for recovery")
    actions.add_argument("--recover", metavar="JOB_ID", help="Resume an interrupted automatic job in place")
    actions.add_argument("--resume-layout",metavar="JOB_ID",help="Check a stopped layout again before export")
    actions.add_argument("--retry-failed",metavar="JOB_ID",help="Resume a failed automatic job once on the current release")
    actions.add_argument("--repair-assets",metavar="JOB_ID",help="Replace disabled assets in one stopped, uncommitted automatic job")
    actions.add_argument("--approve-stills", metavar="JOB_ID", help="Queue the reviewed pilot once and exit")
    actions.add_argument("--verify", metavar="JOB_ID", help="Recheck an existing export without rendering")
    options = parser.parse_args()
    os.nice(max(0, 15 - os.nice(0)))
    settings=Settings.load()
    if settings.preview:
        raise SystemExit("Preview mode cannot run jobs")
    def locate(config,ident):
        folder=(edition if options.corrected else lookup)(config,ident)
        require_writable(folder)
        return folder
    if options.corrected and not (options.recover or options.resume_layout or options.repair_assets or options.verify or options.retry_failed):
        raise SystemExit("Select a correction recovery action")
    if options.queue_all_drafts:
        count=queue_reviewed_drafts(settings,test_ids(settings))
        print(f"Queued {count} corrected editions after the original queue.")
    elif options.retry_failed:
        retry_failed(locate(settings,options.retry_failed),settings)
    elif options.queue_correction:
        queue_correction(settings,options.queue_correction)
    elif options.repair_assets:
        resume_layout(locate(settings,options.repair_assets),settings,recall=True)
    elif options.resume_layout:
        resume_layout(locate(settings,options.resume_layout),settings)
    elif options.recover:
        folder=locate(settings,options.recover)
        state=read(folder/"state.json")
        with lock(folder/"execution.lock",wait=False):
            if state["stage"] not in {"failed","rewrite"} or not (
                    resume_export(folder,settings) or recover(folder,state["message"])):
                raise SystemExit("No safe automatic checkpoint")
    elif options.verify:
        with lock(settings.data/"worker.lock",wait=False):
            folder=locate(settings,options.verify)
            if not (folder/"video.mp4").is_file() or read(folder/"state.json")["stage"] not in {"draft","review","checking"}:
                raise ValueError("Expected an existing draft")
            status(folder,"checking","Checking the existing export")
            process(folder,settings)
            if read(folder/"state.json")["stage"]!="draft":
                raise SystemExit("Review the checks in the job before using the draft.")
    elif options.approve_stills:
        folder=locate(settings,options.approve_stills)
        check_previews(folder)
        approve_stills(folder,settings,render_fingerprint(folder,settings))
    else:
        work(settings, options.once)
