"""Use the real frame clock, exports and review contract without making model calls."""
import json
import unittest
from unittest.mock import patch

from companions import recording_material
from contracts import validate
from critic import DIMENSIONS
from editor import submit
from evidence import index_for
from jobs import approve, read, write
from production import prepare_script
from screening import SCHEMA, grade, readings
from storyboard import compile_notes
from test_owner import mocked_chain
from test_phase1 import Workspace


class OpeningFrame(Workspace, unittest.TestCase):
    def setUp(self):
        super().setUp()
        topic=dict(id=17,title="When a parcel changes hands",format="B",
                   hook="Where did the parcel go?",required=["Two deliveries","Two scans"],reject="Guessing")
        self.job=submit(self.settings,dict(intent="write",title=topic["title"],nonce="2"*32))
        responses,invoke=mocked_chain(topic)
        responses["writer"]["hooks"][1]="Which scan proves the parcel arrived?"
        prepare_script(self.job,self.settings,invoke)
        self.script=read(self.job/"writing.json")
        approve(self.job,1,self.settings)
        self.selected=self.script["hooks"][1]
        notes=responses["director"]
        notes["instructions"][0].update(title="Different director headline")
        notes["instructions"][0]["move"]["cue"]=self.selected.split()[0]
        _,self.movie=compile_notes(read(self.job/"brief.json"),self.script,1,self.settings,notes)
        self.index=index_for(self.movie,{})
        write(self.job/"scenes.json",self.movie)

    def test_owner_choice_survives_direction_and_both_exports(self):
        recording_material(self.job,self.settings)
        evidence=readings(self.job,self.index)
        self.assertEqual(evidence["rows"][0]["displayText"]["title"],self.selected)
        self.assertEqual(evidence["rows"][0]["line"],self.selected)
        self.assertIn("| "+self.selected+" |",(self.job/"recording_script.md").read_text())
        captions=(self.job/"captions.srt").read_text().splitlines()
        self.assertEqual(" ".join((captions[2],captions[6])),self.selected)
        self.assertLessEqual(self.movie["scenes"][0]["duration"],4*self.movie["fps"])
        self.assertEqual(read(self.job/"request.json")["title"],"When a parcel changes hands")
        self.assertEqual(evidence["audience"],"general")

    def test_stale_approval_or_drifted_headline_fails_before_critic(self):
        self.movie["scenes"][0]["captions"][0]["words"][0]="Changed"
        write(self.job/"scenes.json",self.movie)
        with self.assertRaisesRegex(ValueError,"selected wording"):
            readings(self.job,self.index)
        write(self.job/"approval.json",dict(hook=-1))
        with self.assertRaisesRegex(ValueError,"approved opening"):
            readings(self.job,self.index)

    def test_blind_spot_requires_an_explicit_finding_in_same_review(self):
        issue=dict(category="opening",sceneId=self.index[0]["sceneId"],frame=0,patch=None,
                   severity="major",observation="The referent is missing.",suggestion="Ask the owner to review.")
        opening=dict(question="Is this safe?",firstShot="An ambiguous box",answer="Unknown",clear=False,answered=False)
        calls=[]
        def judge(config,role,prompt,schema,images,check):
            calls.append(role)
            data=json.loads(prompt.splitlines()[-1])
            self.assertEqual(data["audience"],"specialist")
            self.assertNotIn("When a parcel changes hands",prompt)
            result=dict(scores=dict.fromkeys(DIMENSIONS,4),verdict="Needs review",limits="Samples",
                        findings=[],opening=opening)
            with self.assertRaisesRegex(ValueError,"opening"):
                check({k:v for k,v in result.items() if k!="opening"})
            with self.assertRaisesRegex(ValueError,"unclear wording"):
                check(result)
            with self.assertRaisesRegex(ValueError,"unanswered"):
                check(dict(result,opening=dict(opening,clear=True)))
            return check(validate(schema,dict(result,findings=[issue])))
        audit={}
        with patch("screening.saved_profile",return_value="specialist"):
            saved=grade(self.settings,self.job,self.index,[],judge,audit=audit)
        self.assertEqual(calls,["independent evidence critic"])
        self.assertEqual(validate(SCHEMA,saved)["findings"],[issue])
        self.assertEqual(audit["opening"],opening)
        self.assertEqual(read(self.job/"writing.json"),self.script)
