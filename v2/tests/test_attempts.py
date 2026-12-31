"""Exercise the entire repair loop with real pins, rendered sample images and controlled critic results."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from PIL import Image
import test_visual_review as baseline
from visual_review import review_before_encode,preview_sheets
from jobs import read,write,render_fingerprint
from repair_history import snapshot
from critic import DIMENSIONS
from comparison import eligible
from contracts import validate,obj,text


class Attempts(unittest.TestCase):
    def setUp(self):
        base=baseline.VisualReview()
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.config,self.job=base.settings,base.job
        self.bad,self.good=base.screened,base.good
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
