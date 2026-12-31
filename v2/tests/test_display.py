"""Concrete regressions collected before the Slice A repair."""
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from json import dumps
from tempfile import TemporaryDirectory
from contracts import validate
from critic import assess, DIMENSIONS, display_bindings
from display import LIMITS, check_edit, validate_edits, copy_safety,check_visible
from storyboard import NOTE
from agent import ask


class Display(unittest.TestCase):
    def test_printable_copy_rejects_trailing_controls_without_changing_text(self):
        for bad in ('Will this work?\n','Will\tthis work?','Will this work?\r','Will this work?\x7f'):
            scene=dict(id='closing',layout='end',preview=None,title=bad,
                       diagram={},copy=dict(detail='',result=''))
            with self.subTest(bad=repr(bad)),self.assertRaisesRegex(ValueError,'printable single-line'):
                check_visible(scene,{})
            self.assertEqual(scene['title'],bad)
        scene['title']='Will this work?'
        check_visible(scene,{})
    def setUp(self):
        self.scene=dict(id="edge",layout="detail",preview=None,title="Follow the signal",line="Find the source.",
                        copy=dict(detail="Before",result="After",label="Example"),diagram=dict(
                            kind="story",steps=[dict(sourceLabel="In",targetLabel="Out",outcome="Active")]))
        self.row=dict(sceneId="edge",layout="detail",frames=[20],**display_bindings(self.scene,1,{}))
        self.result=dict(scores=dict.fromkeys(DIMENSIONS,4),verdict="Review",limits="Samples",
                         findings=[dict(sceneId="edge",frame=20,severity="major",observation="Tiny motor",
                             suggestion="Change the state",patch=dict(field="copy.detail",value="Fine"))])

    def test_both_recorded_29_character_patches_and_a_short_hidden_patch(self):
        recorded=[("round-0","Roll, pitch, yaw aur throttle"),
                  ("round-1","Roll, pitch, yaw aur throttle")]
        for name,value in recorded:
            with self.subTest(name=name):
                self.assertEqual(len(value),29)
                self.result["findings"][0]["patch"]["value"]=value
                with self.assertRaisesRegex(ValueError,r"hidden.*29 characters, maximum 25"):
                    assess(self.result,[self.row])
                visible=dict(self.row,**display_bindings(self.scene,1,dict(views={"edge":"compare"})))
                with self.assertRaisesRegex(ValueError,r"29 characters, maximum 25"):
                    assess(self.result,[visible])
                self.assertEqual(value,self.result["findings"][0]["patch"]["value"])
        with self.assertRaisesRegex(ValueError,"hidden"):
            check_edit("edge",self.row["patchFields"],"copy.result","OK")
        check_edit("edge",["copy.detail"],"copy.detail","a"*25)
        with self.assertRaisesRegex(ValueError,"maximum 22"):
            check_edit("edge",["copy.result"],"copy.result","b"*23)

    def test_director_cannot_change_hidden_text_while_correcting_another_field(self):
        proposal=deepcopy(self.scene)
        proposal["title"]="See the effect"
        proposal["copy"]["detail"]="Harmless"
        with self.assertRaisesRegex(ValueError,"hidden"):
            validate_edits(dict(scenes=[self.scene]),dict(scenes=[proposal]),{})
        validate_edits(dict(scenes=[self.scene]),dict(scenes=[proposal]),dict(views={"edge":"compare"}))
        proposal["title"]="Zoom in on phone"
        with self.assertRaisesRegex(ValueError,"private production"):
            copy_safety(proposal,1,{})

    def test_director_and_display_use_same_limit_and_reviewer_sees_rejection(self):
        self.assertEqual(NOTE["properties"]["detail"]["maxLength"],LIMITS["copy.detail"])
        prompts=[]
        def invoke(args,**kw):
            prompts.append(kw["input"])
            out=Path(args[args.index("--output-last-message")+1])
            patch_value="Roll, pitch, yaw aur throttle" if len(prompts)==1 else "Four inputs"
            out.write_text(dumps({"value":patch_value}))
            return SimpleNamespace(returncode=0)
        with TemporaryDirectory() as tmp,patch("agent.subprocess.run",invoke):
            (Path(tmp)/"tmp").mkdir()
            answer=ask(SimpleNamespace(data=Path(tmp)),"editor","fix",{"type":"object"},
                       check=lambda value:check_edit("mix",["copy.detail"],"copy.detail",value["value"]) or value)
        self.assertEqual(answer["value"],"Four inputs")
        self.assertIn("29 characters, maximum 25",prompts[1])
        self.assertIn("Roll, pitch, yaw aur throttle",prompts[1])
