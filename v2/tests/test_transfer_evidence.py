"""Exercise new and legacy native bindings on isolated synthetic directing and repair calls."""
import unittest

from evidence import index_for
from jobs import write
from outcomes import check, transfer_cue
from quality import inspect_plan
from screening import readings
import test_waiting_line
from visual_review import repair


class Transfers(unittest.TestCase):
    def setUp(self):
        base=self.base=test_waiting_line.WaitingLine()
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.step=base.row
        self.step.update(view="auto",change="transfer",sourceLabel="Sender",targetLabel="Receiver",
                         outcome="Signal delivered")
        base.line(["A signal travels", "to the receiver."])
        base.note["intent"]["step-1"].update(initial="Ready",action="Send",result="Delivered",
                                             evidence="A signal reaches the receiver.")
        base.note["observations"]={"step-1":dict(kind="handoff")}
        self.note=base.note["instructions"][1]
        self.note["move"].update(preset="focus_zoom",target="source")

    def save(self,direction,movie):
        for name,value in (("direction",direction),("scenes",movie),("writing",self.base.script),
                           ("placements",direction["placements"]),("approval",{"hook":0})):
            write(self.base.job/(name+".json"),value)

    def test_new_handoff_needs_travel_and_two_distinct_native_slots(self):
        for layout,change in (("bench","inspect"),("detail","transfer"),("lesson","reject")):
            self.note["layout"]=layout
            self.step["change"]=change
            with self.subTest(layout=layout),self.assertRaisesRegex(ValueError,"handoff requires packet travel"):
                self.base.direct()
        self.note["layout"]="bench"
        target=self.step["target"]
        self.step["target"]=self.step["source"]
        with self.assertRaisesRegex(ValueError,"distinct handoff endpoints"):
            self.base.direct()
        self.step["target"]=target
        self.base.note["diagram"]["scene"]="step-1"
        with self.assertRaisesRegex(ValueError,"without a schematic"):
            self.base.direct()

    def test_travel_forces_build_and_holds_the_result(self):
        for change,layout,verdict in (("transfer","bench","reaches"),("recover","compare","reaches"),
                                      ("reject","handoff","stops"),("overload","bench","stops")):
            with self.subTest(change=change):
                self.step["change"]=change
                self.note["layout"]=layout
                direction,movie=self.base.direct()
                scene=movie["scenes"][1]
                self.assertEqual(scene["move"]["preset"],"build")
                placements=direction["placements"]
                cue=transfer_cue(scene,self.step,placements)
                self.assertTrue(cue["packetTravel"].startswith(verdict))
                self.assertEqual(cue["cue"],"multiple packets" if change=="overload" else "one packet")
                scene["move"]["preset"]="focus_zoom"
                with self.assertRaisesRegex(ValueError,"build"):
                    check(scene,1,placements,"",proposal=True)
                scene["move"]["preset"]="build"
                scene["events"][2]["offset"]=scene["duration"]-12
                with self.assertRaisesRegex(ValueError,"leave time"):
                    check(scene,1,placements,"",proposal=True)

    def test_review_reports_real_cue_and_order_even_for_old_handoff_bindings(self):
        self.step.update(change="inspect",outcome="Still waiting")
        self.base.line(["The sender is", "still waiting."])
        self.base.note["intent"]["step-1"].update(initial="Waiting",action="Look at both ends",
                                                 result="Unresolved",evidence="No delivery or failure.")
        self.base.note["observations"]["step-1"]={"kind":"static"}
        direction,movie=self.base.direct()
        placements=direction["placements"]
        self.assertEqual(inspect_plan(movie,placements),[])
        placements["observations"]["step-1"]={"kind":"handoff"}
        self.assertEqual(inspect_plan(movie,placements),[])
        self.save(direction,movie)
        row=readings(self.base.job,index_for(movie,placements))["rows"][1]
        self.assertEqual(row["camera"],"focus_zoom")
        self.assertEqual(row["movement"],dict(source=self.step["source"],target=self.step["target"],
                         change="inspect",cue="attention ring",packetTravel="none"))
        scene=movie["scenes"][1]
        scene["layout"]="lesson"
        self.step.update(change="recover",source=self.step["target"],target=self.step["source"])
        cue=transfer_cue(scene,self.step,placements)
        self.assertEqual(cue["cue"],"static arrow")
        self.assertEqual(cue["packetTravel"],"none")
        self.assertEqual(cue["source"],row["movement"]["target"])
        self.assertEqual(cue["target"],row["movement"]["source"])
        for view in ("queue","compare"):
            self.assertIsNone(transfer_cue(scene,self.step,dict(placements,views={"step-1":view})))

    def test_only_a_missing_schematic_uses_the_native_fallback_cue(self):
        direction,movie=self.base.direct()
        self.save(direction,movie)
        index=index_for(movie,direction["placements"])
        folder=self.base.job/"assets"/direction["placements"]["diagram"]["slot"]
        folder.mkdir(parents=True)
        write(folder/"asset.json",dict(kind="diagram",fallback=True))
        self.assertIn("movement",readings(self.base.job,index)["rows"][3])
        write(folder/"asset.json",dict(kind="diagram",fallback=False))
        write(folder/"animation.json",[dict(name="illustration",visible="both",dx=0,dy=0)])
        self.assertNotIn("movement",readings(self.base.job,index)["rows"][3])

    def test_repairs_enforce_travel_only_for_the_flagged_row(self):
        self.step.update(change="inspect")
        self.base.note["observations"]["step-1"]={"kind":"static"}
        direction,movie=self.base.direct()
        direction["placements"]["observations"]["step-1"]={"kind":"handoff"}
        self.save(direction,movie)
        def propose(sid,step,kind):
            def judge(config,role,prompt,schema,images,check):
                return check(dict(artwork=[],edits={sid:None},intent={sid:None},
                                  demonstrations={sid:step},observations={sid:dict(kind=kind)}))
            return repair(self.base.job,self.base.settings,dict(findings=[dict(sceneId=sid,severity="major")]),[],judge)
        with self.assertRaisesRegex(ValueError,"handoff requires packet travel"):
            propose("step-1",self.step,"handoff")
        _,fixed=propose("step-1",dict(self.step,change="reject"),"handoff")
        self.assertEqual(fixed["scenes"][1]["move"]["preset"],"build")
        other=dict(self.base.note["demonstrations"][1],outcome="Updated",change="inspect")
        revised,_=propose("step-2",other,"static")
        self.assertEqual(revised["shots"][1],direction["shots"][1])
        self.assertEqual(revised["demonstrations"][0],direction["demonstrations"][0])

    def test_review_identifies_only_active_pose_layers(self):
        slot=self.step["source"]
        self.step.update(target=slot,change="inspect")
        self.base.note["observations"]["step-1"]=dict(kind="subject",slot=slot,state="reverse")
        direction,movie=self.base.direct()
        self.save(direction,movie)
        asset=self.base.job/"assets"/slot
        asset.mkdir(parents=True)
        write(asset/"asset.json",dict(kind="prop"))
        write(asset/"animation.json",[dict(name=name,dx=dx,dy=0,visible=vis) for name,dx,vis in
              (("base",0,"both"),("slider",3,"both"),("open",0,"before"),("closed",0,"after"))])
        row=readings(self.base.job,index_for(movie,direction["placements"]))["rows"][1]
        self.assertNotIn("movement",row)
        self.assertEqual(row["changingLayers"],["slider","open","closed"])
