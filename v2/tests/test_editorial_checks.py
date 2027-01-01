from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from agent import AgentRejected
from config import ROOT
from citations import verify_sources
from editor import submit
from jobs import check_approval,read,write
from production import prepare_script
from script_check import (EditorialHold,check_resume,eligible,repair_source_bindings,repair_source_wording,review_script,verify_final)
from test_owner import mocked_chain
from test_phase1 import Workspace
from worker import process,recover


class FinalCopy(Workspace,TestCase):
    def setUp(self):
        super().setUp()
        self.job=submit(self.settings,dict(title="Which cup cools faster?",intent="create",nonce="c"*32))
        self.data,self.invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(self.job,self.settings,self.invoke)
        self.data["script reviewer"]=dict(decision="use",topicMatch=True,hook=0,changes=[],reason="Good")
        self.before=read(self.job/"writing.json")

    def test_curiosity_breaks_ties_only_among_clear_and_answered_questions(self):
        options=[dict(clear=False,curiosity=5),dict(clear=True,curiosity=4),dict(clear=True,curiosity=3)]
        self.assertEqual(eligible(options,dict(matches=[True,True,True])),[1])
        self.assertEqual(eligible(options,dict(matches=[True,False,True])),[2])
        self.assertFalse(eligible(options,dict(matches=[True,False,False])))

    def test_fragment_in_final_edit_cannot_become_a_checkpoint(self):
        write(self.job/"editorial-before-polish.json",self.before)
        last=self.before["beats"][-2]["id"]
        self.data["script reviewer"].update(decision="copy",changes=["Polish the ending"])
        self.data["final editor"]=dict(decision="approve",reason="Ready",direction="Show both cups",
                                     edits=[dict(id=last,line="The air cools it. Because of.",stress="air")])
        def fake(c,role,prompt,schema,check):
            if role=="blind audience reader" and "Because of." in prompt:
                return check(dict(self.data[role],complete=False,fragments=[dict(id=last,reason="Unfinished cause")]))
            return self.invoke(c,role,prompt,schema,check)
        for invoke in (fake,self.fail):
            with self.assertRaisesRegex(EditorialHold,"Incomplete line"):
                review_script(self.job,self.settings,invoke)
        self.assertFalse(recover(self.job,"restart"))
        self.assertEqual(read(self.job/"writing.json"),self.before)
        self.assertTrue((self.job/"final-proposal.json").is_file())
        for name in ("approval.json","final-editor.json","direction.json"):
            self.assertFalse((self.job/name).exists())

    def test_resuming_without_a_reading_checks_old_approved_words_before_direction(self):
        review_script(self.job,self.settings,self.invoke)
        h=check_approval(self.job,self.settings)
        check_resume(self.job,self.settings,h,self.fail)
        for path in self.job.glob("editorial-check-*.json"):
            path.unlink()
        for path in self.job.glob("topic-reading-*.json"):
            path.unlink()
        self.data["blind audience reader"].update(complete=False,fragments=[dict(id=self.before["beats"][-2]["id"],reason="Broken")])
        with self.assertRaisesRegex(EditorialHold,"Incomplete line"):
            check_resume(self.job,self.settings,h,self.invoke)
        with patch("worker.direct") as direct:
            process(self.job,self.settings)
            direct.assert_not_called()
        self.assertEqual(read(self.job/"state.json")["stage"],"rewrite")

    def test_owner_choice_is_preserved_and_existing_export_exempt(self):
        write(self.job/"approval.json",dict(reviewedBy="owner",hook=2))
        check_resume(self.job,self.settings,2,self.invoke)
        self.assertEqual(read(self.job/"approval.json")["hook"],2)
        write(self.job/"approval.json",dict(reviewedBy="independent-script-reviewer",hook=2))
        (self.job/"video.mp4").write_bytes(b"sealed")
        check_resume(self.job,self.settings,2,self.fail)
        self.assertEqual(read(self.job/"approval.json")["hook"],2)

    def test_exact_text_selection_and_version_are_required(self):
        a=verify_final(self.job,self.settings,self.before,0,self.invoke)
        b=verify_final(self.job,self.settings,self.before,1,self.invoke)
        changed=deepcopy(self.before)
        changed["beats"][-2].update(line="Check once.",stress="Check",groups=["Check once."])
        c=verify_final(self.job,self.settings,changed,1,self.invoke)
        with patch("script_check.CHECK_VERSION",99):
            d=verify_final(self.job,self.settings,changed,1,self.invoke)
        self.assertEqual(len({r["key"] for r in (a,b,c,d)}),4)
        self.assertTrue(all(r["passed"] for r in (a,b,c,d)))

    def test_missing_reference_spends_only_two_rewrites_and_survives_restart(self):
        self.data["source verifier"]["pages"][0].update(status="missing",note="HTTP 404",claims=[])
        materials=(read(self.job/"research.json"),read(self.job/"outline.json"),
                   self.before,read(self.job/"brief.json"))
        with patch("script_check.reframe_script",return_value=materials) as reframe:
            for _ in range(2):
                with self.assertRaisesRegex(EditorialHold,"source missing"):
                    review_script(self.job,self.settings,self.invoke)
            self.assertEqual(reframe.call_count,2)
        self.assertFalse((self.job/"approval.json").exists())
        self.assertEqual(read(self.job/"editorial-original.json"),self.before)
        self.assertEqual(read(self.job/"editorial-before-polish.json"),self.before)

    def test_unsupported_claim_gets_source_evidence_before_final_edit(self):
        self.data["source reader"]["claims"][0].update(supports=False,
            reason="The cited passage does not establish that relation")
        materials=(read(self.job/"research.json"),read(self.job/"outline.json"),
                   self.before,read(self.job/"brief.json"))
        with patch("script_check.reframe_script",return_value=materials) as reframe, \
             patch("script_check.repair_source_wording",return_value=None):
            with self.assertRaisesRegex(EditorialHold,"does not establish"):
                review_script(self.job,self.settings,self.invoke)
            self.assertEqual(reframe.call_count,2)
            for call in reframe.call_args_list:
                feedback=call.args[3]
                self.assertEqual(feedback["decision"],"repair")
                self.assertIn("sourceEvidence",feedback)
                self.assertEqual(feedback["sourceEvidence"]["pages"],
                                 self.data["source verifier"]["pages"])
        self.assertFalse((self.job/"approval.json").exists())

    def test_final_source_wording_repair_is_narrow_and_replayable(self):
        self.data["source reader"]["claims"][0].update(supports=False,
            reason="The exact spoken wording overstates the measured result")
        source=verify_sources(self.job,self.settings,self.before,0,self.invoke)
        verdict=dict(sourceReview=source["file"],issues=source["issues"])
        original=self.before["beats"][2]
        def fix(config,role,prompt,schema,check):
            self.assertEqual(role,"source wording editor")
            return check(dict(line="Examine the measured result.",concise="Examine the measured result.",stress="measured"))
        path,corrected=repair_source_wording(self.job,self.settings,self.before,0,verdict,fix)
        self.assertEqual(corrected["beats"][2]["line"],"Examine the measured result.")
        self.assertEqual(corrected["beats"][:2],self.before["beats"][:2])
        self.assertEqual(corrected["beats"][3:],self.before["beats"][3:])
        self.assertTrue(path.is_file())
        self.assertEqual(repair_source_wording(self.job,self.settings,self.before,0,verdict,self.fail)[1],corrected)
        self.assertIsNone(repair_source_wording(self.job,self.settings,self.before,0,
            dict(verdict,issues=["An unrelated topic problem"]),self.fail))
        path.unlink()
        def reject(*args,**kwargs):
            raise AgentRejected("source wording editor",2,"Invalid response")
        self.assertIsNone(repair_source_wording(self.job,self.settings,self.before,0,verdict,reject))
        self.assertIsNone(repair_source_wording(self.job,self.settings,self.before,0,verdict,self.fail))
        path.unlink()
        def wrapped(*args,**kwargs):
            raise AgentRejected("source wording editor",2,"Wrong wrapper",
                dict(edits=[dict(id=original["id"],line="Examine the measured result.",stress="measured")]))
        self.assertEqual(repair_source_wording(self.job,self.settings,self.before,0,verdict,wrapped)[1],corrected)

    def test_source_repair_saves_each_disputed_sentence_separately(self):
        self.data["source reader"]["wordingIssues"]=[
            "step-2 — State only the measured target", "step-3 — State the supported result"]
        source=verify_sources(self.job,self.settings,self.before,0,self.invoke)
        verdict=dict(sourceReview=source["file"],issues=source["issues"])
        calls=[]
        def fix(config,role,prompt,schema,check):
            calls.append(role)
            if '"id": "step-2"' in prompt:
                self.assertNotIn("step-3 —",prompt)
                return check(dict(line="Examine the measured target.",concise="Examine the measured target.",stress="target"))
            self.assertNotIn("step-2 —",prompt)
            return check(dict(line="Check the supported result.",concise="Check the supported result.",stress="supported"))
        _,corrected=repair_source_wording(self.job,self.settings,self.before,0,verdict,fix)
        self.assertEqual(calls,["source wording editor"]*2)
        self.assertEqual(corrected["beats"][2]["line"],"Examine the measured target.")
        self.assertEqual(corrected["beats"][3]["line"],"Check the supported result.")
        self.assertEqual(repair_source_wording(self.job,self.settings,self.before,0,verdict,self.fail)[1],corrected)

    def test_source_repair_keeps_valid_short_copy_when_a_later_edit_is_rejected(self):
        self.data["source reader"]["wordingIssues"]=[
            "step-2 — Narrow the result", "step-3 — Qualify the result"]
        source=verify_sources(self.job,self.settings,self.before,0,self.invoke)
        verdict=dict(sourceReview=source["file"],issues=source["issues"])
        def fix(config,role,prompt,schema,check):
            if '"id": "step-2"' in prompt:
                return check(dict(line="This proposed sentence deliberately has far too many words "
                    "and keeps adding extra explanation beyond its allowed reading window.",
                    concise="Examine the measured target.",stress="target"))
            raise AgentRejected(role,2,"The other sentence exceeded its word budget")
        _,corrected=repair_source_wording(self.job,self.settings,self.before,0,verdict,fix)
        self.assertEqual(corrected["beats"][2]["line"],"Examine the measured target.")
        self.assertEqual(corrected["beats"][3],self.before["beats"][3])
        self.assertEqual(repair_source_wording(self.job,self.settings,self.before,0,verdict,self.fail)[1],corrected)
        self.assertFalse((self.job/"approval.json").exists())

    def test_stale_binding_repair_only_removes_existing_citations_and_locks_words(self):
        source=verify_sources(self.job,self.settings,self.before,0,self.invoke)
        script=deepcopy(self.before)
        script["claims"].append(dict(script["claims"][0],id="extra"))
        script["beats"][2]["claimIds"].append("extra")
        record=read(self.job/source["file"])
        record["review"]["claims"].append(dict(id="extra",supports=False,causality=True,
            reason="The cited page does not support this use"))
        write(self.job/source["file"],record)
        verdict=dict(sourceReview=source["file"],issues=["extra: The cited page does not support this use"])
        def fix(config,role,prompt,schema,check):
            self.assertEqual(role,"source binding editor")
            ident=script["beats"][2]["id"]
            with self.assertRaises(ValueError):
                check(dict(bindings=[dict(id=ident,claimIds=["unknown"])]))
            with self.assertRaises(ValueError):
                check(dict(bindings=[dict(id=ident,claimIds=[])]))
            return check(dict(bindings=[dict(id=ident,claimIds=script["beats"][2]["claimIds"][:1])]))
        _,corrected=repair_source_bindings(self.job,self.settings,script,verdict,fix)
        self.assertEqual(corrected["claims"],script["claims"])
        self.assertEqual([b["line"] for b in corrected["beats"]],[b["line"] for b in script["beats"]])
        self.assertEqual(corrected["beats"][2]["claimIds"],script["beats"][2]["claimIds"][:1])
        self.assertEqual(repair_source_bindings(self.job,self.settings,script,verdict,self.fail)[1],corrected)
        record["review"]["wordingIssues"]=["The fact itself is unsupported"]
        write(self.job/source["file"],record)
        self.assertIsNone(repair_source_bindings(self.job,self.settings,script,verdict,self.fail))

    def test_final_source_wording_repair_must_pass_the_full_review(self):
        self.data["source reader"]["claims"][0].update(supports=False,
            reason="The wording claims an actual result instead of a target")
        materials=(read(self.job/"research.json"),read(self.job/"outline.json"),
                   self.before,read(self.job/"brief.json"))
        edits=[]
        def invoke(config,role,prompt,schema,check):
            if role=="source wording editor":
                edits.append(role)
                if "step-3" in prompt and "step-2" not in prompt:
                    return check(dict(line="Check the supported result.",concise="Check the supported result.",stress="supported"))
                return check(dict(line="Examine the measured target.",concise="Examine the measured target.",stress="target"))
            if role=="source reader" and "Examine the measured target." in prompt:
                answer=deepcopy(self.data[role])
                answer["claims"][0].update(supports=True,reason="The revised target wording matches")
                if "Check the supported result." not in prompt:
                    answer["wordingIssues"]=["step-3 — Clarify the supported result"]
                return check(answer)
            return self.invoke(config,role,prompt,schema,check)
        with patch("script_check.reframe_script",return_value=materials):
            review_script(self.job,self.settings,invoke)
        self.assertEqual(read(self.job/"state.json")["stage"],"queued")
        self.assertEqual(read(self.job/"writing.json")["beats"][2]["line"],"Examine the measured target.")
        self.assertEqual(read(self.job/"writing.json")["beats"][3]["line"],"Check the supported result.")
        self.assertEqual(len(edits),2)
        self.assertEqual(check_approval(self.job,self.settings),0)

    def test_first_rejected_edit_can_use_remaining_copy_pass(self):
        calls=[]
        def fake(c,role,prompt,schema,check):
            if role=="blind audience reader" and "Air moves." not in prompt:
                return check(dict(self.data[role],complete=False,
                             fragments=[dict(id=self.before["beats"][-2]["id"],reason="Clipped")]))
            if role=="copy editor":
                calls.append(role)
                words=[b["line"] for b in self.before["beats"][1:-1]]
                words[-1]="Air moves."
                return check(dict(lines=words,concise=words))
            return self.invoke(c,role,prompt,schema,check)
        review_script(self.job,self.settings,fake)
        self.assertEqual(calls,["copy editor"])
        self.assertEqual(read(self.job/"writing.json")["beats"][-2]["line"],"Air moves.")
        self.assertEqual(check_approval(self.job,self.settings),0)

    def test_copy_cannot_skip_the_stronger_eligible_opening(self):
        def impressions(*args):
            return [dict(clear=True,curiosity=i,subject="An example",question="Why?") for i in (2,5,3)]
        with patch("script_check.read_openings",side_effect=impressions):
            result=verify_final(self.job,self.settings,self.before,0,self.invoke)
            self.assertFalse(result["passed"])
            self.assertTrue(verify_final(self.job,self.settings,self.before,1,self.invoke)["passed"])
            self.data["script reviewer"].update(decision="copy",changes=["Improve takeaway."])
            write(self.job/"editorial-before-polish.json",self.before)
            with self.assertRaisesRegex(ValueError,"eligible indices"):
                review_script(self.job,self.settings,self.invoke)

    def test_no_clear_on_topic_opening_is_a_topic_failure(self):
        openings=[dict(clear=True,curiosity=5,reason="",unfamiliar=[]),
                  dict(clear=False,curiosity=2,reason="Unexplained term",unfamiliar=["term"]),
                  dict(clear=True,curiosity=3,reason="",unfamiliar=[])]
        scope=dict(matches=[False,True,False],reasons=["Off topic","On topic","Off topic"])
        with patch("script_check.read_openings",return_value=openings), \
             patch("script_check.compare_scope",return_value=scope):
            verdict=verify_final(self.job,self.settings,self.before,1,self.invoke)
        self.assertFalse(verdict["passed"])
        self.assertIn("No clear opening answers the owner's topic at the same scope.",verdict["issues"])
        path=self.job/("editorial-check-"+verdict["key"][:20]+".json")
        old=read(path)
        old.pop("failureCacheRev")
        write(path,old)
        self.assertTrue(verify_final(self.job,self.settings,self.before,1,self.invoke)["passed"])

    def test_spoken_review_label_never_passes_final_verification(self):
        marked=deepcopy(self.before)
        beat=marked["beats"][2]
        beat["line"]=beat["id"]+" — Examine the result."
        beat["groups"]=[beat["id"]+" — Examine","the result."]
        beat["stress"]="result"
        from writer import normalize
        with self.assertRaisesRegex(ValueError,"editorial label"):
            normalize(marked,marked["beats"][-1]["line"])
        verdict=verify_final(self.job,self.settings,marked,0,self.invoke)
        self.assertFalse(verdict["passed"])
        self.assertIn("Spoken line "+beat["id"]+" includes an editorial label.",verdict["issues"])

    def test_final_edit_can_select_an_existing_clear_on_topic_opening(self):
        write(self.job/"editorial-before-polish.json",self.before)
        self.data["script reviewer"].update(decision="copy",hook=1,changes=["Clarify the result"])
        beat=self.before["beats"][-2]
        self.data["final editor"]=dict(decision="approve",reason="Clear",direction="Compare",
            edits=[dict(id=beat["id"],line="Compare the measured results.",stress="measured")])
        def impressions(job,config,request,script,invoke):
            after=script["beats"][-2]["line"]=="Compare the measured results."
            return [dict(clear=True,curiosity=2,subject="Example",question="What?",reason="",unfamiliar=[]),
                    dict(clear=not after,curiosity=5,subject="Example",question="How?",
                         reason="Needs context" if after else "",unfamiliar=[]),
                    dict(clear=True,curiosity=4,subject="Example",question="Why?",reason="",unfamiliar=[])]
        with patch("script_check.read_openings",side_effect=impressions):
            review_script(self.job,self.settings,self.invoke)
        self.assertEqual(check_approval(self.job,self.settings),2)
        self.assertEqual(read(self.job/"writing.json")["beats"][-2]["line"],"Compare the measured results.")

    def test_interrupted_copy_is_committed_before_further_review(self):
        self.data["script reviewer"].update(decision="copy",changes=["Finish the thought."])
        lines=[b["line"] for b in self.before["beats"][1:-1]]
        self.data["copy editor"]=dict(lines=lines[:-1]+["Air moves."],concise=lines)
        def interrupt_after_write(path,value):
            write(path,value)
            if path.name=="writing.json":
                raise InterruptedError()
        with patch("script_check.write",side_effect=interrupt_after_write),self.assertRaises(InterruptedError):
            review_script(self.job,self.settings,self.invoke)
        self.assertFalse((self.job/"editorial-original.json").exists())
        self.data["script reviewer"].update(decision="use",changes=[])
        review_script(self.job,self.settings,self.invoke)
        self.assertEqual(read(self.job/"editorial-original.json"),self.before)
        self.assertEqual(read(self.job/"writing.json")["beats"][-2]["line"],"Air moves.")

    def test_verified_final_handoff_resumes_each_write_without_new_verdict(self):
        write(self.job/"editorial-before-polish.json",self.before)
        self.data["script reviewer"].update(decision="copy",hook=2,changes=["Rephrase the conclusion."])
        self.data["final editor"]=dict(decision="approve",reason="Fixed",direction="Demo",
                edits=[dict(id=self.before["beats"][-2]["id"],line="Check again.",stress="Check")])
        for name in ("editorial-commit","final-editor","before-final-editor","writing","selection","approval"):
            def interrupt_after_write(path,value):
                write(path,value)
                if path.name==name+".json":
                    raise InterruptedError()
            invoke=self.invoke if name=="editorial-commit" else self.fail
            with self.subTest(name=name),patch("script_check.write",side_effect=interrupt_after_write),self.assertRaises(InterruptedError):
                review_script(self.job,self.settings,invoke)
            self.assertEqual(read(self.job/"state.json")["stage"],"script_check")
        review_script(self.job,self.settings,self.fail)
        self.assertEqual(check_approval(self.job,self.settings),2)
        self.assertEqual(read(self.job/"writing.json")["beats"][-2]["line"],"Check again.")
        self.assertEqual(read(self.job/"before-final-editor.json"),self.before)
        self.assertEqual(read(self.job/"state.json")["stage"],"queued")

    def test_owner_edits_preserve_selection_but_cannot_hide_a_missing_source(self):
        write(self.job/"approval.json",dict(reviewedBy="owner",hook=2))
        self.data["source verifier"]["pages"][0].update(status="missing",note="HTTP 410",claims=[])
        with self.assertRaisesRegex(EditorialHold,"source missing"):
            check_resume(self.job,self.settings,2,self.invoke)
        self.assertEqual(read(self.job/"approval.json")["hook"],2)
        self.assertEqual(read(self.job/"writing.json"),self.before)

    def test_recheck_when_sources_disappear_from_a_passing_checkpoint(self):
        result=verify_final(self.job,self.settings,self.before,0,self.invoke)
        self.assertTrue(result["passed"])
        (self.job/result["sourceReview"]).unlink()
        self.data["source reader"]["wordingIssues"]=["The cause was reversed"]
        rejected=verify_final(self.job,self.settings,self.before,0,self.invoke)
        self.assertFalse(rejected["passed"])
        self.assertIn("The cause was reversed",rejected["issues"])
