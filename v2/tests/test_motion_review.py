import unittest
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from PIL import Image
from unittest.mock import patch
from review_controls import controls,DEFECT
from comparison import decide,blind,eligible
from mechanics import moves,local_failures,signals
from publication import blockers,file_hash
from jobs import write


class Evidence(unittest.TestCase):
    def test_known_visual_pair_opposite_orders_and_reversed_input(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/"tmp").mkdir()
            checks,bad,good=controls(folder)
            self.assertTrue(all(checks.values()),checks)
            config=SimpleNamespace(data=folder)
            calls=[]
            def measured(c,role,prompt,schema,images,check):
                # Read actual final photo in each anonymized sheet. The orange stock
                # is shorter after a successful press. Don't infer winners by position.
                heights=[]
                self.assertEqual([f.name for f in images],["A-01.jpg","B-01.jpg"])
                for path in images:
                    with Image.open(path) as im:
                        pixels=im.crop((720+180,640+276,720+181,640+396))
                        heights.append(sum(r>200 and 110<g<205 and b<145 for r,g,b in pixels.get_flattened_data()))
                self.assertGreater(abs(heights[0]-heights[1]),45)
                label="AB"[heights.index(min(heights))]
                calls.append(label)
                return check(dict(prefer=label,targetFixed=label,newMajor=[],reason="The stock visibly compresses."))
            votes=blind(config,bad,good,DEFECT,measured)
            self.assertEqual(calls,["B","A"])
            self.assertTrue(decide(votes)[0])
            self.assertFalse(decide(blind(config,good,bad,DEFECT,measured))[0])
            self.assertEqual(calls[-2:],["A","B"])
            for change in [dict(prefer="tie"),dict(prefer="A"),dict(targetFixed="both"),
                           dict(newMajor=[dict(side="B",reason="Collision")]),dict(protocol="legacy")]:
                self.assertFalse(decide([dict(votes[0],**change),votes[1]])[0])

    def test_missing_schematic_cannot_exempt_an_unbound_subject(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            scene=dict(id="change",start=30,duration=90,
                       events=[dict(action="act",offset=30),dict(action="result",offset=45)],diagram=dict(steps=[
                dict(source="one",target="two",change="inspect")]))
            write(job/"scenes.json",dict(scenes=[dict(id="intro",layout="open",start=0,duration=30),scene]))
            asset=job/"assets"/"drawing"/"asset.json"
            asset.parent.mkdir(parents=True)
            write(job/"layout.json",[dict(frame=f) for f in (60,75,90)])
            (job/"video.mp4").touch()
            index=[dict(sceneId="change",frames=[30,60,90])]
            placement=dict(diagram=dict(scene="change",slot="drawing"))
            def finding(**options):
                write(job/"placements.json",dict(placement,**options))
                return signals(job,index)["findings"]

            write(asset,dict(kind="diagram",fallback=True))
            for mode in ("auto","detail"):
                [issue]=finding(observations={},views={"change":mode})
                self.assertEqual((issue["sceneId"],issue["severity"],issue["category"],issue["frame"]),
                                 ("change","major","binding",60))
            self.assertFalse(finding())  # preserved review contract for archived plans
            self.assertFalse(finding(observations={},instruments={"change":{"kind":"meter"}}))
            self.assertFalse(finding(observations={"change":{"kind":"handoff"}}))
            write(asset,dict(kind="diagram",fallback=False))
            self.assertFalse(finding(observations={}))

    def test_local_rotation_cannot_be_inferred_from_parent_or_zoom(self):
        a=dict(matrix=[1,0,0,1,0,0],camera=0)
        b=dict(matrix=[1.8,0,0,1.8,100,20],camera=40)
        self.assertFalse(moves([a,b],"rotate"))
        self.assertTrue(moves([a,dict(matrix=[0,-1,1,0,0,0])],"rotate"))
        self.assertTrue(local_failures(dict(parts=[dict(name="axle",motion="rotate")]),[]))

    def test_gate_independent_of_ai_and_fail_closed_on_wrong_film(self):
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"video.mp4").write_bytes(b"silent")
            write(job/"scenes.json",{})
            write(job/"review.json",dict(assessment=dict(scores=dict(clarity=5),findings=[])))
            for what in ("part","repeat"):
                gate=dict(issues=[],videoHash=file_hash(job/"video.mp4"),planHash=file_hash(job/"scenes.json"),
                          measurements={"findings":[dict(severity="major",category=what,observation=what)]})
                write(job/"release-gate.json",gate)
                self.assertIn(what,blockers(job))
            (job/"video.mp4").write_bytes(b"changed")
            self.assertTrue(blockers(job))
