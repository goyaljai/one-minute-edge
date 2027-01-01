"""Exercise the entire repair loop with real pins, rendered sample images and controlled critic results."""
from copy import deepcopy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from PIL import Image
from agent import AgentUnavailable, ask
from artwork import acquire
from queue_view import repair_summary
from repair_history import RepairDeferred
import test_visual_review as baseline
from visual_review import recover_interrupted_repair,review_before_encode,preview_sheets
from jobs import read,write,render_fingerprint,status,check_render_approval
from editor import scene_request,version
from worker import accept_preflight,work
from repair_history import snapshot
from critic import DIMENSIONS
from comparison import eligible
from contracts import validate,obj,text


class Interrupted(Exception):
    """Simulate a stopped worker without executing the normal rejection path."""


class Attempts(unittest.TestCase):
    def setUp(self):
        base=baseline.VisualReview()
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.owner=base
        self.config,self.job=base.settings,base.job
        self.bad,self.good=base.screened,base.screened_good
        self.folder=self.job/"visual-review"
        self.index=base.index
        self.calls=[]
        self.feedback=[]
        self.movie=base.movie
        self.original=render_fingerprint(self.job,self.config)
        self.n=0

    def invoke(self,config,role,prompt,schema,images,check):
        self.calls.append(role)
        return check(deepcopy(self.bad if len(self.calls)==1 else self.good))

    def propose(self,*args):
        self.feedback.append(args[-1])
        movie=deepcopy(self.movie)
        movie["scenes"][1]["title"]="Change "+str(len(self.feedback))
        direction=read(self.job/"direction.json")
        direction["shots"][1]["title"]=movie["scenes"][1]["title"]
        return direction,movie

    def paint(self,*args):
        self.n+=1
        frame=self.index[1]["frames"][1]
        Image.new("RGB",(108,192),"orange" if self.n==1 else "navy").save(self.job/"preflight"/f"{frame}.png")

    def run_checks(self,attempt,render,invoke=None):
        with patch("visual_review.repair",side_effect=attempt):
            return review_before_encode(self.job,self.config,render,lambda *args:None,invoke or self.invoke)

    def entry(self,n):
        return read(self.folder/f"attempt-{n}.json")

    def test_cli_errors_use_safe_categories_without_copying_input_or_diagnostics(self):
        token="must-never-be-saved"
        content=json.dumps({"type":"item.completed","message":"401 Unauthorized "+token})
        cases=[("model_not_found","configuration"),("rate_limit_exceeded","temporary"),
               ("stream disconnected","temporary"),("invalid_json_schema","schema"),("other","unknown")]
        for code,category in cases:
            error=json.dumps({"type":"turn.failed","error":{"code":code,"message":token}})
            result=SimpleNamespace(returncode=1,stdout=content+"\n"+error,stderr=token)
            with self.subTest(code=code),patch("agent.subprocess.run",return_value=result) as call:
                with self.assertRaises(AgentUnavailable) as raised:
                    ask(self.config,"visual repair director",token,{})
                self.assertEqual(raised.exception.category,category)
                self.assertNotIn(token,str(raised.exception))
                call.assert_called_once()
        from agent import failure_category
        details=json.dumps({"type":"error","message":"invalid_json_schema"})
        opaque=json.dumps({"type":"turn.failed","error":"HTTP 400"})
        self.assertEqual(failure_category(SimpleNamespace(stdout=details+"\n"+opaque)), "schema")
        self.assertEqual(failure_category(SimpleNamespace(stdout=opaque,stderr="invalid_json_schema")), "schema")
        with patch("agent.subprocess.run",side_effect=FileNotFoundError(token)):
            with self.assertRaises(AgentUnavailable) as raised:
                ask(self.config,"visual repair director",token,{})
            self.assertEqual(raised.exception.category,"configuration")
            self.assertNotIn(token,str(raised.exception))

    def test_deferred_proposal_survives_restart_without_spending_second_request(self):
        self.owner_preview()
        requests=[]
        def propose(*args):
            requests.append(True)
            if len(requests)==1:
                raise AgentUnavailable("visual repair director","temporary")
            return self.propose(*args)
        with patch("visual_review.repair",side_effect=propose):
            work(self.config,once=True)
            first=self.entry(1)
            self.assertEqual(first["failure"],dict(stage="proposal",category="temporary"))
            state=read(self.job/"state.json")
            self.assertEqual(state["stage"],"visual_review")
            self.assertGreater(state["retryAfter"],state["updated"])
            self.assertEqual(state["retryAfter"],first["retryAfter"])
            work(self.config,once=True)
            # Simulate a crash before state.json got its retry deadline.
            status(self.job,"visual_review","Restart")
            work(self.config,once=True)
            self.assertEqual(len(requests),1)
            self.assertEqual(read(self.job/"state.json")["retryAfter"],first["retryAfter"])
            with patch("worker.time.time",return_value=first["retryAfter"]+1), \
                 patch("repair_history.time",return_value=first["retryAfter"]+1):
                work(self.config,once=True)
            self.assertEqual(len(requests),2)
            self.assertEqual(self.entry(2)["outcome"],"accepted")
            self.assertEqual(read(self.job/"state.json")["stage"],"scene_review")
            self.assertEqual(self.encodes,[])
            self.assertEqual(repair_summary(self.job,"scene_review")["kept"],"repair 2")
            scene_request(self.job,dict(intent="render",version=version(self.job)))
            work(self.config,once=True)
            self.assertEqual(len(requests),2)
            self.assertEqual(len(self.encodes),1)

    def test_unknown_failure_twice_keeps_original_and_shows_no_reviewer_rejections(self):
        failure=AgentUnavailable("visual repair director","unknown")
        with self.assertRaises(RepairDeferred):
            self.run_checks(failure,self.paint)
        with self.assertRaises(RepairDeferred):
            self.run_checks(failure,self.paint)
        self.assertFalse((self.folder/"attempt-2.json").exists())
        with patch("repair_history.time",return_value=self.entry(1)["retryAfter"]+1):
            result=self.run_checks(failure,self.paint)
        self.assertEqual(result,self.run_checks(self.propose,self.paint))
        self.assertFalse(read(self.job/"visual-verdict.json")["passed"])
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.n,0)
        self.assertEqual(self.entry(2)["retainedFingerprint"],self.original)
        # A pre-upgrade record contains a generic reason. Read it without migration.
        row=self.entry(1)
        row.pop("failure")
        row.update(outcome="proposal failed",reason="Codex visual repair director unavailable (exit 1). PRIVATE")
        write(self.folder/"attempt-1.json",row)
        status(self.job,"draft","Review")
        self.owner.login()
        page=self.owner.client.get("/v3/jobs/"+self.job.name,base_url=self.owner.base).text
        self.assertIn("2 requested · 0 previewed · 0 rejected after review",page)
        self.assertIn("Studio kept the original preview",page)
        self.assertEqual(page.count("proposal unavailable · cause unknown"),2)
        self.assertNotIn("PRIVATE",page)
        self.assertEqual(row,self.entry(1))

    def test_cached_review_includes_newly_measured_problems_on_both_sides(self):
        from repair_loop import evaluate,labeled
        write(self.job/"placements.json",dict(observations={s["id"]:dict(kind="static") for s in self.movie["scenes"][1:-1]}))
        pack=preview_sheets(self.job)
        with patch("screening.signals",return_value=dict(groups={},local={},observations=[],findings=[])):
            saved=evaluate(self.job,self.config,pack,self.invoke)
        first=self.folder/"round-0.json"
        raw=first.read_bytes()
        problem=dict(self.bad["findings"][0],category="binding",severity="major",patch=None)
        with patch("repair_loop.signals",return_value=dict(findings=[problem])):
            refreshed=labeled(evaluate(self.job,self.config,pack,self.invoke))
        self.assertEqual(len(self.calls),1)
        self.assertEqual(first.read_bytes(),raw)
        self.assertIn(problem,refreshed["findings"])
        self.assertTrue(eligible(refreshed,dict(findings=[problem]),labeled(saved)["findings"][0])[0])
        self.assertFalse(eligible(refreshed,dict(findings=[problem]),problem)[0])

    def test_invalid_schema_does_not_retry_or_imply_artwork_rejection(self):
        def rejected(*args):
            raise AgentUnavailable("visual repair director","schema")
        self.run_checks(rejected,self.paint)
        self.run_checks(rejected,self.paint)
        self.assertNotIn("retryAfter",self.entry(1))
        self.assertFalse((self.folder/"attempt-2.json").exists())
        summary=repair_summary(self.job,"draft")
        self.assertEqual((summary["previews"],summary["rejected"]),(0,0))
        self.assertIn("response format rejected",summary["steps"][0]["label"])

    def test_configuration_failure_in_blind_vote_rolls_back_without_a_second_call(self):
        with patch("repair_loop.blind",side_effect=AgentUnavailable("blind visual comparison","configuration")) as vote:
            self.run_checks(self.propose,self.paint)
            self.run_checks(self.propose,self.paint)
        vote.assert_called_once()
        self.assertEqual(self.n,1)
        self.assertFalse((self.folder/"attempt-2.json").exists())
        self.assertEqual(self.entry(1)["failure"],dict(stage="comparison",category="configuration"))
        self.assertEqual(self.entry(1)["retainedFingerprint"],self.original)
        summary=repair_summary(self.job,"draft")
        self.assertEqual((summary["previews"],summary["rejected"]),(1,0))
        self.assertEqual(read(self.job/"scenes.json"),self.movie)

    def test_failed_replacement_service_does_not_spend_the_redraw_budget(self):
        request=read(self.job/"direction.json")["resources"][0]
        calls=[]
        def unavailable(*args,**kwargs):
            calls.append(1)
            raise AgentUnavailable("illustrator","configuration")
        with self.assertRaises(AgentUnavailable):
            acquire(self.config,self.job,{k:v for k,v in request.items() if k!="kind"},
                    invoke=unavailable,kind=request["kind"],repair=True)
        self.assertEqual(calls,[1])

    def owner_preview(self,*,paint=True):
        """Use the real preflight, approval, review and worker transitions with fixture frames."""
        job=self.job
        folder=job/"preflight"
        write(job/"request.json",dict(read(job/"request.json"),automatic=False))
        write(job/"approval.json",dict(read(job/"approval.json"),previewFirst=True))
        (job/"stills-approval.json").unlink()
        samples=read(folder/"layout.json")
        previews=[]
        gallery=[]
        for scene in self.movie["scenes"]:
            start=scene["start"]
            gallery.append(dict(frame=start,file=f"{start}.png"))
            for event in scene["events"]:
                samples.append(dict(frame=start+min(scene["duration"]-1,event["offset"]+14),count=1,issues=[]))
            if scene["preview"]:
                role=scene["preview"]
                previews.append(dict(frame=start,role=role,scene=scene["id"]))
                Image.new("RGB",(108,192),"ivory").save(folder/f"{role}.png")
        write(folder/"layout.json",samples)
        write(folder/"previews.json",previews)
        write(folder/"scenes.json",gallery)
        self.encodes=[]
        self.voting=[]
        def vote(c,role,prompt,schema,images,check):
            if role!="blind visual comparison":
                return self.invoke(c,role,prompt,schema,images,check)
            self.voting.append(read(job/"state.json")["stage"])
            side="B" if len(self.voting)%2 else "A"
            return check(dict(prefer=side,targetFixed=side,reason="Observed pair",newMajor=[]))
        def render(j,c,mode):
            if mode=="preflight":
                if paint:self.paint()
            else:
                self.assertEqual(mode,"video")
                check_render_approval(j,c)
                self.encodes.append(read(j/"stills-approval.json"))
                (j/"video.mp4").write_bytes(b"one draft")
        self.enterContext(patch("worker.run_renderer",side_effect=render))
        self.enterContext(patch("worker.check_previews"))  # Reduced-size fixture PNGs.
        self.enterContext(patch("visual_review.repair",side_effect=self.propose))
        self.enterContext(patch("worker.review_before_encode",side_effect=lambda *a:review_before_encode(*a,invoke=vote)))
        self.enterContext(patch("worker.check_mp4",return_value={}))
        self.enterContext(patch("worker.audit_movie",return_value={}))
        self.enterContext(patch("worker.recording_material",return_value={}))
        self.enterContext(patch("worker.review_export",return_value=self.good))
        self.enterContext(patch("publication.audit",return_value=dict(issues=[],ownerRequired=True)))
        status(job,"previewing","First previews")
        self.assertFalse(accept_preflight(job,self.config))
        self.original=render_fingerprint(job,self.config)
        self.first_request=dict(intent="render",version=version(job))
        scene_request(job,self.first_request)

    def test_repaired_owner_preview_needs_fresh_approval_then_encodes_once(self):
        self.owner_preview()
        work(self.config,once=True)
        self.assertEqual(self.entry(1)["outcome"],"accepted")
        self.assertEqual(read(self.job/"state.json")["stage"],"scene_review",read(self.job/"state.json"))
        self.assertNotIn("scene_review",self.voting)
        self.assertFalse((self.job/"stills-approval.json").exists())
        current=render_fingerprint(self.job,self.config)
        self.assertNotEqual(current,self.original)
        self.assertEqual(read(self.job/"scene-check.json")["digest"],current)
        self.assertEqual(read(self.job/"visual-verdict.json")["digest"],current)
        with self.assertRaisesRegex(ValueError,"another device"):
            scene_request(self.job,self.first_request)
        work(self.config,once=True)
        self.assertEqual(self.encodes,[])
        scene_request(self.job,dict(intent="render",version=version(self.job)))
        work(self.config,once=True)
        work(self.config,once=True)
        self.assertEqual(len(self.encodes),1,read(self.job/"state.json"))
        self.assertEqual(self.encodes[0]["digest"],current)
        self.assertEqual(self.encodes[0]["reviewedBy"],"owner")
        self.assertEqual(len(self.voting),2)
        self.assertEqual(read(self.job/"state.json")["stage"],"draft")

    def test_unchanged_owner_preview_retains_authorization(self):
        self.owner_preview(paint=False)
        work(self.config,once=True)
        self.assertEqual([self.entry(i)["outcome"] for i in (1,2)],["no change","no change"])
        self.assertEqual([r["digest"] for r in self.encodes],[self.original])

    def test_pending_repair_is_private_and_crash_before_votes_restores_owner_approval(self):
        self.owner_preview()
        self.owner.login()
        url="/v3/jobs/"+self.job.name
        with patch("repair_loop.blind",side_effect=Interrupted),self.assertRaises(Interrupted):
            work(self.config,once=True)
        self.assertEqual(self.entry(1)["outcome"],"in progress")
        self.assertEqual(read(self.job/"scene-check.json")["digest"],self.original)
        self.assertEqual(read(self.job/"stills-approval.json")["digest"],self.original)
        page=self.owner.client.get(url,base_url=self.owner.base).text
        self.assertNotIn("Render once",page)
        self.assertNotIn("/previews/",page)
        for path in ("/scenes/1.png","/hook.png","/previews/hook.webp"):
            self.assertEqual(self.owner.client.get(url+path,base_url=self.owner.base).status_code,404)
        with self.assertRaisesRegex(ValueError,"locked"):
            scene_request(self.job,dict(intent="render",version=version(self.job)))
        self.assertTrue(recover_interrupted_repair(self.job,self.config))
        self.assertEqual(self.entry(1)["outcome"],"preview rolled back")
        self.assertEqual(render_fingerprint(self.job,self.config),self.original)
        check_render_approval(self.job,self.config)
        self.assertEqual(self.encodes,[])

    def test_restart_after_votes_or_during_owner_handoff_keeps_the_winner_unapproved(self):
        self.owner_preview()
        def interrupted_write(path,data):
            if path.name=="visual-verdict.json":
                raise Interrupted
            write(path,data)
        with patch("repair_loop.write",side_effect=interrupted_write),self.assertRaises(Interrupted):
            work(self.config,once=True)
        retained=self.entry(1)["retainedFingerprint"]
        self.assertEqual(self.entry(1)["outcome"],"accepted")
        with patch("repair_history.status",side_effect=Interrupted),self.assertRaises(Interrupted):
            work(self.config,once=True)
        work(self.config,once=True)
        self.assertEqual(read(self.job/"state.json")["stage"],"scene_review")
        self.assertEqual(read(self.job/"scene-check.json")["digest"],retained)
        self.assertFalse((self.job/"stills-approval.json").exists())
        self.assertEqual(self.encodes,[])
        scene_request(self.job,dict(intent="render",version=version(self.job)))
        work(self.config,once=True)
        self.assertEqual([r["digest"] for r in self.encodes],[retained])
        self.assertEqual(len(self.voting),2)

    def test_bad_proposals_use_two_debits_and_keep_original_findings_after_restart(self):
        def bad(*args):
            self.feedback.append(args[-1])
            raise ValueError("copy.detail has 29 characters, maximum 25")
        a=self.run_checks(bad,self.paint)
        self.assertEqual(self.run_checks(bad,self.paint),a)
        self.assertEqual([self.entry(i)["outcome"] for i in (1,2)],["proposal failed"]*2)
        self.assertIn("maximum 25",self.feedback[1])
        self.assertEqual((self.n,len(self.feedback),len(self.calls)),(0,2,1))
        self.assertEqual(a["findings"][0]["observation"],"Result not visible")

    def test_failed_previews_record_exact_reason_restore_and_do_not_review_same_input(self):
        def reject(*args):
            self.paint()
            raise ValueError("Measured text over presenter at frame 112")
        self.run_checks(self.propose,reject)
        self.assertEqual(self.n,2)
        self.assertEqual(len(self.calls),1)
        self.assertIn("frame 112",self.feedback[1])
        for n in (1,2):
            row=self.entry(n)
            self.assertEqual(row["outcome"],"preview rolled back")
            self.assertEqual(row["baseline"],row["retained"])
            self.assertTrue(row["previewStarted"])
            self.assertEqual(row["retainedFingerprint"],self.original)
        self.assertEqual(read(self.job/"scenes.json"),self.movie)

    def test_identical_pixels_skip_and_deliver_reasons(self):
        self.run_checks(self.propose,lambda *args:None)
        self.assertEqual(self.entry(1)["outcome"],"no change")
        self.assertIn("Unchanged",self.feedback[1])
        self.assertEqual(len(self.calls),1)

    def test_tie_keeps_original_second_candidate_wins_only_in_both_orders(self):
        answers=iter(("B","tie","B","A"))
        def judge(c,role,prompt,schema,images,check):
            if role=="blind visual comparison":
                side=next(answers)
                return check(dict(prefer=side,targetFixed=side if side!="tie" else "both",
                                  reason="Observed pair",newMajor=[]))
            return self.invoke(c,role,prompt,schema,images,check)
        self.run_checks(self.propose,self.paint,judge)
        self.assertEqual(self.entry(1)["outcome"],"rejected as worse")
        self.assertIn("Tie",self.feedback[1])
        self.assertEqual(self.entry(2)["outcome"],"accepted")
        self.assertEqual(read(self.job/"scenes.json")["scenes"][1]["title"],"Change 2")
        summary=repair_summary(self.job,"draft")
        self.assertEqual((summary["previews"],summary["rejected"],summary["kept"]),(2,1,"repair 2"))
        self.assertEqual(len(self.calls),3)
        self.assertEqual(self.entry(2)["baseline"],self.entry(1)["retained"])

    def test_unrelated_new_major_prevents_vote(self):
        target=self.bad["findings"][0]
        other=dict(self.bad,findings=[dict(target,category="math")])
        self.assertFalse(eligible(self.bad,other,target)[0])
        self.assertFalse(eligible(self.bad,self.bad,target)[0])

    def test_missing_candidate_after_interruption_is_not_free(self):
        snapshot(self.job,1)
        write(self.folder/"attempt-1.json",dict(attempt=1,outcome="in progress"))
        write(self.job/"scenes.json",{})
        self.run_checks(self.propose,lambda *a:None)
        self.assertEqual(self.entry(1)["outcome"],"preview rolled back")
        self.assertEqual(len(self.feedback),1)
        self.assertIn("Interrupted",self.feedback[0])
        self.assertEqual(read(self.job/"scenes.json"),self.movie)

    def test_nullable_nested_validation_explains_exact_limit(self):
        with self.assertRaisesRegex(ValueError,"actor.text has 29 characters, maximum 25"):
            validate(obj(actor={"anyOf":[obj(text=text(25)),{"type":"null"}]}),
                     {"actor":{"text":"Roll, pitch, yaw aur throttle"}})

    def test_evidence_covers_approved_intermediate_frames(self):
        from jobs import sample_manifest
        n=self.index[1]["frames"][1]
        write(self.job/"preflight/evidence.json",[n])
        write(self.job/"evidence-index.json",sample_manifest(self.job))
        before=render_fingerprint(self.job,self.config)
        self.paint()
        with self.assertRaisesRegex(ValueError,"event previews changed"):
            render_fingerprint(self.job,self.config)
        write(self.job/"evidence-index.json",sample_manifest(self.job))
        self.assertNotEqual(before,render_fingerprint(self.job,self.config))
