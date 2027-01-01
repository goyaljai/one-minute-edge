from fixtures import create, pilot
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from app import create_app, MATERIAL
from companions import recording_material, timestamp
from config import Settings, ROOT
from frame_audit import inspect_frames, check_clock
from jobs import write, read, status
from timeline import compile_movie
from verify import check_mp4


class Delivery(unittest.TestCase):
    def setUp(self):
        workspace=tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.config=Settings.load(dict(STUDIO_V3_DATA=str(Path(workspace.name)/"jobs-root"),
                                       STUDIO_V3_SECRET="Z"*40, STUDIO_V3_ACCESS="Y"*40,
                                       STUDIO_V3_APP_NAME="Example"))
        self.config.prepare()
        self.job=create(self.config)
        brief,self.writing=pilot()
        shots=read(ROOT/"fixtures/sample-direction.json")
        self.movie=compile_movie(brief,{**self.writing,**shots},1,2.3,self.config.app["name"])
        write(self.job/"scenes.json",self.movie)

    def test_recheck_uses_exact_frame_clock(self):
        metadata={"streams":[{"time_base":"1/90000"}],
                  "frames":[{"best_effort_timestamp":3000*i} for i in range(20)]}
        with patch("frame_audit.subprocess.run") as ffprobe:
            ffprobe.return_value.stderr=b""
            ffprobe.return_value.stdout=json.dumps(metadata)
            check_clock(self.job/"video.mp4",20)
            metadata["frames"][9]["best_effort_timestamp"]=27030
            ffprobe.return_value.stdout=json.dumps(metadata)
            with self.assertRaisesRegex(ValueError,"frame 9"):
                check_clock(self.job/"video.mp4",20)

    def test_image_audit_finds_blank_and_held_frames(self):
        image=Image.new("RGB",(270,480),"white")
        image.paste("black",(0,0,135,480))
        blank=Image.new("RGB",(270,480),"black")
        report=inspect_frames([image]*91+[blank],{15:image})
        self.assertEqual(report["blankFrames"],[91])
        self.assertEqual(report["longestLowChangeFrames"],91)
        self.assertEqual(report["referenceMeanAbsoluteError"],{"15":0})

    def test_output_windows_identity_and_sources(self):
        receipt=recording_material(self.job,self.config)
        guide=(self.job/"recording_script.md").read_text()
        srt=(self.job/"captions.srt").read_text().strip().split("\n\n")
        ledger=read(self.job/"sources.json")
        self.assertEqual(ledger["claims"],self.writing["claims"])
        self.assertEqual(ledger["lines"][0]["line"],self.writing["hooks"][1])
        self.assertIn(self.writing["hooks"][1],guide)
        self.assertEqual(receipt["captionGroups"],len(srt))
        self.assertEqual(receipt["lines"],len(self.movie["scenes"]))
        self.assertTrue(all(len(c.splitlines()[-1].split())<=4 for c in srt))
        self.assertIn(timestamp(self.movie["frames"],True),srt[-1])
        self.assertIn("[Draft",(self.job/"post.txt").read_text())
        for scene in self.movie["scenes"]:
            self.assertIn(timestamp(scene["start"]),guide)
            self.assertIn(scene["stress"],guide)
            self.assertIn(scene["delivery"],guide)

    def test_export_must_reject_drift_and_unsourced_lines(self):
        scene=self.movie["scenes"][2]
        scene["claimIds"]=[]
        write(self.job/"scenes.json",self.movie)
        with self.assertRaisesRegex(ValueError,"claim"):
            recording_material(self.job,self.config)
        scene["claimIds"]=[self.writing["claims"][0]["id"]]
        scene["captions"][0]["start"]=1
        write(self.job/"scenes.json",self.movie)
        with self.assertRaisesRegex(ValueError,"Caption"):
            recording_material(self.job,self.config)

    def test_draft_media_is_private_and_streamable(self):
        recording_material(self.job,self.config)
        client=create_app(self.config).test_client()
        base="https://studio.test"
        route="/v3/jobs/"+self.job.name
        media=route+"/video.mp4"
        (self.job/"video.mp4").write_bytes(b"test-player-range")
        self.assertEqual(client.get(media,base_url=base).status_code,401)
        with client.session_transaction(base_url=base) as session:
            session["authenticated"]=True
            session["csrf"]="token"
        self.assertEqual(client.get(media,base_url=base).status_code,404)
        status(self.job,"draft","Ready for review")
        write(self.job/"verification.json",{"frames":self.movie["frames"]})
        with client.get(media,base_url=base,headers={"Range":"bytes=0-3"}) as result:
            self.assertEqual(result.status_code,206)
            self.assertEqual(result.data,b"test")
        html=client.get(route,base_url=base).text
        self.assertIn("muted controls",html)
        for name in MATERIAL:
            link=route+"/material/"+name
            self.assertIn(link,html)
            with client.get(link,base_url=base) as result:
                self.assertEqual(result.status_code,200)
                self.assertIn("attachment",result.headers["Content-Disposition"])
        self.assertEqual(client.get(route+"/material/writing.json",base_url=base).status_code,404)

    def test_failed_layout_count_or_metric_is_visible(self):
        stream=dict(codec_type="video", codec_name="h264",width=1080,height=1920,
                    pix_fmt="yuv420p",color_space="bt709",color_primaries="bt709",
                    color_transfer="bt709",r_frame_rate="30/1",avg_frame_rate="30/1",
                    nb_read_frames=str(self.movie["frames"]),duration=str(self.movie["frames"]/30))
        with patch("verify.subprocess.run") as ffprobe:
            ffprobe.return_value.stderr=b""
            ffprobe.return_value.stdout=json.dumps({"streams":[stream],"format":{"duration":stream["duration"]}})
            rows=[{"frame":i,"issues":[],"count":3} for i in range(self.movie["frames"])]
            write(self.job/"layout.json",rows[:-1])
            with self.assertRaisesRegex(ValueError,"Incomplete layout"):
                check_mp4(self.job)
            rows[7]["issues"].append("overlap")
            write(self.job/"layout.json",rows)
            with self.assertRaisesRegex(ValueError,"frame 7"):
                check_mp4(self.job)
