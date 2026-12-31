"""Regression tests at the deploy, director and owner boundaries."""
from dataclasses import replace
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

from brand_kit import preset_logo
from branding import current_logo, save_logo
from code_panel import prepare_code
from config import ROOT
from critic import DIMENSIONS, review_export
from deploy.preview import WEB_CODE
from editor import rating, submit, version
from evidence import index_for
from jobs import read, write, status
from production import prepare_script
from publication import file_hash
from storyboard import direct_lesson
from test_owner import mocked_chain
from test_phase1 import Workspace


class Release(Workspace, unittest.TestCase):
    def test_web_snapshot_can_run_without_source_checkout(self):
        folder=self.tmp/"web"
        for name in WEB_CODE:
            target=folder/name
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(ROOT/name,target)
        for name in ("templates","static"):
            shutil.copytree(ROOT/name,folder/name)
        # A missing lazy import can leave login working and break rating only.
        subprocess.run([sys.executable,"-I","-B","-c", """
import sys
sys.path.insert(0,sys.argv[1])
from config import Settings
from app import create_app
from publication import blockers
cfg=Settings.load(dict(STUDIO_V2_DATA=sys.argv[2],STUDIO_V2_PREFIX='/v2/owner',
    STUDIO_V2_SECRET='a'*48,STUDIO_V2_ACCESS='b'*48))
client=create_app(cfg).test_client()
assert client.get('/v2/owner/').status_code==200
assert client.get('/v2/owner/videos').status_code==401
""",str(folder),str(self.tmp/'owner')],cwd=folder,check=True)

    def test_fresh_brand_snapshot_on_resubmission(self):
        form=dict(title="A new question",intent="create",nonce="a"*32)
        old=submit(self.settings,form)
        cfg=replace(self.settings,app=dict(self.settings.app,name="New name"))
        save_logo(cfg.data,preset_logo())
        fresh=submit(cfg,dict(form,nonce="b"*32))
        self.assertIsNone(current_logo(old))
        self.assertEqual(current_logo(fresh),current_logo(cfg.data))
        self.assertEqual(read(fresh/"request.json")["app"]["name"],"New name")
        self.assertEqual(old,submit(cfg,form))

    def test_restarted_exports_are_still_playable_without_new_corrections(self):
        from corrections import queue_reviewed_drafts
        from queue_view import collections
        from editor import jobs_for_owner
        job=submit(self.settings,dict(title="Retained export",intent="create",nonce="9"*32))
        for name in ("superseded","verification","review"):
            write(job/(name+".json"),{})
        (job/"video.mp4").write_bytes(b"tested")
        status(job,"draft","Earlier version")
        shelf=collections(self.settings,jobs_for_owner(self.settings))
        self.assertFalse(shelf["videos"])
        self.assertFalse(any(row["id"]==job.name for row in shelf["videos"]))
        self.assertEqual(queue_reviewed_drafts(self.settings,set()),0)
        self.assertEqual((job/"video.mp4").read_bytes(),b"tested")

    def test_arbitrary_topic_routes_by_intent_and_compiles_quantity(self):
        topic=dict(id=31,title="Can a sensor log fill a device?",required=["Samples","Payload"],
                   reject="No measurements implied",format="B",hook="Will all these samples fit?")
        job=submit(self.settings,dict(title=topic["title"],intent="create",nonce="e"*32))
        answers,invoke=mocked_chain(topic)
        prepare_script(job,self.settings,invoke)
        script=read(job/"writing.json")
        visual=answers["director"]
        visual["intent"]={b["id"]:dict(subject="Recorder",concept=b["id"],initial="Empty",
          action="Read",result="Stored",evidence="Extra display",holdFrames=17,view="native",
          direction="none",tags=[]) for b in script["beats"]}
        for beat,note in zip(script["beats"],visual["instructions"]):
            note["move"]["cue"]=beat["groups"][0]
        visual["intent"]["step-0"]["view"]="breach"
        visual["performance"]=dict(scene="step-2",art=dict(subject="Point",style="Hold",tags=["lift","hand"]))
        visual["diagram"]=dict(scene="step-3",art=dict(subject="Readings",style="Ink",tags=["draw","pairs"]))
        visual["demonstrations"]=[dict(step,view="auto") for step in script["diagram"]["steps"]]
        value=dict(kind="packed_size",symbol="samples",bits=12,count=2048,unit="KIB",
             claimIds=["example"],label="Payload",cue=script["beats"][2]["groups"][0])
        visual["instructions"][2]["code"]=value
        direction,movie=direct_lesson(read(job/"brief.json"),script,0,self.settings,invoke,
                                      notes="[code-result-required]",commissions=True)
        places=direction["placements"]
        self.assertEqual(places["instruments"]["step-0"]["view"],"breach")
        self.assertEqual(movie["scenes"][2]["code"]["result"],["3.0 KIB"])
        self.assertEqual(places["requirements"]["step-5"]["evidence"],movie["scenes"][-1]["title"])
        with self.assertRaises(ValueError):
            prepare_code(dict(value,claimIds=["unknown"]),script["beats"][2],script["claims"])

    def test_encoded_review_uses_event_frames_and_owner_gate(self):
        from fixtures import create
        from timeline import compile_movie
        job=create(self.settings)
        movie=compile_movie(read(job/"brief.json"),
            {**read(job/"writing.json"),**read(ROOT/"fixtures/sample-direction.json")},0,2.3,"Example")
        write(job/"scenes.json",movie)
        status(job,"draft","Review")
        (job/"video.mp4").write_bytes(b"saved")
        (job/"post.txt").write_text("https://play.google.com/store/apps/details?id=org.example.app\n")
        write(job/"verification.json",dict(frames=movie["frames"]))
        index=index_for(movie,{})
        write(job/"release-gate.json",dict(ownerRequired=True,videoHash=file_hash(job/"video.mp4"),
                planHash=file_hash(job/"scenes.json"),issues=[],measurements=dict(findings=[])))
        finding=dict(severity="major",category="other",observation="Needs attention",
            suggestion="Check related result",patch=None,sceneId=index[1]["sceneId"],frame=index[1]["frames"][0])
        result=dict(digest="recorded",assessment=dict(scores=dict.fromkeys(DIMENSIONS,3),
              verdict="Review",findings=[finding],limits="Only sampled frames"))
        with patch("screening.review_bytes",return_value=result) as review:
            self.assertEqual(review_export(job,self.settings),review_export(job,self.settings))
            self.assertEqual(review.call_count,1)
        self.assertEqual(read(job/"review.json")["pixels"],"recorded")
        self.assertEqual(read(job/"state.json")["stage"],"draft")
        gate=read(job/"release-gate.json")
        write(job/"release-gate.json",dict(gate,issues=["Unverified local movement"]))
        rating(job,dict.fromkeys(DIMENSIONS,5)|dict(version=version(job)),self.settings)
        self.assertIn("Unverified local movement",read(job/"rating.json")["issues"])
        self.assertEqual(read(job/"state.json")["stage"],"draft")
