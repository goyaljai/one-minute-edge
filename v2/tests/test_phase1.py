from fixtures import create, pilot
import copy
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app
from artwork import acquire, change_asset, render_previews, sanitize
from config import ROOT, Settings
from storyboard import note_schema
from contracts import MOVIE, WRITING, validate
from director import direct
from jobs import (approve, check_approval, check_render_approval, lock, read,
                  render_fingerprint, status, write)
from timeline import NeedsRewrite, caption_groups, compile_movie, validate_brief
from worker import work,service_timeout
from verify import check_streams


class Workspace:
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.env = dict(STUDIO_V3_DATA=str(self.tmp / "new"), STUDIO_DATA=str(self.tmp / "protected"),
                        STUDIO_V3_SECRET="a"*48,STUDIO_V3_ACCESS="b"*48)
        self.settings=Settings.load(self.env)
        self.settings.prepare()

    def login(self):
        app = create_app(self.settings)
        self.client = app.test_client()
        self.base = "https://studio.test"
        self.client.set_cookie("studio","b"*48,domain="studio.test")
        self.assertEqual(self.client.get("/v3/library",base_url=self.base).status_code,401)
        html=self.client.get("/v3/",base_url=self.base).text
        csrf=re.search('name="csrf" value="([^"]+)"',html)[1]
        result=self.client.post("/v3/session",base_url=self.base,
                                data={"csrf":csrf,"access":self.settings.access})
        self.assertEqual(result.status_code,303)
        cookie=result.headers["Set-Cookie"]
        for part in ["edge_studio_v3=","Secure","HttpOnly","Path=/v3","SameSite=Strict"]:
            self.assertIn(part,cookie)
        home=self.client.get("/v3/",base_url=self.base).text
        self.csrf=re.search('name="csrf" value="([^"]+)"',home)[1]


