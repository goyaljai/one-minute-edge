from fixtures import create, pilot
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import create_app, preview_signer
from config import Settings, ROOT
from critic import assess, samples, review_export, needs_attention, DIMENSIONS
from deploy.route import build,owner_routes
from jobs import read, write, status
from timeline import compile_movie
from worker import work


class Review(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.settings=Settings.load(dict(STUDIO_V3_DATA=str(Path(temp.name)/"new"),
            STUDIO_V3_SECRET="s"*35,STUDIO_V3_ACCESS="p"*35))
        self.settings.prepare()
        self.job=create(self.settings)
        brief,writing=pilot()
        self.movie=compile_movie(brief,dict(writing,**read(ROOT/"fixtures/sample-direction.json")),0,2.3,"")
        write(self.job/"scenes.json",self.movie)
        write(self.job/"frames.json",{"frames":self.movie["frames"]})
        write(self.job/"sources.json",{"claims":writing["claims"]})
        self.index=samples(self.movie)
        self.good=dict(scores=dict.fromkeys(DIMENSIONS,4),verdict="Clear explanation.",
                       limits="These are stills.",findings=[])

    def test_critic_sees_only_the_requested_frames_and_cannot_recut(self):
        path=self.job/"video.mp4"
        path.write_bytes(b"cached-review-test")
        pages=[self.job/"one.png"]
        calls=[]
        def judge(config,role,prompt,schema,images,check):
            calls.append(role)
            self.assertEqual(images,pages)
            self.assertNotIn(self.settings.secret,prompt)
            self.assertNotIn(str(self.settings.data),prompt)
            self.assertNotIn("art.svg",prompt)
            return check(self.good)
        with patch("critic.contact_sheets",return_value=pages):
            review_export(self.job,self.settings,judge)
            review_export(self.job,self.settings,judge)
            self.assertEqual(calls,["film critic"])
            self.assertEqual(path.read_bytes(),b"cached-review-test")
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"different export"):
                review_export(self.job,self.settings,judge)

    def test_review_must_cite_sample_and_cannot_change_opening(self):
        self.assertEqual(len(self.index),len(self.movie["scenes"]))
        for row,scene in zip(self.index,self.movie["scenes"]):
            self.assertTrue(all(scene["start"]<=i<scene["start"]+scene["duration"] for i in row["frames"]))
        self.assertFalse(needs_attention(self.good))
        self.good["scores"]["accuracy"]=2
        self.assertTrue(needs_attention(self.good))
        with self.assertRaisesRegex(ValueError,"specific finding"):
            assess(self.good,self.index)
        issue=dict(sceneId=self.index[0]["sceneId"],frame=0,severity="major",
                   observation="Label clipped",suggestion="Shorten the label",patch=None)
        self.good["findings"]=[issue]
        with self.assertRaisesRegex(ValueError,"supplied frame"):
            assess(self.good,self.index)
        issue["frame"]=self.index[0]["frames"][0]
        issue["patch"]=dict(field="title",value="changed")
        with self.assertRaisesRegex(ValueError,"approved opening"):
            assess(self.good,self.index)

    def test_shared_route_is_local_and_reversible(self):
        site="preview.test"
        old={"group":"g","handle":[]}
        original={"apps":{"http":{"servers":{"s":{"routes":[{"match":[{"host":[site]}],
                  "handle":[{"routes":[{"group":"g","match":[{"path":["/existing/*"]}]},old]}]}]}}}}}
        updated=build(original,site,"127.0.0.1")
        self.assertNotEqual(updated,original)
        self.assertEqual(build(updated,site,"127.0.0.1"),updated)
        self.assertEqual(build(updated,site,"127.0.0.1",True),original)
        owner=owner_routes(updated,site,"127.0.0.1")
        self.assertEqual(owner_routes(owner,site,"127.0.0.1"),owner)
        self.assertEqual(owner_routes(owner,site,"127.0.0.1",True),updated)
        with self.assertRaises(ValueError):
            owner_routes(original,site,"127.0.0.1")
        with self.assertRaises(ValueError):
            build(original,"other.test","127.0.0.1")

    def test_preview_restricts_job_and_forbids_changes(self):
        alt=create(self.settings)
        cfg=replace(self.settings,preview=self.job.name)
        client=create_app(cfg).test_client()
        base="https://preview.test"
        with self.assertRaisesRegex(ValueError,"No worker"):
            work(cfg,True)
        def login(ticket):
            client.get("/v3/",base_url=base)
            with client.session_transaction("/v3/",base_url=base) as s:
                csrf=s["csrf"]
            return client.post("/v3/session",base_url=base,data={"csrf":csrf,"preview":ticket})
        signer=preview_signer(cfg.secret)
        self.assertEqual(login("invalid").status_code,401)
        self.assertEqual(login(signer.dumps(alt.name)).status_code,401)
        with patch("itsdangerous.timed.time.time",return_value=100000):
            expired=signer.dumps(cfg.preview)
        self.assertEqual(login(expired).status_code,401)
        self.assertEqual(login(signer.dumps(cfg.preview)).status_code,303)
        status(self.job,"stills","approval locked")
        self.assertNotIn("Approve stills",client.get("/v3/",base_url=base,follow_redirects=True).text)
        with client.session_transaction("/v3/",base_url=base) as session:
            for path in ["jobs","jobs/"+cfg.preview+"/approve","jobs/"+cfg.preview+"/approve-stills","library/x/delete"]:
                result=client.post("/v3/"+path,base_url=base,data={"csrf":session["csrf"]})
                self.assertEqual(result.status_code,403)
        self.assertEqual(client.get("/v3/jobs/"+alt.name,base_url=base).status_code,404)
        self.assertEqual(client.get("/v3/api/jobs/"+alt.name,base_url=base).status_code,404)

    def test_phone_motion_handoff_denies_public_access(self):
        cfg=replace(self.settings,preview=self.job.name)
        client=create_app(cfg).test_client()
        base="https://preview.test"
        p=self.job/"motion"
        p.mkdir()
        write(p/"proof.json",dict(title="Review",groups=[]))
        (p/"motion.mp4").write_bytes(b"sample")
        self.assertEqual(client.get("/v3/motion/motion.mp4",base_url=base).status_code,401)
        client.get("/v3/motion/",base_url=base)
        with client.session_transaction("/v3/",base_url=base) as s:
            csrf=s["csrf"]
        login=client.post("/v3/session",base_url=base,data={"csrf":csrf,
            "preview":preview_signer(cfg.secret).dumps(cfg.preview)})
        self.assertEqual(login.location,"/v3/motion/")
        self.assertIn("nine frames",client.get(login.location,base_url=base).text)
        with client.get("/v3/motion/motion.mp4",base_url=base) as response:
            self.assertEqual(response.data,b"sample")
        self.assertEqual(client.get("/v3/motion/proof.json",base_url=base).status_code,404)
        self.assertEqual(client.get("/v3/motion/still-10.png",base_url=base).status_code,404)
