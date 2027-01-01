"""A repair supplies only the scene IDs reported by the independent reviewer."""
from copy import deepcopy
import json
import unittest

from jobs import write
from repair_loop import stage
import test_waiting_line
from visual_review import repair


class RepairScope(unittest.TestCase):
    def setUp(self):
        base=self.base=test_waiting_line.WaitingLine()
        base.setUp()
        self.addCleanup(base.doCleanups)
        # The approved queue and detail views differ from the writer's first draft.
        base.note["demonstrations"][-1].update(view="detail",outcome="Approved result")
        self.old,self.movie=base.direct()
        self.job,self.settings=base.job,base.settings
        self.notes=base.note["instructions"]
        for name,item in (("scenes",self.movie),("direction",self.old),("writing",base.script),("approval",{"hook":0})):
            write(self.job/(name+".json"),item)

    def request(self,*ids):
        review=dict(findings=[dict(sceneId=sid,severity="major") for sid in ids])
        def capture(config,role,prompt,schema,images,check):
            return schema,json.loads(prompt.splitlines()[-1]),check
        return repair(self.job,self.settings,review,[],capture)

    def test_scoped_replacements_follow_ids_and_preserve_approved_values(self):
        schema,data,check=self.request("step-4","step-2","step-4")
        self.assertEqual(data["lockedScenes"],["step-0","step-1","step-3","step-5"])
        self.assertNotIn("lead",schema["properties"])
        for key in ("edits","demonstrations","observations","intent"):
            self.assertEqual(schema["properties"][key]["required"],["step-2","step-4"])
        steps=data["currentDemonstrations"]
        self.assertEqual(steps["step-1"]["view"],"queue")
        self.assertEqual(steps["step-4"]["outcome"],"Approved result")
        response=dict(artwork=[],edits={"step-4":None,"step-2":dict(self.notes[2],title="Observe the result")},
                      demonstrations={"step-4":dict(steps["step-4"],outcome="Revised result"),"step-2":None},
                      intent={"step-4":None,"step-2":None},
                      observations={"step-4":{"kind":"static"},"step-2":{"kind":"static"}})
        proposal,movie=check(response)
        self.assertEqual(proposal["placements"],self.old["placements"])
        self.assertEqual(proposal["demonstrations"][:-1],self.old["demonstrations"][:-1])
        self.assertEqual(proposal["demonstrations"][-1]["outcome"],"Revised result")
        self.assertEqual(movie["scenes"][2]["title"],"Observe the result")
        for i in (0,1,3,5):
            self.assertEqual(proposal["shots"][i],self.old["shots"][i])
        for key in ("edits","demonstrations","observations","intent"):
            bad=deepcopy(response)
            bad[key]["step-3"]=None
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,"Additional properties.*step-3"):
                check(bad)
        response["edits"]["step-2"]["id"]="step-3"
        with self.assertRaisesRegex(ValueError,"exact scene id"):
            check(response)

    def test_changing_first_step_does_not_change_implicit_teaser_cover(self):
        row=self.old["demonstrations"][0]
        self.assertNotIn("cover",self.old["placements"])
        swapped=dict(row,view="queue",source=row["target"],target=row["source"])
        _,_,check=self.request("step-1")
        proposal,_=check(dict(artwork=[],edits={"step-1":None},demonstrations={"step-1":swapped},
                              observations={"step-1":None},intent={"step-1":None}))
        self.assertEqual(proposal["demonstrations"][0]["source"],row["target"])
        self.assertEqual(proposal["placements"]["cover"],row["source"])

    def test_shared_prop_redraw_preserves_every_existing_binding(self):
        _,data,check=self.request("step-2")
        slot=data["currentDemonstrations"]["step-2"]["source"]
        self.assertEqual(slot,data["currentDemonstrations"]["step-1"]["source"])
        prop=next(r for r in data["resources"] if r["slot"]==slot)
        redraw=dict(slot=slot,subject="Clearer shape",style=prop["style"],tags=prop["tags"])
        proposal,movie=check(dict(artwork=[redraw],edits={"step-2":None},demonstrations={"step-2":None},
                                  observations={"step-2":{"kind":"static"}},intent={"step-2":None}))
        self.assertEqual(movie,self.movie)
        self.assertEqual(proposal["placements"],self.old["placements"])
        self.assertEqual(next(r for r in proposal["resources"] if r["slot"]==slot)["subject"],"Clearer shape")

    def prior_subject(self,endpoint="source"):
        slot=self.old["demonstrations"][1][endpoint]
        self.base.note["observations"]={"step-2":dict(kind="subject",slot=slot,state="change")}
        self.old,self.movie=self.base.direct()
        write(self.job/"scenes.json",self.movie)
        write(self.job/"direction.json",self.old)
        return next(r for r in self.old["resources"] if r["slot"]==slot)

    def test_title_only_repair_preserves_legacy_and_current_prop_contracts(self):
        prop=self.prior_subject()
        response=dict(artwork=[],edits={"step-5":dict(self.notes[-1],title="Check this example")},
                      intent={"step-5":None})
        for state in ("current","legacy","legacy-identical"):
            with self.subTest(state=state):
                if state!="current":
                    prop.pop("poses",None)
                if state=="legacy-identical":
                    for key in ("intent","requirements"):
                        intent=self.old["placements"][key]["step-2"]
                        intent["result"]=intent["initial"]
                write(self.job/"direction.json",self.old)
                _,_,check=self.request("step-5")
                proposal,movie=check(response)
                self.assertEqual(proposal["resources"],self.old["resources"])
                stage(self.job,self.settings,proposal,movie,self.fail)

    def test_explicit_redraw_and_new_shared_use_recheck_the_whole_slot(self):
        prop=self.prior_subject()
        poses=prop.pop("poses")
        write(self.job/"direction.json",self.old)
        _,_,check=self.request("step-4")
        redraw={k:prop[k] for k in ("slot","style","tags")}
        response=dict(artwork=[dict(redraw,subject="Clearer shape")],edits={"step-4":None},
                      demonstrations={"step-4":None},observations={"step-4":{"kind":"static"}},
                      intent={"step-4":None})
        proposal,_=check(response)
        saved=next(r for r in proposal["resources"] if r["slot"]==prop["slot"])
        self.assertEqual(saved["poses"],poses)
        response["artwork"]=[]
        response["observations"]["step-4"]=dict(kind="subject",slot=prop["slot"],state="reverse")
        with self.assertRaisesRegex(ValueError,"consistent across scenes"):
            check(response)

    def test_current_pose_requirements_replace_old_ones_and_reach_artwork_review(self):
        old=self.prior_subject("target")
        slot=self.old["demonstrations"][1]["source"]
        new=[dict(before="Closed",after="Open",evidence="Lid lifted")]
        _,_,check=self.request("step-2")
        intent=dict(self.old["placements"]["intent"]["step-2"],initial="Closed",result="Open",evidence="Lid lifted")
        change=dict(kind="subject",slot=slot,state="change")
        response=dict(artwork=[],edits={"step-2":None},demonstrations={"step-2":None},
                      intent={"step-2":intent},observations={"step-2":change})
        proposal,movie=check(response)
        requested={}
        def acquire(config,job,request,**kwargs):
            self.assertTrue(kwargs["repair"])
            slot=request["slot"]
            requested[slot]=request
            folder=job/"assets"/slot
            folder.mkdir(parents=True)
            write(folder/"asset.json",dict(fallback=False))
        stage(self.job,self.settings,proposal,movie,acquire)
        self.assertEqual(requested[slot]["poses"],new)
        self.assertNotIn("poses",requested[old["slot"]])
