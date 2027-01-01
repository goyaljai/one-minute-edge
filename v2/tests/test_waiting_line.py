"""Opt-in story behavior using only temporary, synthetic owner jobs."""
from copy import deepcopy
import unittest

from editor import submit
from evidence import events, index_for
from jobs import read, write
from production import prepare_script
from quality import inspect_plan
from screening import readings
from storyboard import direct_lesson
from test_owner import mocked_chain
from test_phase1 import Workspace
from visual_review import repair


class WaitingLine(Workspace, unittest.TestCase):
    def setUp(self):
        super().setUp()
        topic=dict(id=37,title="Why does the line grow?",required=["Arrivals","Waiting"],
                   reject="Waiting implies rejection",format="B",hook="Why is everyone waiting?")
        self.job=submit(self.settings,dict(title=topic["title"],intent="create",nonce="d"*32))
        answers,self.invoke=mocked_chain(topic)
        prepare_script(self.job,self.settings,self.invoke)
        self.script=read(self.job/"writing.json")
        self.brief=read(self.job/"brief.json")
        self.note=answers["director"]
        self.note["intent"]={b["id"]:dict(subject="Item",concept=b["id"],initial="Clear",
            action="Watch",result="Visible",evidence="See the item",holdFrames=17,view="native",
            direction="none",tags=[]) for b in self.script["beats"]}
        self.note["performance"]=dict(scene="step-2",art=dict(subject="Point",style="Hold",tags=["lift","hand"]))
        self.note["diagram"]=dict(scene="step-3",art=dict(subject="Desk",style="Ink",tags=["draw","pairs"]))
        self.note["demonstrations"]=[dict(step,view="auto") for step in self.script["diagram"]["steps"]]
        self.row=self.note["demonstrations"][0]
        self.row.update(sourceLabel="Parcels",targetLabel="Packing desk",outcome="More parcels waiting",
                        change="inspect",view="queue")
        self.note["intent"]["step-1"].update(initial="Empty line",action="More parcels arrive",
            result="A longer line",evidence="Earlier parcels wait while new ones arrive.")
        self.line(["Naye parcels aaye", "aur line badhti gayi."])
        for beat,note in zip(self.script["beats"],self.note["instructions"]):
            note["move"]["cue"]=beat["groups"][0]

    def line(self,groups):
        self.script["beats"][1].update(groups=groups,line=" ".join(groups),stress=groups[0].split()[0])
        self.note["instructions"][1]["move"]["cue"]=groups[0]

    def direct(self):
        return direct_lesson(self.brief,self.script,0,self.settings,self.invoke,commissions=True)

    def test_explicit_selection_preserves_recording_and_reaches_both_reviews(self):
        self.note["instructions"][1]["move"].update(preset="stamp",label="Blocked")
        direction,movie=self.direct()
        p=direction["placements"]
        self.assertEqual(p["views"],{"step-1":"queue"})
        self.assertNotIn("view",direction["demonstrations"][0])
        self.assertEqual(movie["scenes"][1]["move"]["preset"],"build")
        self.assertEqual(movie["scenes"][1]["move"]["label"],"")
        self.assertEqual(inspect_plan(movie,p),[])
        self.row["view"]="auto"
        _,baseline=self.direct()
        for scene,old in zip(movie["scenes"],baseline["scenes"],strict=True):
            for field in ("line","captions","events","duration","start"):
                self.assertEqual(scene[field],old[field])
        for key,data in (("scenes",movie),("placements",p),("writing",self.script)):
            write(self.job/(key+".json"),data)
        index=index_for(movie,p)
        row=readings(self.job,index)["rows"][1]
        self.assertEqual(row["mode"],"queue")
        self.assertEqual(row["patchFields"],["title"])
        self.assertEqual(row["displayText"]["demonstration.outcome"],self.row["outcome"])
        self.assertIn("growing line",row["relationship"])

    def test_words_or_old_changes_never_auto_select_a_queue(self):
        self.line(["More items arrive", "and the queue grows."])
        for change in ("transfer","reject","inspect","recover","contrast","overload"):
            with self.subTest(change=change):
                self.row.update(change=change,view="auto")
                if change=="contrast":
                    self.note["observations"]={}
                    self.note["observations"]["step-1"]=dict(kind="state",nearer="none",**{
                        side:dict(slot=self.row[field],condition=self.row[field+"Label"],
                                  reading=self.row[field+"Label"],state="before")
                        for side,field in (("left","source"),("right","target"))})
                else:
                    self.note.pop("observations",None)
                direction,movie=self.direct()
                self.assertNotIn("views",direction["placements"])
                scene=movie["scenes"][1]
                self.assertEqual(index_for(movie,direction["placements"])[1]["frames"],events(scene))
                self.assertEqual(scene["diagram"]["steps"][0]["change"],change)

    def test_no_verdict_shared_object_readout_or_competing_panel(self):
        for update in [dict(change=c) for c in ("reject","recover","transfer","overload","contrast")]+[
            dict(target=self.row["source"]),dict(targetLabel="Parcels"),dict(sourceLabel="9 parcels")]:
            before=self.row.copy()
            self.row.update(update)
            with self.subTest(update=update),self.assertRaisesRegex(ValueError,"queue"):
                self.direct()
            self.row.update(before)
        self.note["diagram"]["scene"]="step-1"
        with self.assertRaisesRegex(ValueError,"queue"):
            self.direct()
        self.note["diagram"]["scene"]="step-3"
        self.note["intent"]["step-1"]["view"]="breach"
        with self.assertRaisesRegex(ValueError,"queue"):
            self.direct()

    def test_hold_and_action_window_are_checked_on_repaired_plans(self):
        direction,movie=self.direct()
        p=direction["placements"]
        shot=movie["scenes"][1]
        before=deepcopy(shot["events"])
        shot["events"][2]["offset"]=shot["events"][1]["offset"]+17
        self.assertIn("insufficient time",str(inspect_plan(movie,p)))
        shot["events"]=before
        p["requirements"][shot["id"]]["holdFrames"]=shot["duration"]-before[2]["offset"]+1
        self.assertIn("insufficient time",str(inspect_plan(movie,p)))

    def test_only_a_flagged_step_can_acquire_the_new_view(self):
        candidate=deepcopy(self.note["demonstrations"])
        self.row.update(view="auto",change="overload")
        original,movie=self.direct()
        for key,data in (("scenes",movie),("direction",original),("writing",self.script),("approval",{"hook":0})):
            write(self.job/(key+".json"),data)
        response=dict(artwork=[],edits={"step-2":None},intent={"step-2":None},
                      demonstrations={"step-1":candidate[0],"step-2":None},
                      observations={"step-2":{"kind":"static"}})
        def judge(c,r,p,s,images,check):
            return check(deepcopy(response))
        finding={"sceneId":"step-2","severity":"major"}
        review={"findings":[finding]}
        with self.assertRaisesRegex(ValueError,"Additional properties.*step-1"):
            repair(self.job,self.settings,review,[],judge)
        finding["sceneId"]="step-1"
        response=dict(artwork=[],edits={"step-1":None},intent={"step-1":None},
                      demonstrations={"step-1":candidate[0]},observations={"step-1":None})
        direction,revised=repair(self.job,self.settings,review,[],judge)
        self.assertEqual(direction["placements"]["views"],{"step-1":"queue"})
        self.assertFalse(inspect_plan(revised,direction["placements"]))
        self.assertEqual(movie["frames"],revised["frames"])