class Isolated(Workspace, unittest.TestCase):
    def test_root_guard(self):
        old = Path(self.env["STUDIO_DATA"])
        old.mkdir()
        (self.tmp/"alias").symlink_to(old)
        for root in [old,old/"runs",old.parent,self.tmp/"alias","/var/lib/edge-studio",
                     "/var/lib/edge-studio/runs","/", "relative"]:
            with self.subTest(root=root), self.assertRaises(ValueError):
                Settings.load(dict(self.env,STUDIO_V3_DATA=str(root)))
        (self.settings.data/"jobs").rmdir()
        (self.settings.data/"jobs").symlink_to(old)
        with self.assertRaises(ValueError):
            Settings.load(self.env)
        self.assertEqual(list(old.iterdir()), [])

    def test_one_worker_approval_and_invalidation(self):
        job=create(self.settings)
        with lock(self.settings.data/"worker.lock"), self.assertRaises(BlockingIOError):
            work(self.settings,True)
        with patch("worker.direct") as director:
            work(self.settings,True)
            director.assert_not_called()
        approve(job,1,self.settings)
        self.assertEqual(check_approval(job,self.settings),1)
        with self.assertRaises(ValueError): approve(job,0,self.settings)
        write(job/"writing.json",{})
        with self.assertRaisesRegex(ValueError,"changed"):
            check_approval(job,self.settings)

    def test_artwork_service_pause_preserves_job_and_runs_another(self):
        blocked=create(self.settings)
        ready=create(self.settings)
        status(blocked,"artwork","Artwork service timed out")
        state=read(blocked/"state.json")
        write(blocked/"state.json",{**state,"retryAfter":state["updated"]+180})
        status(ready,"queued","Ready for direction")
        with patch("worker.process") as process:
            work(self.settings,True)
            process.assert_called_once_with(ready,self.settings)
        write(blocked/"state.json",{**read(blocked/"state.json"),"retryAfter":0})
        with patch("worker.process") as process:
            work(self.settings,True)
            process.assert_called_once_with(blocked,self.settings)

    def test_repeated_artwork_timeout_stops_without_an_infinite_queue(self):
        job=create(self.settings)
        status(job,"artwork","Drawing")
        for _ in range(4):
            service_timeout(job,self.settings,TimeoutError("provider unavailable"))
            self.assertEqual(read(job/"state.json")["stage"],"artwork")
        service_timeout(job,self.settings,TimeoutError("provider unavailable"))
        self.assertEqual(read(job/"state.json")["stage"],"failed")
        self.assertEqual(read(job/"service-timeouts.json")["artwork"],5)

    def test_live_direction_contract_includes_distinct_art_briefs(self):
        job=create(self.settings)
        brief,script=pilot()
        shots=read(ROOT/"fixtures/sample-direction.json")["shots"]
        instructions=[dict(code=None,id=s["id"],layout=s["layout"],camera=s["camera"],transition=s["transition"],
            set=s["set"],title=s["title"] if 0<len(s["title"])<=24 else "Trace detail",result="Result",detail="Detail",
            gesture="point",expression="calm",position="left") for s in shots]
        for note,beat in zip(instructions,script["beats"],strict=True):
            note["move"]=dict(preset="build",target="subject",reason="Introduce each part",cue=beat["line"].split()[0],label="")
        gallery=list(read(ROOT/"fixtures/gallery.json").values())
        for item in gallery:
            item["style"]=item["style"][:175]
        proposal=dict(instructions=instructions,gallery=gallery,scenery=dict(subject="Workshop",
            style="Matte",tags=["table","shadow"]))
        def structured_response(config,role,prompt,schema,check):
            self.assertEqual(role,"director")
            self.assertIn(script["hooks"][0],prompt)
            self.assertIn('"claims":',prompt)
            self.assertIn(script["claims"][0]["id"],prompt)
            self.assertIn('"codeCues":',prompt)
            return check(validate(schema,proposal))
        with patch("director.ask",structured_response):
            direction,movie=direct(job,brief,script,0,self.settings)
            self.assertEqual(set(direction["placements"]["gallery"]),{"feed","next"})
            self.assertEqual(movie["scenes"][0]["line"],script["hooks"][0])
            proposal["gallery"][1]=proposal["gallery"][0]
            with self.assertRaisesRegex(ValueError,"visually different"):
                direct(job,brief,script,0,self.settings)

    def test_approval_is_bound_to_stills_and_rendered_once(self):
        self.login()
        job=create(self.settings)
        approve(job,0,self.settings)
        write(job/"scenes.json",{})
        write(job/"previews.json",[])
        for role in ("hook","diagnosis","result"):
            (job/(role+".png")).write_bytes(b"preview")
        status(job,"stills","review")
        url="/v3/jobs/"+job.name
        self.assertEqual(self.client.get(url+"/video.mp4",base_url=self.base).status_code,404)
        def submit(digest):
            return self.client.post(url+"/approve-stills",base_url=self.base,
                                    data={"csrf":self.csrf,"version":digest}).status_code
        digest=render_fingerprint(job,self.settings)
        self.assertEqual(submit("expired"),409)
        self.assertEqual(submit(digest),303)
        self.assertEqual(submit(digest),409)
        check_render_approval(job,self.settings)
        (job/"result.png").write_bytes(b"changed")
        with patch("worker.run_renderer") as command:
            work(self.settings,True)
            command.assert_not_called()
            self.assertEqual(read(job/"state.json")["stage"],"failed")

    def test_interrupted_render_cannot_trigger_another_attempt(self):
        job=create(self.settings)
        approve(job,0,self.settings)
        brief,writing=pilot()
        direction=read(ROOT/"fixtures/sample-direction.json")
        write(job/"direction.json",direction)
        write(job/"scenes.json",compile_movie(brief,{**writing,**direction},0,2.3,""))
        status(job,"rendering","interrupted")
        with patch("worker.run_renderer") as render, patch("worker.check_render_approval"),patch("worker.check_previews"):
            work(self.settings,True)
            render.assert_not_called()
            self.assertIn("interrupted",read(job/"state.json")["message"])

    def test_prefix_auth_and_approval(self):
        self.login()
        self.assertEqual(self.client.get("/library",base_url=self.base).status_code,404)
        self.assertEqual(self.client.post("/v3/jobs",base_url=self.base).status_code,403)
        response=self.client.post("/v3/jobs",base_url=self.base,data={"csrf":self.csrf,"title":"Show a retry","nonce":"b"*32})
        self.assertIn("Show a retry",self.client.get(response.headers["Location"],base_url=self.base).text)
        folder=create(self.settings)
        url="/v3/jobs/"+folder.name
        self.assertTrue(url.startswith("/v3/jobs/"))
        html=self.client.get(url,base_url=self.base).text
        self.assertEqual(html.count('name="hook"'),3)
        citations={c["url"] for c in read(folder/"writing.json")["claims"]}
        self.assertTrue(all(path.startswith("/v3/") or path in citations for path in re.findall('(?:href|action|src)="([^"]+)"',html)))
        self.assertEqual(self.client.post(url+"/approve",base_url=self.base,
                                         data={"csrf":self.csrf,"hook":0}).status_code,409)
        approve(folder,0,self.settings)
        self.assertEqual(self.client.get(url.replace("v3/","v3/api/"),base_url=self.base).json["stage"],"queued")


