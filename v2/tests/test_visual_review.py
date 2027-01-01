from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import shutil
import unittest
from unittest.mock import patch
from time import time
from PIL import Image
from test_phase1 import Workspace
from test_owner import mocked_chain
from config import ROOT
from jobs import read,write,status,check_approval,check_render_approval,render_fingerprint
from editor import submit
from production import prepare_script
from script_check import EditorialHold,check_resume,review_script
from storyboard import compile_notes
from critic import DIMENSIONS
from corrections import queue_correction,queue_reviewed_drafts,edition,verify_source,pending_editions,withdraw_unstarted
from visual_review import preview_sheets,review_before_encode,repair,recover_interrupted_repair,REPAIR_FILES
from deploy.pin_default_logo import pin
from deploy.prune_finished import prune_job
from branding import current_logo,save_logo
from promotion import promote_ready,promoted_edition,reconcile
from worker import retry_failed,service_timeout

class VisualReview(Workspace,unittest.TestCase):
    def test_finished_checkpoint_pruning_keeps_video_and_review(self):
        video=b"verified silent video"
        (self.job/"video.mp4").write_bytes(video)
        write(self.job/"stills-approval.json",dict(digest=render_fingerprint(self.job,self.settings)))
        write(self.job/"verification.json",dict(ok=True))
        write(self.job/"review.json",dict(videoHash=sha256(video).hexdigest()))
        status(self.job,"draft","Finished")
        for name in ("resume-layout","layout-correction","visual-review/before-0"):
            folder=self.job/name
            folder.mkdir(parents=True,exist_ok=True)
            (folder/"old.png").write_bytes(b"obsolete frames")
        expected=len(b"obsolete frames")*3+sum(p.stat().st_size for p in (self.job/"preflight").rglob("*") if p.is_file())
        expected+=sum(p.stat().st_size for d in (self.job/"visual-review").glob("evidence-*") for p in d.rglob("*") if p.is_file())
        self.assertEqual(prune_job(self.job),expected)
        self.assertEqual(prune_job(self.job,apply=True),expected)
        self.assertTrue((self.job/"video.mp4").is_file())
        self.assertTrue((self.job/"review.json").is_file())
        self.assertFalse((self.job/"preflight").exists())
        self.assertFalse((self.job/"resume-layout").exists())
        check_render_approval(self.job,self.settings)

    def setUp(self):
        super().setUp()
        self.job=submit(self.settings,dict(title="Why does it change?",intent="create",nonce="c"*32))
        answers,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(self.job,self.settings,invoke)
        answers["script reviewer"]=dict(decision="use",hook=0,topicMatch=True,reason="Clear",changes=[])
        review_script(self.job,self.settings,invoke)
        script=read(self.job/"writing.json")
        notes=answers["director"]
        self.notes=notes
        for b,n in zip(script["beats"],notes["instructions"]):
            n["move"]["cue"]=b["groups"][0]
        direction,movie=compile_notes(read(self.job/"brief.json"),script,0,self.settings,notes)
        write(self.job/"direction.json",direction)
        write(self.job/"scenes.json",movie)
        self.movie=movie
        self.good=dict(scores=dict.fromkeys(DIMENSIONS,4),verdict="Clear",limits="Stills only",findings=[])
        folder=self.job/"preflight"
        folder.mkdir()
        samples=[]
        for s in movie["scenes"]:
            for offset in (0,15,s["duration"]-1):
                n=s["start"]+offset
                Image.new("RGB",(108,192),"ivory").save(folder/f"{n}.png")
                samples.append(dict(frame=n,count=4,issues=[]))
        write(folder/"layout.json",samples)
        write(folder/"previews.json",[])
        (self.job/"assets").mkdir()
        for name in ("hook","diagnosis","result"):
            Image.new("RGB",(108,192),"ivory").save(self.job/(name+".png"))
        write(self.job/"previews.json",[])
        write(self.job/"stills-approval.json",{})
        self.index,_=preview_sheets(self.job)
        self.bad=deepcopy(self.good)
        self.bad["scores"]["mutedClarity"]=2
        self.bad["findings"]=[dict(sceneId=self.index[1]["sceneId"],frame=self.index[1]["frames"][1],
            severity="major",observation="Result not visible",suggestion="Show both readings",patch=None)]
        opening=dict(question="What changed?",firstShot="Visible subject",answer="New result",clear=True,answered=True)
        self.screened_good=dict(self.good,opening=opening)
        self.screened=dict(deepcopy(self.bad),opening=opening)
        self.screened["findings"][0]["category"]="missing_change"

    def test_preview_indices_match_real_files_and_reject_bad_layout(self):
        stale=self.movie["scenes"][1]["start"]+self.movie["scenes"][1]["duration"]-2
        Image.new("RGB",(108,192),"red").save(self.job/"preflight"/f"{stale}.png")
        latest,_=preview_sheets(self.job)
        self.assertFalse(any(stale in row["frames"] for row in latest))
        self.assertEqual(len(self.index),len(self.movie["scenes"]))
        for row in self.index:
            self.assertTrue(all((self.job/"preflight"/f"{n}.png").is_file() for n in row["frames"]))
        write(self.job/"preflight/layout.json",[dict(frame=0,count=1,issues=["overflow"])])
        with self.assertRaisesRegex(ValueError,"Technical layout"):
            preview_sheets(self.job)

    def test_repair_reuses_closed_grammars_for_every_scene(self):
        from contracts import validate
        from jsonschema import Draft202012Validator
        direction=read(self.job/"direction.json")
        script=read(self.job/"writing.json")
        ids=[b["id"] for b in script["beats"]]
        middle=ids[1:-1]
        direction["placements"].update(intent=dict.fromkeys(ids),observations={})
        write(self.job/"direction.json",direction)
        review=dict(findings=[dict(sceneId=sid,severity="major") for sid in ids])
        schema=repair(self.job,self.settings,review,[],lambda c,r,p,s,**kw:s)
        Draft202012Validator.check_schema(schema)
        self.assertEqual(set(schema["$defs"]),{"edit","demonstration","intent","observation"})
        props=schema["properties"]
        for sid in middle:
            self.assertEqual(props["edits"]["properties"][sid],{"$ref":"#/$defs/edit"})
            self.assertEqual(props["demonstrations"]["properties"][sid],{"$ref":"#/$defs/demonstration"})
            self.assertEqual(props["observations"]["properties"][sid],{"$ref":"#/$defs/observation"})
        for sid in ids:
            self.assertEqual(props["intent"]["properties"][sid],{"$ref":"#/$defs/intent"})
        fake=dict(lead=None,artwork=[],edits=dict.fromkeys(ids[1:]),intent=dict.fromkeys(ids),
                  observations=dict.fromkeys(middle),demonstrations=dict.fromkeys(middle))
        validate(schema,fake)
        for part in ("edits","demonstrations","observations","intent"):
            bad=deepcopy(fake)
            bad[part][middle[0]]={"invalid":True}
            with self.assertRaises(ValueError):
                validate(schema,bad)

    def test_director_changes_only_rejected_scene_and_keeps_timing(self):
        note=dict(self.notes["instructions"][1],title="Inspect this result")
        response=dict(artwork=[],edits={note["id"]:note},demonstrations={note["id"]:None})
        judge=lambda c,r,p,s,images,check:check(deepcopy(response))
        direction,movie=repair(self.job,self.settings,self.bad,[],judge)
        self.assertEqual(movie["frames"],self.movie["frames"])
        self.assertEqual(movie["scenes"][1]["title"],note["title"])
        self.assertEqual([s["line"] for s in movie["scenes"]],[s["line"] for s in self.movie["scenes"]])
        locked=self.movie["scenes"][-2]["id"]
        response["demonstrations"][locked]=dict(self.movie["scenes"][1]["diagram"]["steps"][-1],
                                                  view="auto",outcome="Unrelated change")
        with self.assertRaisesRegex(ValueError,"Additional properties"):
            repair(self.job,self.settings,self.bad,[],judge)

    def test_story_review_cannot_patch_copy_that_the_renderer_does_not_show(self):
        from critic import assess,display_bindings,samples
        scene=self.movie["scenes"][1]
        bound=display_bindings(scene,1,{})
        self.assertEqual(bound["patchFields"],["title"])
        self.assertEqual(bound["displayText"]["demonstration.outcome"],scene["diagram"]["steps"][0]["outcome"])
        review=deepcopy(self.bad)
        review["findings"][0]["patch"]=dict(field="copy.result",value="Unused result")
        with self.assertRaisesRegex(ValueError,"visible patchFields"):
            assess(review,self.index)
        # Previous reviews stay readable, including their historical proposals.
        assess(review,self.index,strict_fields=False)
        review["findings"][0]["patch"]=None
        assess(review,self.index)
        compare=display_bindings(scene,1,dict(views={scene["id"]:"compare"}))
        self.assertEqual(compare["patchFields"],["title","copy.detail","copy.result"])
        self.assertEqual(compare["displayText"]["copy.result"],scene["copy"]["result"])
        movie=deepcopy(self.movie)
        movie["scenes"][1]["code"]={"lines":["example = true","..."],"result":["Example result"]}
        rows=samples(movie,dict(views={scene["id"]:"compare"}))
        self.assertEqual(rows[1]["patchFields"],["title"])
        self.assertIn("code",rows[1]["displayText"])
        self.assertNotIn("demonstration.outcome",rows[1]["displayText"])

    def test_repair_director_receives_actual_story_text_bindings(self):
        import json
        note=dict(self.notes["instructions"][1],title="Inspect this result")
        response=dict(artwork=[],edits={note["id"]:note},demonstrations={note["id"]:None})
        def judge(c,r,p,s,images,check):
            data=json.loads(p.splitlines()[-1])
            fields=data["displayBindings"][note["id"]]
            self.assertEqual(fields["patchFields"],["title"])
            self.assertIn("demonstration.sourceLabel",fields["displayText"])
            return check(deepcopy(response))
        repair(self.job,self.settings,self.bad,[],judge)

    def test_repair_can_change_hook_art_without_changing_approved_words(self):
        script=read(self.job/"writing.json")
        response=dict(artwork=[],lead=script["diagram"]["props"][1]["slot"])
        review=deepcopy(self.bad)
        review["findings"][0].update(sceneId=self.movie["scenes"][0]["id"],frame=15)
        judge=lambda c,r,p,s,images,check:check(deepcopy(response))
        direction,movie=repair(self.job,self.settings,review,[],judge)
        self.assertEqual(direction["placements"]["cover"],response["lead"])
        self.assertEqual(movie,self.movie)
        response.update(edits={"step-1":None},demonstrations={"step-1":None})
        with self.assertRaisesRegex(ValueError,"Additional properties.*lead"):
            repair(self.job,self.settings,self.bad,[],judge)

    def test_rejected_replacement_art_restores_old_assets_and_direction(self):
        initial=(self.job/"direction.json").read_bytes()
        slot=read(self.job/"direction.json")["resources"][0]["slot"]
        folder=self.job/"assets"/slot
        folder.mkdir()
        write(folder/"asset.json",dict(hash="approved-original",fallback=False))
        (folder/"art.svg").write_text("approved illustration")
        def fix(*args):
            direction=read(self.job/"direction.json")
            direction["resources"][0]["subject"]="Revised state"
            return direction,read(self.job/"scenes.json")
        def rejected(c,j,r,**kwargs):
            self.assertIn("approved-original",kwargs["excluded"])
            folder.mkdir()
            write(folder/"asset.json",dict(fallback=True))
        judge=lambda c,r,p,s,images,check:check(self.screened)
        with patch("visual_review.repair",side_effect=fix) as repairs,patch("visual_review.acquire",side_effect=rejected):
            review_before_encode(self.job,self.settings,lambda *a:self.fail("Do not render rejected art"),None,judge)
        self.assertEqual(repairs.call_count,2)
        self.assertIn("Replacement artwork",repairs.call_args.args[-1])
        self.assertEqual((self.job/"direction.json").read_bytes(),initial)
        self.assertEqual((folder/"art.svg").read_text(),"approved illustration")
        self.assertFalse(read(self.job/"visual-verdict.json")["passed"])

    def test_pass_is_cached_and_stale_previews_are_not_reused(self):
        calls=[]
        def judge(c,role,prompt,schema,images,check):
            calls.append(role)
            self.assertTrue(all(p.is_file() for p in images))
            return check(self.screened_good)
        render=lambda *a:self.fail("Passing preview must not render")
        review_before_encode(self.job,self.settings,render,None,judge)
        review_before_encode(self.job,self.settings,render,None,judge)
        self.assertEqual(len(calls),1)
        Image.new("RGB",(108,192),"black").save(self.job/"hook.png")
        review_before_encode(self.job,self.settings,render,None,judge)
        self.assertEqual(len(calls),2)

    def test_two_repairs_then_honest_warning_and_no_video_created(self):
        calls=[]
        def judge(c,role,prompt,schema,images,check):
            calls.append(role)
            return check(self.screened)
        def fix(*args):
            direction=read(self.job/"direction.json")
            movie=read(self.job/"scenes.json")
            movie["scenes"][1]["title"]+="!"
            return direction,movie
        with patch("visual_review.repair",side_effect=fix) as repairing:
            review_before_encode(self.job,self.settings,lambda *a:None,lambda *a:None,judge)
        self.assertEqual(repairing.call_count,2)
        # The mock renderer left every pixel identical. No duplicate critic call.
        self.assertEqual(len(calls),1)
        self.assertFalse(read(self.job/"visual-verdict.json")["passed"])
        self.assertFalse((self.job/"video.mp4").exists())

    def test_codex_timeout_counts_but_does_not_buy_another_critic_call(self):
        judge=lambda c,r,p,s,images,check:check(self.screened)
        with patch("visual_review.repair",side_effect=TimeoutError("artwork service unavailable")) as repairing:
            with self.assertRaises(TimeoutError):
                review_before_encode(self.job,self.settings,None,None,judge)
            with self.assertRaises(TimeoutError):
                review_before_encode(self.job,self.settings,None,None,judge)
        self.assertEqual(repairing.call_count,2)
        self.assertEqual(len(list((self.job/"visual-review").glob("attempt-*.json"))),2)
        self.assertTrue((self.job/"visual-review/round-0.json").is_file())
        self.assertFalse((self.job/"visual-review/round-1.json").exists())
        self.assertFalse((self.job/"visual-verdict.json").exists())

    def test_repeated_visual_service_timeout_exports_only_a_labelled_draft(self):
        write(self.job/"stills-approval.json",dict(digest=render_fingerprint(self.job,self.settings)))
        status(self.job,"visual_review","Checking")
        for count in (1,2):
            service_timeout(self.job,self.settings,TimeoutError("critic unavailable"))
            state=read(self.job/"state.json")
            self.assertEqual(state["stage"],"visual_review")
            self.assertGreater(state["retryAfter"],state["updated"])
            self.assertEqual(read(self.job/"service-timeouts.json")["visual_review"],count)
        service_timeout(self.job,self.settings,TimeoutError("critic unavailable"))
        self.assertEqual(read(self.job/"state.json")["stage"],"render_queued")
        verdict=read(self.job/"visual-verdict.json")
        self.assertFalse(verdict["passed"])
        self.assertEqual(verdict["rounds"],0)
        self.assertEqual(verdict["digest"],render_fingerprint(self.job,self.settings))

    def test_replacement_art_timeout_restores_the_approved_preview(self):
        original=(self.job/"direction.json").read_bytes()
        slot=read(self.job/"direction.json")["resources"][0]["slot"]
        pinned=self.job/"assets"/slot
        pinned.mkdir()
        write(pinned/"asset.json",dict(hash="verified-art",fallback=False))
        (pinned/"art.svg").write_text("approved illustration")
        def fix(*args):
            direction=read(self.job/"direction.json")
            direction["resources"][0]["subject"]="Revised state"
            return direction,read(self.job/"scenes.json")
        judge=lambda c,r,p,s,images,check:check(self.screened)
        with patch("visual_review.repair",side_effect=fix),patch("visual_review.acquire",side_effect=TimeoutError("service unavailable")):
            with self.assertRaises(TimeoutError):
                review_before_encode(self.job,self.settings,None,None,judge)
        self.assertEqual((self.job/"direction.json").read_bytes(),original)
        self.assertEqual((pinned/"art.svg").read_text(),"approved illustration")
        self.assertEqual(read(self.job/"state.json")["stage"],"visual_review")
        self.assertFalse((self.job/"visual-verdict.json").exists())

    def test_bad_repair_restores_verified_input(self):
        initial=(self.job/"scenes.json").read_bytes()
        def fix(*args):
            movie=deepcopy(self.movie)
            movie["scenes"][1]["title"]="Changed"
            return read(self.job/"direction.json"),movie
        def reject(*args):raise ValueError("overflow")
        judge=lambda c,r,p,s,images,check:check(self.screened)
        with patch("visual_review.repair",side_effect=fix):
            review_before_encode(self.job,self.settings,reject,None,judge)
        self.assertEqual((self.job/"scenes.json").read_bytes(),initial)
        self.assertIn("overflow",read(self.job/"visual-verdict.json")["error"])

    def test_interrupted_visual_repair_restores_last_approved_preflight(self):
        write(self.job/"stills-approval.json",dict(digest=render_fingerprint(self.job,self.settings)))
        archive=self.job/"visual-review/before-0"
        archive.mkdir()
        for name in REPAIR_FILES:
            if (self.job/name).is_file():shutil.copyfile(self.job/name,archive/name)
        for name in ("preflight","assets"):
            shutil.copytree(self.job/name,archive/name)
        broken=deepcopy(self.movie)
        broken["scenes"][1]["title"]="Half-written visual repair"
        write(self.job/"scenes.json",broken)
        with self.assertRaises(ValueError):check_render_approval(self.job,self.settings)
        self.assertTrue(recover_interrupted_repair(self.job,self.settings))
        self.assertEqual(read(self.job/"scenes.json"),self.movie)
        check_render_approval(self.job,self.settings)

    def test_corrected_edition_preserves_original_and_is_private(self):
        self.login()
        (self.job/"video.mp4").write_bytes(b"ORIGINAL")
        write(self.job/"verification.json",{})
        write(self.job/"review.json",dict(videoHash=sha256(b"ORIGINAL").hexdigest(),assessment=self.good))
        status(self.job,"draft","Logo pending")
        with self.assertRaisesRegex(ValueError,"No material"):
            queue_correction(self.settings,self.job.name)
        self.assertEqual(queue_reviewed_drafts(self.settings,{self.job.name}),1)
        self.assertEqual(queue_reviewed_drafts(self.settings,{self.job.name}),0)
        corrected=edition(self.settings,self.job.name)
        image=BytesIO()
        Image.new("RGBA",(120,80),"#173D35").save(image,format="PNG")
        self.assertEqual(pin(self.settings,image.getvalue())["pinned"],1)
        self.assertIsNone(current_logo(self.job))
        self.assertIsNotNone(current_logo(corrected))
        self.assertEqual(len(list((self.settings.data/"jobs").iterdir())),1)
        self.assertEqual(corrected,edition(self.settings,self.job.name))
        verify_source(self.settings,corrected)
        self.assertEqual(check_approval(corrected,self.settings),0)
        self.assertEqual(len(list(pending_editions(self.settings))),1)
        queued=read(corrected/"state.json")
        write(corrected/"state.json",dict(queued,retryAfter=time()+180))
        self.assertEqual(list(pending_editions(self.settings)),[])
        write(corrected/"state.json",queued)
        with self.assertRaisesRegex(ValueError,"already"):
            queue_correction(self.settings,self.job.name,all_drafts=True)
        write(corrected/"scenes.json",self.movie)
        with self.assertRaisesRegex(ValueError,"started"):
            withdraw_unstarted(self.settings,self.job.name)
        url="/v3/jobs/"+self.job.name
        page=self.client.get(url,base_url=self.base)
        self.assertIn("View correction",page.text)
        with self.client.get(url+"/video.mp4",base_url=self.base) as response:
            self.assertEqual(response.data,b"ORIGINAL")
        self.assertEqual(self.client.get(url+"/video.mp4?edition=corrected",base_url=self.base).status_code,404)
        (corrected/"video.mp4").write_bytes(b"CORRECTED")
        status(corrected,"draft","Check")
        with self.client.get(url+"/video.mp4?edition=corrected",base_url=self.base) as response:
            self.assertEqual(response.data,b"CORRECTED")
        with self.client.get(url+"/video.mp4",base_url=self.base) as response:
            self.assertEqual(response.data,b"ORIGINAL")
        self.assertEqual(self.client.post(url+"/rating?edition=corrected",base_url=self.base,
            data=dict(csrf=self.csrf)).status_code,403)
        (self.job/"video.mp4").write_bytes(b"CHANGED")
        with self.assertRaisesRegex(ValueError,"has changed"):
            verify_source(self.settings,corrected)

    def test_owner_controlled_draft_can_queue_separate_unpromoted_correction(self):
        from promotion import promote_ready
        from evidence import index_for
        original=b"OWNER CONTROLLED DRAFT"
        (self.job/"video.mp4").write_bytes(original)
        write(self.job/"verification.json",dict(ok=True))
        modern=index_for(self.movie,read(self.job/"placements.json") if (self.job/"placements.json").exists() else {})
        assessment=deepcopy(self.bad)
        assessment["findings"][0]["frame"]=modern[1]["frames"][1]
        write(self.job/"review.json",dict(videoHash=sha256(original).hexdigest(),assessment=assessment,evidenceVersion=1))
        write(self.job/"release-gate.json",dict(ownerRequired=True,issues=["Visual finding"]))
        status(self.job,"draft","Review required")
        corrected=queue_correction(self.settings,self.job.name)
        verify_source(self.settings,corrected)
        self.assertEqual((self.job/"video.mp4").read_bytes(),original)
        self.assertEqual(read(corrected/"state.json")["stage"],"queued")
        self.assertFalse(promote_ready(self.settings,corrected))
        self.assertFalse((self.job/"promotion.json").exists())

    def test_correction_keeps_the_original_current_verified_script_decision(self):
        original=b"APPROVED DRAFT"
        (self.job/"video.mp4").write_bytes(original)
        write(self.job/"verification.json",dict(ok=True))
        write(self.job/"review.json",dict(videoHash=sha256(original).hexdigest(),assessment=self.bad))
        status(self.job,"draft","Check before sharing")
        corrected=queue_correction(self.settings,self.job.name)
        hook=check_approval(corrected,self.settings)
        check_resume(corrected,self.settings,hook,self.fail)
        status(corrected,"rewrite","Prior subjective reading disagreed")
        retry_failed(corrected,self.settings)
        self.assertEqual(read(corrected/"state.json")["stage"],"queued")
        check_resume(corrected,self.settings,hook,self.fail)
        approval=read(self.job/"approval.json")
        checkpoint=self.job/("editorial-check-"+approval["editorialKey"][:20]+".json")
        checkpoint.unlink()
        with patch("script_check.verify_final",return_value=dict(passed=False,issues=["Source review required"])):
            with self.assertRaises(EditorialHold):
                check_resume(corrected,self.settings,hook,self.fail)

    def test_correction_retains_latest_reviewed_prop_instead_of_old_cache(self):
        from director import retain_props
        from artwork import acquire
        slot=read(self.job/"writing.json")["diagram"]["props"][0]["slot"]
        meta=dict(id="a"*20+"-2",kind="prop",fallback=False,enabled=True,hash="revised-hash",
                  subject="Revised object",requestSubject="Reviewed before and after states",
                  style="Warm solid",tags=["object","states"])
        art=self.job/"assets"/slot;art.mkdir()
        write(art/"asset.json",meta);write(art/"animation.json",[])
        (art/"art.svg").write_text("reviewed vector")
        lib=self.settings.data/"library"/meta["id"];lib.mkdir(parents=True)
        write(lib/"asset.json",meta)
        (self.job/"video.mp4").write_bytes(b"ORIGINAL")
        write(self.job/"verification.json",{})
        write(self.job/"review.json",dict(videoHash=sha256(b"ORIGINAL").hexdigest(),assessment=self.bad))
        status(self.job,"draft","Check before sharing")
        corrected=queue_correction(self.settings,self.job.name)
        self.assertEqual((corrected/"assets"/slot/"art.svg").read_bytes(),(art/"art.svg").read_bytes())
        direction=dict(resources=[dict(slot=slot,kind="prop",subject="Original static object",style="Old",tags=["old","object"])])
        resource=retain_props(corrected,direction)["resources"][0]
        self.assertEqual(resource["subject"],meta["requestSubject"])
        request={k:v for k,v in resource.items() if k!="kind"}
        with patch("artwork.search",side_effect=AssertionError("must retain pinned revision")):
            actual=acquire(self.settings,corrected,request,kind="prop")
        self.assertEqual(actual["hash"],meta["hash"])
        verify_source(self.settings,corrected)

    def test_repair_offers_only_the_original_demonstration_family(self):
        def available():
            schema=repair(self.job,self.settings,self.bad,[],lambda c,r,p,s,**kw:s)
            return schema["$defs"]["demonstration"]["anyOf"][0]["properties"]["view"]["enum"]
        ordinary={"auto","detail","compare","queue"}
        self.assertEqual(set(available()),ordinary)
        # A later job using forces still needs those options in the shared grammar.
        old=read(self.job/"direction.json")
        old["placements"]["views"]={old["shots"][1]["id"]:"balance"}
        write(self.job/"direction.json",old)
        self.assertEqual(set(available()),ordinary|{"balance","pivot","resolve","project","compensate"})

    def test_minor_hook_polish_cannot_replace_the_valid_main_subject(self):
        script=read(self.job/"writing.json")
        response=dict(artwork=[],lead=script["diagram"]["props"][1]["slot"])
        review=deepcopy(self.bad);review["findings"][0].update(sceneId=self.movie["scenes"][0]["id"],frame=15,severity="minor")
        judge=lambda c,r,p,s,images,check:check(deepcopy(response))
        with self.assertRaisesRegex(ValueError,"Additional properties.*lead"):
            repair(self.job,self.settings,review,[],judge)
        step=dict(script["diagram"]["steps"][0],view="balance")
        response=dict(artwork=[],edits={"step-1":None},demonstrations={"step-1":step})
        with self.assertRaisesRegex(ValueError,"balance"):
            repair(self.job,self.settings,self.bad,[],judge)

    def test_scene_repair_preserves_reviewed_art_briefs_unless_redraw_is_explicit(self):
        old=read(self.job/"direction.json");prop=next(r for r in old["resources"] if r["kind"]=="prop")
        prop["subject"]="Latest reviewed before and after object";write(self.job/"direction.json",old)
        note=dict(self.notes["instructions"][1],title="Inspect this result")
        response=dict(artwork=[],edits={note["id"]:note},demonstrations={note["id"]:None})
        def judge(c,r,p,s,images,check):
            self.assertIn("language=pseudocode",p)
            self.assertIn('"assetCapabilities"',p)
            return check(deepcopy(response))
        direction,_=repair(self.job,self.settings,self.bad,[],judge)
        saved=next(r for r in direction["resources"] if r["slot"]==prop["slot"])
        self.assertEqual(saved,prop)
        response["artwork"]=[dict(slot=prop["slot"],subject="Explicitly revised shape",style=prop["style"],tags=prop["tags"])]
        direction,_=repair(self.job,self.settings,self.bad,[],judge)
        saved=next(r for r in direction["resources"] if r["slot"]==prop["slot"])
        self.assertEqual(saved["subject"],"Explicitly revised shape")

    def test_end_card_heading_is_repairable_without_changing_download_sentence(self):
        from critic import assess
        end=self.movie["scenes"][-1]
        note=dict(self.notes["instructions"][-1],title="Learn the next skill")
        response=dict(artwork=[],edits={end["id"]:note})
        review=deepcopy(self.bad);review["findings"][0].update(sceneId=end["id"],frame=self.index[-1]["frames"][0],
            patch=dict(field="title",value=note["title"]))
        assess(review,self.index)
        judge=lambda c,r,p,s,images,check:check(deepcopy(response))
        _,movie=repair(self.job,self.settings,review,[],judge)
        self.assertEqual(movie["scenes"][-1]["title"],note["title"])
        self.assertEqual(movie["scenes"][-1]["line"],end["line"])

    def test_film_critic_receives_configured_app_and_exported_link(self):
        from critic import review_export
        params=read(self.job/"request.json");params["app"]=dict(name="Owner app",storeUrl="https://play.google.com/store/apps/details?id=org.example.app")
        write(self.job/"request.json",params)
        write(self.job/"sources.json",dict(claims=read(self.job/"writing.json")["claims"]))
        write(self.job/"frames.json",{})
        (self.job/"post.txt").write_text(params["app"]["storeUrl"])
        (self.job/"video.mp4").write_bytes(b"encoded fixture")
        def judge(c,r,p,s,images,check):
            import json
            data=json.loads(p.splitlines()[-1])
            self.assertEqual(data["approvedApp"],params["app"])
            self.assertTrue(data["storeLinkInPost"])
            self.assertNotIn("secret",data)
            return check(deepcopy(self.good))
        with patch("critic.contact_sheets",return_value=[]):review_export(self.job,self.settings,judge)

    def test_future_correction_uses_default_logo_without_changing_original(self):
        image=BytesIO()
        Image.new("RGBA",(120,80),"#173D35").save(image,format="PNG")
        save_logo(self.settings.data,image.getvalue())
        (self.job/"video.mp4").write_bytes(b"ORIGINAL")
        write(self.job/"verification.json",{})
        write(self.job/"review.json",dict(videoHash=sha256(b"ORIGINAL").hexdigest(),assessment=self.bad))
        status(self.job,"draft","Visual finding")
        corrected=queue_correction(self.settings,self.job.name)
        self.assertIsNone(current_logo(self.job))
        self.assertIsNotNone(current_logo(corrected))
        verify_source(self.settings,corrected)

    def test_verified_correction_is_promoted_and_old_media_is_retired(self):
        self.check_final_correction(True)

    def test_second_export_is_final_even_when_review_notes_remain(self):
        self.check_final_correction(False)

    def check_final_correction(self,passed):
        self.login()
        original=b"ORIGINAL verified film"
        accepted=b"CORRECTED verified film"
        (self.job/"video.mp4").write_bytes(original)
        write(self.job/"verification.json",dict(ok=True))
        write(self.job/"review.json",dict(videoHash=sha256(original).hexdigest(),assessment=self.bad))
        status(self.job,"draft","Visual finding")
        corrected=queue_correction(self.settings,self.job.name)
        for name in ("scenes.json","previews.json","hook.png","diagnosis.png","result.png"):
            shutil.copyfile(self.job/name,corrected/name)
        (corrected/"assets").mkdir()
        (corrected/"video.mp4").write_bytes(accepted)
        for name in ("recording_script.md","captions.srt","sources.json","post.txt"):
            (corrected/name).write_text(name)
        write(corrected/"verification.json",dict(ok=True))
        assessment=self.good if passed else self.bad
        write(corrected/"review.json",dict(videoHash=sha256(accepted).hexdigest(),assessment=assessment))
        write(corrected/"visual-verdict.json",dict(digest=render_fingerprint(corrected,self.settings),passed=passed,
                                                   assessment=assessment,rounds=1))
        write(corrected/"stills-approval.json",dict(digest=render_fingerprint(corrected,self.settings)))
        status(corrected,"draft","Still a draft")
        self.assertFalse(promote_ready(self.settings,corrected))
        with self.client.get("/v3/jobs/"+self.job.name+"/video.mp4",base_url=self.base) as response:
            self.assertEqual(response.data,original)
        status(corrected,"ready" if passed else "draft","Accepted" if passed else "Review notes")
        reconcile(self.settings)
        self.assertEqual(read(corrected/"state.json")["stage"],"ready" if passed else "complete")
        self.assertFalse(promote_ready(self.settings,corrected))
        self.assertEqual(promoted_edition(self.settings,self.job.name),corrected)
        self.assertFalse((self.job/"video.mp4").exists())
        self.assertFalse((self.job/"hook.png").exists())
        self.assertTrue((self.job/"writing.json").exists())
        self.assertTrue((self.job/"review.json").exists())
        verify_source(self.settings,corrected)
        url="/v3/jobs/"+self.job.name
        with self.client.get(url+"/video.mp4",base_url=self.base) as response:
            self.assertEqual(response.data,accepted)
        self.assertEqual(self.client.get(url+"/video.mp4?edition=original",base_url=self.base).status_code,404)
        self.assertIn("Accepted correction" if passed else "Final correction · review notes",self.client.get(url,base_url=self.base).text)
        self.assertIn("Earlier edition retired",self.client.get(url+"?edition=original",base_url=self.base).text)
        self.assertIn("Play accepted correction" if passed else "Play final · review notes",self.client.get("/v3/videos",base_url=self.base).text)
        self.assertEqual(queue_reviewed_drafts(self.settings,{self.job.name}),0)
        self.assertEqual(list(pending_editions(self.settings)),[])
        (self.job/"video.mp4").write_bytes(original)  # Interrupted cleanup can be retried.
        reconcile(self.settings)
        self.assertFalse((self.job/"video.mp4").exists())
        with self.client.get(url+"/video.mp4",base_url=self.base) as response:
            self.assertEqual(response.data,accepted)
        (corrected/"video.mp4").write_bytes(b"DAMAGED")
        self.assertEqual(self.client.get(url+"/video.mp4",base_url=self.base).status_code,409)
        self.assertEqual(self.client.get(url+"/video.mp4?edition=corrected",base_url=self.base).status_code,409)
        self.assertIn("Accepted correction needs an integrity check",
                      self.client.get("/v3/videos",base_url=self.base).text)
