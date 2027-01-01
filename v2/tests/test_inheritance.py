"""The one-time V2 import is historical, even if its last state looked runnable."""
from hashlib import sha256
from io import BytesIO
import runpy
import shutil
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

from app import MATERIAL
from config import ROOT, Settings
from corrections import pending_editions, queue_correction, queue_reviewed_drafts, withdraw_unstarted
from deploy.pin_default_logo import pin
from deploy.prune_finished import prune_job, run as prune
from editor import jobs_for_owner, submit, version
from fixtures import create
from jobs import approve, approve_stills, inherited_ids, read, status, writable_job, write
from promotion import promote_ready, reconcile, retire_old_media
from queue_view import ACTIVE, activity, collections
from repair_history import recover as recover_repair
from test_phase1 import Workspace
from worker import process, recover, resume_export, resume_layout, retry_failed, work


def snapshot(*jobs):
    """Include directory entries, new lock files, timestamps and content changes."""
    return {path:(path.stat().st_mtime_ns, sha256(path.read_bytes()).digest() if path.is_file() else None)
            for job in jobs for path in (job, *job.rglob("*"))}


class Inheritance(Workspace, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.root = self.settings.data
        self.index = self.root / "inherited.json"

    def historical(self, *jobs):
        write(self.index, {"version":1, "jobs":sorted({job.name for job in jobs})})

    def job(self, stage):
        job = create(self.settings)
        write(job/"request.json", dict(title="Past episode", automatic=True))
        status(job, stage, "Last recorded state")
        return job

    def correction(self, job, stage):
        folder = self.root/"corrections"/"jobs"/job.name
        folder.mkdir(parents=True)
        status(folder, stage, "Earlier correction")
        return folder

    def test_missing_invalid_or_partial_index_never_admits_imported_jobs(self):
        self.assertFalse(inherited_ids(self.root))
        old = self.job("queued")
        (old/"v3-created.json").unlink()  # Actual V2 jobs have no V3 creation marker.
        with patch("worker.process") as execute:
            work(self.settings, once=True)
            execute.assert_not_called()
        self.index.unlink()
        with self.assertRaisesRegex(ValueError,"Missing inherited"):
            work(self.settings, once=True)
        self.assertFalse(self.index.exists())
        for bad in (None, {}, {"version":True,"jobs":[]}, {"version":1,"jobs":["bad"]},
                    {"version":1,"jobs":[old.name,old.name]}):
            write(self.index, bad)
            with self.assertRaisesRegex(ValueError,"Invalid inherited"):
                self.settings.prepare()
        target = self.tmp/"outside"
        write(target, {"version":1,"jobs":[]})
        self.index.unlink()
        self.index.symlink_to(target)
        with self.assertRaisesRegex(ValueError,"unsafe inherited"):
            self.settings.prepare()

    def test_idle_restart_and_dispatch_exclude_both_editions_from_every_stage(self):
        originals = [self.job(stage) for stage in (*ACTIVE, "draft", "failed", "ready")]
        corrected = [self.correction(j,read(j/"state.json")["stage"]) for j in originals]
        draft = self.job("draft")
        write(draft/"verification.json", {})
        write(draft/"review.json", {})
        (draft/"video.mp4").write_bytes(b"unmodified")
        history = [*originals, *corrected, draft]
        self.historical(*history)
        before = snapshot(*history)
        with patch("worker.process") as execute:
            work(self.settings, once=True)
            work(Settings.load(self.env), once=True)
            execute.assert_not_called()
            self.assertEqual(list(pending_editions(self.settings)), [])
            self.assertEqual(queue_reviewed_drafts(self.settings, {draft.name}), 0)
            self.assertEqual(collections(self.settings, jobs_for_owner(self.settings))["working"], 0)
            for job in history:
                self.assertIsNone(activity(self.settings, job, read(job/"state.json")))
            fresh = submit(self.settings, dict(title="New job", nonce="3"*32, intent="create"))
            self.assertEqual(activity(self.settings, fresh, read(fresh/"state.json"))["detail"], "Next in the queue")
            self.assertEqual(collections(self.settings, jobs_for_owner(self.settings))["working"], 1)
            work(self.settings, once=True)
            execute.assert_called_once_with(fresh, self.settings)
        self.assertEqual(before, snapshot(*history))

    def test_operator_commands_never_mutate_either_edition_or_its_locks(self):
        job = self.job("failed")
        corrected = self.correction(job, "queued")
        self.historical(job)
        before = snapshot(job, corrected)
        for option in ("--retry-failed","--queue-correction","--repair-assets","--resume-layout",
                       "--recover","--verify","--approve-stills"):
            variants = ([],["--corrected"]) if option in ("--repair-assets","--resume-layout","--recover","--verify") else ([],)
            for flags in variants:
                with self.subTest(option=option, flags=flags), patch.object(Settings, "load", return_value=self.settings), \
                     patch("sys.argv", ["worker.py", *flags, option, job.name]), patch("os.nice",return_value=0), \
                     self.assertRaisesRegex(ValueError,"read-only"):
                    runpy.run_path(str(ROOT/"worker.py"), run_name="__main__")
        for method, args in (
                (process,(corrected,self.settings)), (retry_failed,(job,self.settings)),
                (recover,(job,"repair")), (resume_layout,(job,self.settings)),
                (recover_repair,(corrected,)),
                (resume_export,(corrected,self.settings)), (approve,(job,0,self.settings)),
                (approve_stills,(job,self.settings,"")), (queue_correction,(self.settings,job.name)),
                (withdraw_unstarted,(self.settings,job.name)), (promote_ready,(self.settings,corrected)),
                (retire_old_media,(job,))):
            with self.subTest(method=method.__name__), self.assertRaisesRegex(ValueError,"read-only"):
                method(*args)
        self.assertEqual(prune(self.settings,apply=True), [])
        self.assertEqual(prune_job(job,apply=True), 0)
        self.assertEqual(pin(self.settings,b"logo")["pinned"], 0)
        self.assertEqual(before, snapshot(job, corrected))

    def test_inherited_edits_blocked_and_revision_is_an_independent_new_job(self):
        job = self.job("script")
        self.historical(job)
        before = snapshot(job)
        self.login()
        url = "/v3/jobs/"+job.name
        page = self.client.get(url,base_url=self.base).text
        self.assertIn("Read-only",page)
        self.assertNotIn(url+"/approve",page)
        self.assertEqual(self.client.get(url+"/brand",base_url=self.base).status_code,409)
        for action in ("brief","approve","rating","scenes","brand","approve-stills"):
            response = self.client.post(url+"/"+action,base_url=self.base,
                                        data=dict(csrf=self.csrf,version=version(job)))
            self.assertEqual(response.status_code,409)
        copy = self.client.post(url+"/revise",base_url=self.base,data=dict(csrf=self.csrf))
        self.assertEqual(copy.status_code,303)
        new = job.parent/copy.location.split("/")[-1]
        self.assertTrue(writable_job(new))
        self.assertNotEqual(new.name,job.name)
        self.assertFalse((job/"writing.json").samefile(new/"writing.json"))
        approve(new,0,self.settings)
        self.assertEqual(before,snapshot(job))

    def test_inherited_playback_and_downloads_do_not_write_poster_cache_or_promote(self):
        jobs = [self.job("draft") for _ in range(2)]
        original, retired = jobs
        corrected = self.correction(retired, "ready")
        film = b"existing correction"
        digest = sha256(film).hexdigest()
        for name in ("brief.json","writing.json","request.json"):
            shutil.copyfile(retired/name,corrected/name)
        write(retired/"promotion.json", dict(original=retired.name,correctedHash=digest,originalHash="old"))
        write(corrected/"correction.json", dict(hash="old"))
        write(corrected/"review.json", dict(videoHash=digest,assessment=dict(findings=[],verdict="OK")))
        for job, data in ((original,b"original movie"), (corrected,film)):
            write(job/"verification.json", {})
            (job/"video.mp4").write_bytes(data)
            for name in MATERIAL:
                (job/name).write_text(name)
            Image.new("RGB",(18,32),"gold").save(job/"hook.png")
        self.historical(*jobs)
        before = snapshot(*jobs,corrected)
        reconcile(self.settings)
        self.login()
        for job in (original,corrected):
            url = "/v3/jobs/"+job.name
            self.assertIn("Download all five files", self.client.get(url,base_url=self.base).text)
            with self.client.get(url+"/previews/hook.webp",base_url=self.base) as poster:
                self.assertEqual(poster.status_code,200)
            movie = (job/"video.mp4").read_bytes()
            with self.client.get(url+"/video.mp4",base_url=self.base,headers={"Range":"bytes=0-4"}) as part:
                self.assertEqual(part.status_code,206)
                self.assertEqual(part.data,movie[:5])
            with self.client.get(url+"/all.zip",base_url=self.base) as files, ZipFile(BytesIO(files.data)) as bundle:
                self.assertEqual(bundle.read("video.mp4"),movie)
                for name in MATERIAL:
                    self.assertEqual(bundle.read(name),name.encode())
        self.assertEqual(before, snapshot(*jobs,corrected))