class Contracts(unittest.TestCase):
    def setUp(self):
        self.brief, self.script=pilot()
        self.script.update(read(ROOT/"fixtures/sample-direction.json"))

    def test_all_ten_briefs_and_caption_roundtrip(self):
        topics=read(ROOT/"fixtures/topics.json")
        self.assertEqual({t["id"] for t in topics},set(range(1,11)))
        self.assertEqual(len({t["title"] for t in topics}),10)
        for topic in topics:
            with self.subTest(title=topic["title"]):
                validate_brief(topic)
                words=topic["hook"].split()
                captions=caption_groups([" ".join(words[n:n+4]) for n in range(0,len(words),4)],words[0],90)
                self.assertEqual(" ".join(w for g in captions for w in g["words"]),topic["hook"])
                self.assertEqual(sum(g["duration"] for g in captions),90)
                self.assertTrue(all(0<=g["highlight"]<len(g["words"])<=4 for g in captions))

    def test_closed_contracts(self):
        def verify(schema):
            if not isinstance(schema,dict): return
            if schema.get("type")=="object":
                self.assertEqual(set(schema["properties"]),set(schema["required"]))
                self.assertIs(schema["additionalProperties"],False)
                for prop in schema["properties"].values(): verify(prop)
            if "items" in schema: verify(schema["items"])
            for variant in schema.get("anyOf",[]):verify(variant)
        for schema in [WRITING,MOVIE,*[note_schema(k) for k in ("trace","decoder","classifier","story")]]: verify(schema)

    def test_one_clock(self):
        for i in range(3):
            m=compile_movie(self.brief,self.script,i,2.3,"")
            self.assertLessEqual(m["frames"],2250)
            self.assertEqual(m["scenes"][0]["line"],self.script["hooks"][i])
            self.assertEqual(m["scenes"][-1]["duration"],150)
            self.assertTrue(m["draft"])
            cursor=0
            for s in m["scenes"]:
                self.assertEqual(cursor,s["start"])
                self.assertLessEqual(30*len(s["line"].split())/s["duration"],2.5)
                self.assertEqual(sum(g["duration"] for g in s["captions"]),s["duration"])
                cursor+=s["duration"]
            self.assertEqual(m["frames"],cursor)
        with self.assertRaises(NeedsRewrite): compile_movie(self.brief,self.script,0,1,"")

    def test_unverified_facts_invalid_math_and_unknown_fields_fail(self):
        for field, key, value in [("beats","claimIds",[]),("shots","layout","injected"),
                                   ("shots","unsafe",True),("shots","events",[])]:
            script=copy.deepcopy(self.script)
            script[field][2][key]=value
            with self.assertRaises(ValueError): compile_movie(self.brief,script,0,2.3,"")
        self.script["diagram"]["workMs"]=6
        with self.assertRaises(ValueError): compile_movie(self.brief,self.script,0,2.3,"")

    def test_export_gate_rejects_audio_wrong_color_and_excess_time(self):
        movie = compile_movie(self.brief,self.script,0,2.3,"")
        duration = str(movie["frames"]/30)
        stream = dict(codec_type="video",codec_name="h264",width=1080,height=1920,
                      pix_fmt="yuv420p",color_space="bt709",color_primaries="bt709",
                      color_transfer="bt709",r_frame_rate="30/1",avg_frame_rate="30/1",
                      nb_read_frames=str(movie["frames"]),duration=duration)
        meta = {"format":{"duration":duration},"streams":[stream]}
        check_streams(meta,movie)
        for change in [{"pix_fmt":"yuv444p"},{"color_space":"unknown"},{"duration":"75.0001"},
                       {"color_transfer":None},{"color_primaries":"bt2020"},{"nb_read_frames":"100"},
                       {"r_frame_rate":"30000/1001"},{"height":1280},
                       {"width":1920,"height":1080},{"width":1080,"height":1080}]:
            with self.assertRaises(ValueError):
                check_streams(dict(meta,streams=[dict(stream,**change)]),movie)
        with self.assertRaises(ValueError):
            check_streams(dict(meta,streams=[stream,{"codec_type":"audio"}]),movie)


