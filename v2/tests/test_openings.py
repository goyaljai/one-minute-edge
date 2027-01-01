from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from jobs import write
from openings import read_openings, saved_profile


class OpeningsTest(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.job=Path(folder.name)
        self.request=dict(title="Private title",brief="Secret answer",prompt="Viewer context")
        self.script=dict(language="english",hooks=["How does this work?",
                         "How do maps show distance?","Why does Greenland look so big?"],
                         beats=[dict(line="A private ending")])
        self.calls=[]
        self.profile="general"
        self.ratings={hook:score for score,hook in zip((1,3,5),self.script["hooks"])}
        self.unfamiliar=[]

    def reader(self,config,role,prompt,schema,check):
        payload=json.loads(prompt.splitlines()[-1])
        self.calls.append((role,prompt,payload))
        if role=="audience classifier":
            return check(dict(audience=self.profile))
        self.assertEqual(role,"isolated opening reader")
        hook=payload["opening"]
        return check(dict(subject="A map",question="What accounts for the size?",clear=True,
                          curiosity=self.ratings.get(hook,3),reason="Specific puzzle",
                          unfamiliar=self.unfamiliar))

    def inspect(self):
        return read_openings(self.job,None,self.request,self.script,self.reader)

    def test_one_question_only_and_unchanged_copy(self):
        original=deepcopy((self.request,self.script))
        self.assertIsNone(saved_profile(self.job,self.request))
        readings=self.inspect()
        self.assertEqual(saved_profile(self.job,self.request),"general")
        self.assertEqual(len(self.calls),4)
        self.assertEqual(self.calls[0][2],self.request)
        for i,(_,prompt,payload) in enumerate(self.calls[1:]):
            self.assertEqual(payload,dict(language="english",opening=self.script["hooks"][i]))
            for private in (*self.request.values(),self.script["beats"][0]["line"]):
                self.assertNotIn(private,prompt)
            for k,other in enumerate(self.script["hooks"]):
                if i!=k:
                    self.assertNotIn(other,prompt)
        self.assertEqual([r["curiosity"] for r in readings],[1,3,5])
        self.assertEqual(original,(self.request,self.script))

    def test_only_changed_inputs_repeat(self):
        first=self.inspect()
        self.script["beats"][0]["line"]="Another ending"
        self.script["hooks"].reverse()
        self.assertEqual(self.inspect(),first[::-1])
        self.assertEqual(len(self.calls),4)
        self.script["hooks"][1]="What is a map?"
        self.inspect()
        self.assertEqual(len(self.calls),5)
        self.request["brief"]="For experienced practitioners"
        self.assertIsNone(saved_profile(self.job,self.request))
        self.profile="specialist"
        self.inspect()
        self.assertEqual(saved_profile(self.job,self.request),"specialist")
        self.assertEqual(len(self.calls),9)
        self.assertIn("practitioner",self.calls[-1][1])
        self.script["language"]="hinglish"
        self.inspect()
        self.assertEqual(len(self.calls),12)
        with patch("openings.READ","New reading protocol"):
            self.inspect()
        self.assertEqual(len(self.calls),15)

    def test_unexplained_term_overrides_inconsistent_clear_flag(self):
        self.unfamiliar=["projection"]
        for reading in self.inspect():
            self.assertFalse(reading["clear"])
            self.assertEqual(reading["unfamiliar"],["projection"])

    def test_closed_profile_and_cached_schema(self):
        self.profile="practitioner with a hint about the answer"
        with self.assertRaises(ValueError):
            self.inspect()
        self.assertEqual(len(self.calls),1)
        self.profile="general"
        self.inspect()
        for path in self.job.glob("opening-*.json"):
            if "curiosity" in json.loads(path.read_text()):
                write(path,dict(curiosity=99))
        with self.assertRaises(ValueError):
            self.inspect()
