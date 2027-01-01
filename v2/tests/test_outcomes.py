"""Cases are deliberately unrelated to the subjects in the library."""
from copy import deepcopy
import unittest
from outcomes import check,evidence_errors


class OutcomeTest(unittest.TestCase):
    def setUp(self):
        self.row=dict(source="a",target="a",change="contrast",sourceLabel="Test X",targetLabel="Test Y")
        self.scene=dict(id="case",start=100,duration=150,move=dict(preset="build"),diagram=dict(steps=[self.row]),
            events=[dict(action="act",offset=40),dict(action="result",offset=85)],
            copy=dict(detail="Open",result="Closed"))
        self.left=dict(slot="a",condition="Test X",reading="Open",state="change")
        self.right=dict(slot="a",condition="Test Y",reading="Closed",state="before")
        self.pair=dict(kind="state",nearer="none",left=self.left,right=self.right)
        self.p=dict(views=dict(case="compare"),observations=dict(case=self.pair))

    def check(self,text="A new result."):
        check(self.scene,1,self.p,text)

    def readings(self,left,right):
        self.left["reading"]=self.scene["copy"]["detail"]=left
        self.right["reading"]=self.scene["copy"]["result"]=right

    def test_legacy_plan_and_symmetric_choices(self):
        self.check()
        self.left["state"],self.right["state"]="reverse","after"
        self.check()
        self.left["state"]="after"
        with self.assertRaisesRegex(ValueError,"label alone"):
            self.check()
        self.p["observations"]={}
        with self.assertRaisesRegex(ValueError,"bind each"):
            self.check()
        del self.p["observations"]
        self.check()

    def test_mismatches_and_association_after_edits(self):
        for obj,field,bad in [(self.right,"slot","b"),(self.left,"condition","Test Y"),
                              (self.scene["copy"],"result","Open"),(self.row,"targetLabel","Test X")]:
            orig=obj[field]
            with self.subTest(field=field),self.assertRaises(ValueError):
                obj[field]=bad
                self.check()
            obj[field]=orig
        self.readings(" TEST-y! ","Test x")
        with self.assertRaisesRegex(ValueError,"condition labels"):
            self.check()

    def test_automatic_contrast_and_subject(self):
        self.row["target"]=self.right["slot"]="b"
        self.p["views"]={}
        self.readings("Test X","Test Y")
        self.check()
        self.p["observations"]["case"]=dict(kind="subject",slot="a",state="reverse")
        with self.assertRaises(ValueError):
            self.check()
        self.row["change"]="inspect"
        self.check()
        self.p["observations"]["case"]["slot"]="absent"
        with self.assertRaisesRegex(ValueError,"missing subject"):
            self.check()

    def test_measurements_ties_and_procedures(self):
        self.pair["kind"]="measured"
        self.readings("2 ms","8 ms")
        self.check("Test X took 2 ms and Test Y took 8 ms.")
        with self.assertRaises(ValueError):
            self.check("Test X took 12 ms and Test Y took 8 ms.")
        with self.assertRaises(ValueError):
            self.check("Test X took 8 ms. Test Y took 2 ms.")
        self.readings("2","8")
        with self.assertRaises(ValueError):
            self.check("Test X took 2 s. Test Y took 8 ms.")
        self.readings("2 s","8 ms")
        with self.assertRaises(ValueError):
            self.check("Test X took 2 s and Test Y took 8 ms.")
        self.pair["kind"]="equal"
        self.left["state"]="before"
        self.readings("2 ms","2 ms")
        self.check("Test X and Test Y took 2 ms.")
        with self.assertRaises(ValueError):
            self.check("Test X took 2 ms and Test Y took 8 ms.")
        with self.assertRaises(ValueError):
            self.check("Test X and Test Y took 2 seconds.")
        self.pair["kind"]="procedure"
        self.readings("Record start","Record finish")
        self.check()
        self.readings("2 ms","Faster by 2 ms")
        with self.assertRaises(ValueError):
            self.check()

    def test_bound_change_and_unmoving_reference(self):
        self.pair.update(kind="displacement",nearer="left")
        self.left["state"]="before"
        self.check()
        def sample(f,g):
            def position(n):
                return dict(layers=[["0px","0px","1"]],mark=46,gap=n,line=n)
            return dict(frame=f,observations=dict(left=position(108),right=position(g)))
        rows=[sample(139,108),sample(160,170),sample(195,240),sample(245,240)]
        def problems(data):
            return list(evidence_errors(self.scene,self.pair,data,
                 lambda s:dict(groups=[dict(changed=False)]),lambda s:[dict(dx=0,dy=0,visible="both")]))
        self.assertEqual(problems(rows),[])
        for field,value in [("gap",108),("line",160),("mark",120),("layers",[])]:
            q=deepcopy(rows)
            q[2]["observations"]["right"][field]=value
            self.assertTrue(problems(q),field)
        self.assertTrue(problems(rows[1:]))
        self.pair["kind"]="distance"
        self.assertTrue(problems(rows))
        rows=[sample(n,240) for n in (139,160,195,245)]
        self.assertFalse(problems(rows))
        self.pair["nearer"]="right"
        self.assertTrue(problems(rows))

    def test_camera_or_decorative_change_does_not_move_a_subject(self):
        a=dict(layers=[["0px","0px","1"]])
        rows=[dict(frame=n,observations=dict(subject=a)) for n in (139,195,245)]
        binding=dict(kind="subject",slot="a",state="change")
        problem=list(evidence_errors(self.scene,binding,rows,
            lambda s:dict(groups=[dict(changed=False),dict(changed=True)]),
            lambda s:[dict(dx=0,dy=0,visible="both")]))
        self.assertTrue(problem)

    def test_shared_artwork_behind_distinct_names_is_not_evidence(self):
        self.right.update(slot="b",state="after")
        self.row["target"]="b"
        self.check()
        rows=[dict(frame=n,observations={}) for n in (139,160,195,245)]
        issues=list(evidence_errors(self.scene,self.pair,rows,
            lambda _:dict(groups=[dict(changed=True)],states=["before","after"]),
            lambda _:[]))
        self.assertIn("Both subjects show the same final artwork",issues)

    def test_null_cannot_hide_native_promise_or_wrong_parent(self):
        self.row["change"]="inspect"
        self.p.update(views={},observations={})
        with self.assertRaisesRegex(ValueError,"specify subject"):
            self.check()
        self.p["observations"]["case"]=dict(kind="handoff")
        with self.assertRaisesRegex(ValueError,"distinct handoff"):
            self.check()
        self.p["observations"]["case"]=dict(kind="static")
        self.check()

    def test_partial_shift_and_teleport_both_fail(self):
        binding=dict(kind="subject",slot="a",state="change")
        def problems(xs):
            rows=[dict(frame=n,observations=dict(subject=dict(layers=[[str(x)+"px","0px","1","205px"]])))
                  for n,x in zip((139,160,195,245),xs)]
            return list(evidence_errors(self.scene,binding,rows,
                 lambda _:dict(groups=[dict(changed=True)]),lambda _:[dict(dx=20,dy=0,visible="both")]))
        self.assertEqual(problems([0,5,10,10]),[])
        self.assertTrue(problems([0,0,10,10]))
        self.assertTrue(problems([0,1,2,2]))
