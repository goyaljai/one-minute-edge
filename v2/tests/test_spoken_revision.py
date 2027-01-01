"""Keep the chosen first line and the last complete thought through each edit."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from agent import ask
from config import ROOT
from editor import phrase_groups,submit
from jobs import read,write
from production import prepare_script
from script_check import finalize,review_script,verify_final
from test_owner import mocked_chain
from test_phase1 import Workspace
from writer import CTA,normalize


class SpokenRevision(Workspace,unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.job=submit(self.settings,dict(title="Why is glass clear?",intent="create",nonce="b"*32))
        self.data,self.invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(self.job,self.settings,self.invoke)
        self.original=read(self.job/"writing.json")

    def test_only_word_count_is_deferred_and_overflow_never_reaches_the_job(self):
        from contracts import obj,text,array,validate,proposal_schema
        from writer import spoken_line
        schema=obj(words=array(spoken_line(3,30)),heading=text(25))
        proposal=proposal_schema(schema)
        long=dict(words=["A complete longer sentence."],heading="Drawing")
        validate(proposal,long)
        with self.assertRaisesRegex(ValueError,"at most 3 words"):
            validate(schema,long)
        for contract in (schema,proposal):
            for bad in (dict(long,heading=" "),dict(long,words=[" "]),dict(long,words=["X"*31]),dict(long,extra=True)):
                with self.assertRaises(ValueError):
                    validate(contract,bad)
        validate(schema,dict(words=["Check the result."],heading="Drawing"))

    def test_missing_invitation_cannot_swallow_the_answer(self):
        proposal=deepcopy(self.data["writer"])
        proposal["beats"][-1]["line"]="The difference is only visible at an angle."
        with self.assertRaisesRegex(ValueError,"complete takeaway"):
            normalize(proposal,self.original["beats"][-1]["line"])

    def test_malformed_line_uses_the_existing_cli_retry_before_saving(self):
        beat=self.original["beats"][-2]["id"]
        responses=iter(["Look at the other side{","Look at the other side."])
        def reply(args,**kw):
            values=next(json.loads(line) for line in kw["input"].splitlines() if line.startswith('{"script"'))
            self.assertNotIn("hooks",values["script"])
            self.assertEqual(values["script"]["beats"][0]["line"],self.original["hooks"][1])
            result=dict(decision="approve",reason="Complete",direction="Keep the example",
                        edits=[dict(id=beat,line=next(responses),stress="Look")])
            Path(args[args.index("--output-last-message")+1]).write_text(json.dumps(result))
            return SimpleNamespace(returncode=0)
        with patch("agent.subprocess.run",side_effect=reply) as fake:
            _,fixed=finalize(self.job,self.settings,self.original,dict(hook=1,changes=["Finish the answer"]),ask)
        self.assertEqual(fake.call_count,2)
        self.assertEqual(fixed["beats"][-2]["line"],"Look at the other side.")
        self.assertNotIn("side{",str(read(self.job/"final-proposal.json")))
        self.assertEqual(read(self.job/"writing.json"),self.original)

    def test_fused_word_warning_reaches_copy_editor_even_with_other_objections(self):
        last=self.original["beats"][-2]["id"]
        self.data["script reviewer"]=dict(decision="copy",hook=0,topicMatch=True,
                                         reason="Edit",changes=["Keep the example"])
        lines=[b["line"] for b in self.original["beats"][1:-1]]
        self.data["copy editor"]=dict(lines=lines,concise=lines)
        write(self.job/"writing.json",dict(self.original,beats=[*self.original["beats"][:-2],
            dict(self.original["beats"][-2],line="Compare bothexamples",groups=["Compare bothexamples"],stress="Compare"),
            self.original["beats"][-1]]))
        seen=[]
        def invoke(c,role,prompt,schema,check):
            if role=="blind audience reader" and "bothexamples" in prompt:
                return check(dict(self.data[role],complete=False,fragments=[dict(id=last,reason="Joined words")]))
            if role=="copy editor":
                seen.append(prompt)
                self.data["script reviewer"].update(decision="use",changes=[])
            return self.invoke(c,role,prompt,schema,check)
        review_script(self.job,self.settings,invoke)
        self.assertIn("Joined words",seen[0])
        self.assertIn("Keep the example",seen[0])
        self.assertEqual(read(self.job/"writing.json")["beats"][-2]["line"],lines[-1])

    def test_manual_or_saved_fragments_fail_even_if_reader_misses_them(self):
        for text in ("Try this (","Read the value{","Remove the last [","Call render()","Measure throughput"):
            script=deepcopy(self.original)
            script["beats"][-2].update(line=text,groups=[text],stress=text.split()[0])
            result=verify_final(self.job,self.settings,script,0,self.invoke,manual=True)
            self.assertEqual(result["passed"],text in ("Call render()","Measure throughput"),text)

    def test_first_use_context_is_verified_even_if_the_sentence_is_complete(self):
        from topic_fit import audience_reading
        for language,line in (("english","Scan Q42 again."),("hinglish","Q42 ko phir scan karo.")):
            script=deepcopy(self.original)
            script["language"]=language
            script["beats"][-1].update(line=CTA[language],groups=phrase_groups(CTA[language]),stress="app")
            script["beats"][1].update(line=line,groups=phrase_groups(line),stress="Q42")
            script["description"]="Parcel Q42 is the missing package."
            script["hooks"][1]="Where is parcel Q42?"
            script["hooks"][0]="What happened?"
            gap=dict(id=script["beats"][1]["id"],term="Q42",reason="No role for this identifier.")
            def reader(c,role,prompt,schema,check):
                if role=="blind audience reader":
                    self.assertNotIn(script["description"],prompt)
                    return check(dict(self.data[role],contextGaps=[gap]))
                return self.invoke(c,role,prompt,schema,check)
            result=verify_final(self.job,self.settings,script,0,reader,manual=True)
            self.assertTrue(result["reading"]["complete"])
            self.assertFalse(result["passed"])
            self.assertIn("Explain what Q42 identifies",result["issues"][0])
            self.assertIsNone(result["sourceReview"])
            self.assertEqual(audience_reading(self.job,self.settings,script,self.fail,hook=0),result["reading"])

    def test_context_gap_must_quote_the_selected_playback(self):
        from topic_fit import audience_reading
        script=deepcopy(self.original)
        script["hooks"][1]="Where is parcel Q42?"
        for beat in [script["beats"][0]["id"],script["beats"][1]["id"],"unknown"]:
            self.data["blind audience reader"]["contextGaps"]=[dict(id=beat,term="Q42",reason="Unclear")]
            with self.assertRaisesRegex(ValueError,"spoken line"):
                audience_reading(self.job,self.settings,script,self.invoke,hook=0)

    def test_first_use_is_an_exact_name_in_playback_order(self):
        from topic_fit import audience_reading
        script=deepcopy(self.original)
        script["hooks"][1]="Where is parcel Q-7?"
        script["beats"][1]["line"]="Scan Q-72."
        script["beats"][2]["line"]="Scan Q-7."
        gap=dict(id=script["beats"][1]["id"],term="Q-7",reason="Unclear")
        self.data["blind audience reader"]["contextGaps"]=[gap]
        with self.assertRaisesRegex(ValueError,"first spoken line"):
            audience_reading(self.job,self.settings,script,self.invoke,hook=0)
        gap["id"]=script["beats"][2]["id"]
        reading=audience_reading(self.job,self.settings,script,self.invoke,hook=0)
        self.assertEqual(reading["contextGaps"],[gap])
        with self.assertRaisesRegex(ValueError,"first spoken line"):
            audience_reading(self.job,self.settings,script,self.invoke,hook=1)

    def test_first_use_gap_uses_existing_edit_then_rechecks_the_clarified_line(self):
        line="Scan Q42 on arrival."
        original=deepcopy(self.original)
        original["beats"][1].update(line=line,groups=[line],stress="Scan")
        write(self.job/"writing.json",original)
        self.data["script reviewer"]=dict(decision="use",topicMatch=True,hook=0,changes=[],reason="Good")
        lines=[b["line"] for b in original["beats"][1:-1]]
        lines[0]="Scan parcel Q42 on arrival."
        self.data["copy editor"]=dict(lines=lines,concise=lines)
        seen=[]
        def invoke(c,role,prompt,schema,check):
            if role=="blind audience reader" and line in prompt:
                gap=dict(id=original["beats"][1]["id"],term="Q42",reason="No referent")
                return check(dict(self.data[role],contextGaps=[gap]))
            if role=="copy editor":
                seen.append(prompt)
            return self.invoke(c,role,prompt,schema,check)
        review_script(self.job,self.settings,invoke)
        self.assertEqual(len(seen),1)
        self.assertIn("Explain what Q42 identifies",seen[0])
        self.assertEqual(read(self.job/"writing.json")["beats"][1]["line"],lines[0])
        self.assertTrue((self.job/"approval.json").exists())

    def test_selected_opening_can_supply_the_role_before_the_body(self):
        script=deepcopy(self.original)
        script["hooks"][1]="Where is parcel Q42?"
        line="Scan Q42 again."
        script["beats"][1].update(line=line,groups=[line],stress="Scan")
        write(self.job/"writing.json",script)
        self.data["script reviewer"]=dict(decision="use",topicMatch=True,hook=1,changes=[],reason="Opening explains it")
        seen=[]
        def invoke(c,role,prompt,schema,check):
            if role=="blind audience reader":
                payload=json.loads(prompt.splitlines()[-1])
                seen.append(payload["selectedOpening"])
                if not payload["selectedOpening"]:
                    gap=dict(id=script["beats"][1]["id"],term="Q42",reason="Unclear in body alone")
                    return check(dict(self.data[role],contextGaps=[gap]))
            return self.invoke(c,role,prompt,schema,check)
        review_script(self.job,self.settings,invoke)
        self.assertEqual(seen,[None,script["hooks"][1]])
        self.assertEqual(read(self.job/"approval.json")["hook"],1)
        self.assertFalse((self.job/"editorial-original.json").exists())