def drawing():
    return {"svg":'<svg xmlns="http://www.w3.org/2000/svg" width="410" height="336" viewBox="0 0 410 336">'
            '<g id="sky"><rect width="410" height="336" fill="#ff9933"/></g>'
            '<g id="sun"><circle cx="60" cy="70" r="48" fill="#fffefe"/></g></svg>',
            "parts":[{"name":"sky","dx":0,"dy":0},{"name":"sun","dx":4,"dy":0}]}


def layers():
    return {"layers":[dict(name="sky",dx=0,dy=0,shapes='<rect width="410" height="336" fill="#ff9933"/>'),
                      dict(name="sun",dx=4,dy=0,shapes='<circle cx="60" cy="70" r="48" fill="#fffefe"/>')]}


class Library(Workspace, unittest.TestCase):
    def test_provider_timeout_does_not_consume_visual_redraws(self):
        calls=[]
        def unavailable(cfg,role,prompt,schema,images=()):
            calls.append(role)
            raise TimeoutError("Codex illustrator timed out")
        with self.assertRaisesRegex(TimeoutError,"retried"):
            acquire(self.settings,self.job,self.request,unavailable)
        self.assertEqual(calls,["illustrator"])
        self.assertFalse((self.job/"asset-review-feed.json").exists())
        saved=acquire(self.settings,self.job,self.request,unavailable)
        self.assertTrue(saved["fallback"])
        self.assertIn("unavailable",saved["label"])
        self.assertEqual(read(self.job/"asset-timeouts-feed.json")["count"],2)
        self.assertFalse((self.job/"asset-review-feed.json").exists())

    def test_provider_recovery_preserves_redraw_budget_and_approved_art(self):
        def unavailable(*args,**kwargs):
            raise TimeoutError("temporary artwork outage")
        with self.assertRaises(TimeoutError):
            acquire(self.settings,self.job,self.request,unavailable)
        def restored(cfg,role,prompt,schema,images=()):
            if role=="illustrator":
                return layers()
            return dict(decision="approve",style=4,recognisability=5,phone=5,feedback="Clear")
        saved=acquire(self.settings,self.job,self.request,restored)
        self.assertFalse(saved["fallback"])
        self.assertFalse((self.job/"asset-timeouts-feed.json").exists())
        self.assertEqual(len(read(self.job/"asset-review-feed.json")),1)

    def test_art_review_timeout_keeps_the_exact_pose_and_costs_no_redraw(self):
        calls=[]
        def request(c,role,prompt,schema,images=()):
            calls.append((role,tuple(p.read_bytes() for p in images)))
            if role=="illustrator":
                return layers()
            if len(calls)==2:
                raise TimeoutError("no reply")
            return dict(decision="approve",style=4,recognisability=5,phone=5,feedback="Clear")
        saved=acquire(self.settings,self.job,self.request,request)
        self.assertFalse(saved["fallback"])
        self.assertEqual([r for r,_ in calls],["illustrator","art director","art director"])
        self.assertEqual(calls[1],calls[2])
        self.assertEqual(len(read(self.job/"asset-review-feed.json")),1)

    def test_a_failed_translation_check_never_uses_up_the_last_visual_review(self):
        slot=self.request["slot"]
        folder=self.job/"assets"/slot
        folder.mkdir(parents=True)
        write(folder/"asset.json",dict(kind="prop",fallback=True))
        write(self.job/"asset-review-feed.json",[dict(decision="redraw",feedback="Refine shape"),
             dict(feedback="At least one part should move"),dict(decision="redraw",feedback="Leave room")])
        status(self.job,"artwork","Running")
        calls=[]
        def order(cfg,role,prompt,schema,images=()):
            calls.append(role)
            if role=="illustrator":
                a=layers()
                a["layers"][0]["shapes"]='<rect x="36" y="26" width="261" height="190" fill="#ffeedd"/>'
                for part in a["layers"]:part["visible"]="both"
                return a
            return dict(decision="approve",style=4,recognisability=5,phone=5,feedback="OK")
        self.assertFalse(acquire(self.settings,self.job,self.request,order,kind="prop")["fallback"])
        self.assertEqual(calls,["illustrator","art director"])
        self.assertTrue(read(self.job/"superseded-fallbacks/feed/asset.json")["fallback"])
        self.assertEqual(sum("decision" in h for h in read(self.job/"asset-review-feed.json")),3)

    def test_reviewer_sees_both_prop_states_and_shared_silhouette(self):
        from artwork import assemble
        art=layers()
        base,mark=art["layers"]
        base.update(visible="both",shapes='<rect x="40" y="38" width="270" height="228" fill="#ffaaff"/>')
        mark.update(visible="before",dx=0,dy=0,shapes='<circle cx="118" cy="98" r="44" fill="#333333"/>')
        art["layers"].append(dict(mark,name="result",visible="after",
                                shapes='<rect x="190" y="72" width="66" height="130" fill="#007744"/>'))
        def generate(cfg,role,prompt,schema,images=()):
            if role=="illustrator":
                return art
            self.assertNotEqual(images[0].read_bytes(),images[1].read_bytes())
            self.assertNotEqual(images[2].read_bytes(),images[3].read_bytes())
            return dict(decision="approve",style=4,recognisability=5,phone=5,feedback="Clear")
        result=acquire(self.settings,self.job,self.request,generate,kind="prop")
        self.assertFalse(result["fallback"])
        parts=read(self.job/"assets/feed/animation.json")
        self.assertEqual([p["visible"] for p in parts],["both","before","after"])
        art["layers"][2]["shapes"]=mark["shapes"]
        svg,still=assemble(art,prop=True)
        with self.assertRaisesRegex(ValueError,"previews match"):
            render_previews(self.tmp,svg,still,transparent=True)
        base["visible"]="before"
        with self.assertRaisesRegex(ValueError,"shared silhouette"):
            assemble(art,prop=True)
        base["visible"]="invalid"
        with self.assertRaises(ValueError):
            assemble(art,prop=True)

    def test_high_craft_scores_cannot_override_redraw(self):
        reviews=[]
        def request(c,role,prompt,schema,images=()):
            self.assertNotIn("private-speech-tag",prompt)
            self.assertIn("Never request lettering",prompt)
            if role=="illustrator":
                if reviews:
                    self.assertIn("Remove invented figures",prompt)
                return layers()
            reviews.append(role)
            return dict(decision="redraw",style=5,recognisability=5,phone=5,feedback="Remove invented figures")
        result=acquire(self.settings,self.job,dict(self.request,tags=["private-speech-tag","other"]),request)
        self.assertTrue(result["fallback"])
        self.assertEqual(len(reviews),3)
        self.assertFalse(list((self.settings.data/"library").iterdir()))

    def test_action_is_approved_from_frames_and_pinned_across_library_changes(self):
        commands=[]
        keys=[dict(at=t,plate=p,x=0,y=0,angle=a,scale=100) for t,p,a in
              [(0,0,0),(30,48,-6),(71,48,-4),(100,100,0)]]
        def generate(cfg,role,prompt,schema,images=()):
            commands.append(role)
            if role=="choreographer":
                if len(commands)>1:
                    self.assertIn("Previous key poses",prompt)
                    self.assertIn("Hold pose 2",prompt)
                    self.assertIn('"plate": 48',prompt)
                return dict(clip="directed-pointup",keys=keys)
            self.assertEqual([p.name for p in images],["preview.png","phone.png"])
            self.assertNotIn('"keys"',prompt)
            if len(commands)==2:
                return dict(decision="redraw",style=4,recognisability=3,phone=3,feedback="Hold pose 2")
            return dict(decision="approve",style=4,recognisability=4,phone=5,feedback="Clear hold")
        def render(folder,program,*,mirrored):
            self.assertTrue(mirrored)
            self.assertEqual(program["keys"],keys)
            paths=[folder/name for name in ("preview.png","phone.png")]
            for path in paths:
                path.write_bytes(b"preview")
            return paths
        write(self.job/"direction.json",dict(
            placements=dict(performance=dict(scene="show",slot="feed")),
            shots=[dict(id="show",layout="probe",characters=[dict(id="bit",position="right")])]))
        with patch("artwork.preview_action",side_effect=render):
            saved=acquire(self.settings,self.job,self.request,generate,kind="action")
        self.assertEqual(commands,["choreographer","art director"]*2)
        self.assertFalse(saved["fallback"])
        change_asset(self.settings,saved["id"],"delete")
        self.assertEqual(read(self.job/"assets/feed/animation.json")["keys"],keys)
        self.assertEqual(acquire(self.settings,self.job,self.request,None,kind="action")["id"],saved["id"])

    def test_new_diagram_is_validated_before_the_reviewer_sees_renders(self):
        import subprocess
        from artwork import assemble
        art=layers()
        art["layers"][0]["shapes"]='<rect x="48" y="35" width="276" height="160" fill="#ff9933"/>'
        def fake(cfg,role,prompt,schema,images=()):
            if role=="illustrator":
                return art
            self.assertNotIn("<svg",prompt)
            self.assertEqual(len(images),4)
            # The second layer overlaps the first. It must be absent until the
            # build begins, as in the Remotion scene, even if dx/dy are tiny.
            pixels=subprocess.check_output(["node","--input-type=module","-e",
                "import sharp from 'sharp';for(const f of process.argv.slice(1))"
                "process.stdout.write(await sharp(f).extract({left:68,top:72,width:1,height:1}).ensureAlpha().raw().toBuffer());",
                *images[:2]],cwd=ROOT)
            self.assertEqual(pixels,bytes.fromhex("ff9933ff fffefeff"))
            return dict(decision="approve",style=5,recognisability=5,phone=4,feedback="Clear")
        saved=acquire(self.settings,self.job,self.request,fake,kind="diagram")
        self.assertEqual(saved["kind"],"diagram")
        self.assertFalse(saved["fallback"])
        art["layers"][1]["name"]="sky"
        with self.assertRaises(ValueError):
            assemble(art)
        art["layers"][1]["name"]="sun"
        art["layers"][1]["shapes"]='<script>alert(1)</script>'
        with self.assertRaises(ValueError):
            assemble(art)

    def setUp(self):
        super().setUp()
        self.request=read(ROOT/"fixtures/gallery.json")["feed"]
        self.job=create(self.settings)

    def test_reject_unsafe_svg_mismatches_and_overflow(self):
        for fragment in ['<script/>','<image href="a"/>','<g/>','<rect style="x"/>',
                         '<path onload="x"/>','<path fill="url(file:///example)"/>']:
            art=drawing()
            art["svg"]=art["svg"].replace("<circle",fragment+"<circle")
            with self.assertRaises(ValueError): sanitize(art)
        art=drawing()
        art["parts"][0]["name"]="wrong"
        with self.assertRaises(ValueError): sanitize(art)
        art=drawing()
        art["parts"][0]["dx"]=1
        with self.assertRaises(ValueError):render_previews(self.tmp,sanitize(art),art["parts"])

    def test_separate_review_cache_disable_delete(self):
        calls=[]
        def fake(cfg,role,prompt,schema,images=()):
            calls.append(role)
            if role=="illustrator":
                if len(calls)==3:self.assertIn("increase contrast",prompt)
                return layers()
            self.assertNotIn("<svg",prompt)
            self.assertEqual(len(images),4)
            for p in images:self.assertTrue(p.read_bytes().startswith(b"\x89PNG"))
            return dict(decision="approve",style=4,recognisability=5,phone=2 if len(calls)==2 else 4,feedback="increase contrast")
        result=acquire(self.settings,self.job,self.request,fake)
        self.assertEqual(calls,["illustrator","art director"]*2)
        duplicate=acquire(self.settings,create(self.settings),self.request,None)
        self.assertEqual(duplicate["id"],result["id"])
        self.login()
        self.assertIn("Recognition",self.client.get("/v3/library",base_url=self.base).text)
        for op in ("disable","delete"):
            self.assertEqual(self.client.post("/v3/library/"+result["id"]+"/"+op,base_url=self.base,
                                              data={"csrf":self.csrf}).status_code,303)
            if op=="disable":
                self.assertFalse(read(self.settings.data/"library"/result["id"]/"asset.json")["enabled"])
        self.assertFalse(list((self.settings.data/"library").iterdir()))
        self.assertEqual(acquire(self.settings,self.job,self.request,None)["id"],result["id"])
        self.assertTrue((self.job/"assets/feed/art.svg").exists())
        revision=acquire(self.settings,create(self.settings),self.request,fake)
        self.assertEqual(revision["version"],2)
        self.assertNotEqual(revision["id"],result["id"])

    def test_two_redraws_then_fallback(self):
        def bad(*args,**kwargs):
            return {"svg":"<script/>","parts":drawing()["parts"]}
        self.assertTrue(acquire(self.settings,self.job,self.request,bad)["fallback"])
        self.assertEqual(len(read(self.job/"asset-review-feed.json")),3)
        self.assertFalse(list((self.settings.data/"library").iterdir()))

    def test_no_adjacent_repeat_and_resume_redraw_budget(self):
        def fake(cfg,role,prompt,schema,images=()):
            if role=="illustrator":
                return layers()
            return dict(decision="approve",style=5,recognisability=4,phone=5,feedback="Pass")
        request=dict(self.request,slot="next")
        original=acquire(self.settings,self.job,self.request,fake)
        history=self.job/"asset-review-next.json"
        write(history,[{"feedback":"Different artwork needed"}]*2)
        self.assertTrue(acquire(self.settings,self.job,request,fake)["fallback"])
        self.assertEqual(len(read(history)),3)
        self.assertEqual(acquire(self.settings,create(self.settings),request,None)["id"],original["id"])
