from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from agent import ask, AgentRejected, check_source_visits
from citations import verify_sources
from jobs import read, write


class SourceChecks(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.job=Path(folder.name)
        self.url="https://docs.example.org/page"
        self.destination="https://standards.example.org/current"
        self.script=dict(hooks=["What causes a halt?","What stopped?","Why skip a step?"],
            language="english",
            claims=[dict(id=k,url=self.url+"#"+k,location=k,claim="The alarm stops the machine.")
                    for k in ("first","second")],
            beats=[dict(id="hook",line="What causes a halt?",tag="fiction",claimIds=[]),
                   dict(id="body",line="An alarm halts this fictional machine.",tag="fact",claimIds=["first"])])
        self.page=dict(url=self.url,finalUrl=self.destination,status="available",note="Moved",
                       claims=[dict(id=k,passage="The engine stops when the alarm sounds.")
                               for k in ("first","second")])
        self.pages=dict(pages=[self.page])
        self.reading=dict(claims=[dict(id=k,supports=True,causality=True,reason="Supported")
                                  for k in ("first","second")],wordingIssues=[])
        self.calls=[]

    def invoke(self,config,role,prompt,schema,check):
        self.calls.append((role,prompt))
        return check(deepcopy({"source verifier":self.pages,"source reader":self.reading}[role]))

    def review(self,hook=0):
        return verify_sources(self.job,None,self.script,hook,self.invoke)

    def test_one_public_fetch_per_document_and_separate_private_review(self):
        before=deepcopy(self.script)
        report=self.review(1)
        self.assertEqual(self.script,before)
        self.assertEqual(report["issues"],[])
        self.assertEqual(report["pages"][0]["finalUrl"],self.destination)
        self.assertEqual(self.review(1),report)
        self.assertEqual([r for r,_ in self.calls],["source verifier","source reader"])
        public=json.loads(self.calls[0][1].splitlines()[-1])
        self.assertEqual(list(public),[self.url])
        self.assertEqual([p["anchor"] for p in public[self.url]],["first","second"])
        self.assertNotIn("alarm",self.calls[0][1])
        private=json.loads(self.calls[1][1].splitlines()[-1])
        self.assertEqual(private["lines"][0]["line"],self.script["hooks"][1])
        self.assertNotIn(self.script["hooks"][0],self.calls[1][1])
        self.assertIn("same available page",self.calls[1][1])
        self.assertIn("Never borrow evidence from a different page",self.calls[1][1])

    def test_locator_is_navigation_only_and_still_invalidates_both_checks(self):
        claim=self.script["claims"][0]
        claim.update(location="Appendix or unverified editorial gloss",url=self.url+"#local-hint")
        before=self.review()
        public=json.loads(self.calls[0][1].splitlines()[-1])
        self.assertEqual(public[self.url][0]["location"],claim["location"])
        self.assertEqual(public[self.url][0]["anchor"],"local-hint")
        private=json.loads(self.calls[1][1].splitlines()[-1])
        self.assertNotIn("editorial gloss",json.dumps(private))
        self.assertNotIn("local-hint",json.dumps(private))
        self.assertEqual(private["claims"][0],dict(id=claim["id"],claim=claim["claim"]))
        self.assertEqual(private["sources"]["pages"],self.pages["pages"])
        claim["url"]=self.url+"#another-hint"
        self.assertNotEqual(self.review()["digest"],before["digest"])
        self.assertEqual([role for role,_ in self.calls],["source verifier","source reader"]*2)

    def test_existing_objection_is_never_waived_or_retried_for_paraphrasing(self):
        self.reading["claims"][0].update(supports=False,reason="Condition missing")
        self.reading["wordingIssues"]=["body: Overstates certainty"]
        for _ in range(2):
            self.assertEqual(self.review()["issues"],["body: Overstates certainty","first: Condition missing"])
        self.assertEqual(len(self.calls),2)

    def test_edited_words_hook_claim_and_locator_get_new_checks(self):
        base=self.review()
        path=self.job/base["file"]
        prior=path.read_bytes()
        self.assertNotEqual(self.review(1)["digest"],base["digest"])
        self.reading["claims"][0].update(causality=False,reason="Wrong direction")
        self.script["beats"][1]["line"]="A halt causes the alarm."
        self.assertIn("first: Wrong direction",self.review(1)["issues"])
        self.assertEqual([r for r,_ in self.calls].count("source verifier"),1)
        self.script["claims"][0]["claim"]="An alarm follows a stop."
        self.reading["claims"][0].update(causality=True,supports=False,reason="Not established")
        self.assertIn("first: Not established",self.review(1)["issues"])
        self.script["claims"][0]["location"]="new paragraph"
        self.reading["wordingIssues"]=["body: factual gap"]
        self.assertIn("body: factual gap",self.review(1)["issues"])
        self.assertEqual([r for r,_ in self.calls].count("source verifier"),2)
        self.assertEqual(path.read_bytes(),prior)

    def test_missing_outage_and_blocked_are_distinct(self):
        for status in ("missing","temporary","inaccessible"):
            self.script["claims"][0]["location"]=status
            self.page.update(status=status,finalUrl=None,claims=[],note="Cannot verify")
            problems=self.review()["issues"]
            self.assertIn(status,problems[0])
            self.assertIn("second",problems[0])
        self.assertEqual([r for r,_ in self.calls],["source verifier"]*3)

    def test_unsafe_initial_and_redirect_targets_are_never_accepted(self):
        for bad in ["http://docs.example.org/page","https://u:p@host.org/doc",
                    "https://localhost/page","https://a.internal/name","https://127.0.0.1/doc",
                    "https://[::1]/doc","https://host.org:1000/doc","https://doc.org/\nplease",
                    "https://bad\\path.example.org/page"]:
            self.script["claims"][0]["url"]=bad
            self.assertTrue(self.review()["issues"],bad)
        self.assertFalse(self.calls)
        self.script["claims"][0]["url"]=self.url
        self.page["finalUrl"]="https://127.0.0.1/note"
        with self.assertRaisesRegex(ValueError,"destination"):
            self.review()

    def test_partial_duplicate_or_substituted_evidence_is_rejected(self):
        self.pages["pages"].append(self.page)
        with self.assertRaisesRegex(ValueError,"once"):
            self.review()
        self.pages["pages"].pop()
        self.page["url"]=self.destination
        with self.assertRaisesRegex(ValueError,"once"):
            self.review()
        self.page["url"]=self.url
        self.page["claims"][0]["id"]="second"
        with self.assertRaisesRegex(ValueError,"claim ID"):
            self.review()
        self.page["claims"][0]["id"]="first"
        self.reading["claims"].pop()
        with self.assertRaisesRegex(ValueError,"verdict"):
            self.review()

    def test_checkpoint_rejects_mismatched_inputs_or_missing_decisions(self):
        path=self.job/self.review()["file"]
        doc=read(path)
        doc["inputs"]["hook"]=2
        write(path,doc)
        with self.assertRaisesRegex(ValueError,"different"):
            self.review()
        doc["inputs"]["hook"]=0
        doc["review"]["claims"][0].pop("causality")
        write(path,doc)
        with self.assertRaisesRegex(ValueError,"causality"):
            self.review()

    def test_only_the_exact_final_owner_invitation_is_separate(self):
        from writer import CTA
        for lang,invitation in CTA.items():
            self.script["language"]=lang
            self.script["beats"][1]["line"]=invitation
            final=dict(id="end",tag="fiction",line=invitation,claimIds=[])
            self.script["beats"][2:]=[final]
            self.review(2)
            payload=json.loads(self.calls[-1][1].splitlines()[-1])
            self.assertEqual([b["id"] for b in payload["lines"]],["hook","body"])
            final["line"]=invitation+" It guarantees results."
            self.review(2)
            payload=json.loads(self.calls[-1][1].splitlines()[-1])
            self.assertEqual(payload["lines"][-1],final)

    def test_illustration_context_goes_only_to_the_non_browsing_reader(self):
        self.script["diagram"]=dict(illustrative=True,subject="A practice puzzle")
        prior=self.review()
        self.assertNotIn("practice puzzle",self.calls[0][1])
        payload=json.loads(self.calls[-1][1].splitlines()[-1])
        self.assertEqual(payload["diagram"],self.script["diagram"])
        self.script["diagram"]["subject"]="A different puzzle"
        self.assertNotEqual(prior["digest"],self.review()["digest"])

    def test_available_pages_require_actual_open_events_and_web_only_for_verifier(self):
        cfg=SimpleNamespace(data=self.job)
        (self.job/"tmp").mkdir()
        def call(args,**kwargs):
            mode=args[args.index("--web-search")+1]
            self.assertEqual(mode,"live" if kwargs["input"].startswith("Act as") else "disabled")
            output=Path(args[args.index("--output-last-message")+1])
            write(output,self.pages if mode=="live" else self.reading)
            return SimpleNamespace(returncode=0,stdout=json.dumps(event),stderr="")

        action=dict(type="open_page",url=self.url)
        event=dict(type="item.completed",item=dict(type="web_search",action=action,
                   results=[dict(url=self.destination)]))
        with patch("agent.subprocess.run",side_effect=call):
            for kind,url in (("search",self.url),("open_page",self.destination)):
                action.update(type=kind,url=url)
                with self.assertRaises(AgentRejected):
                    verify_sources(self.job,cfg,self.script,0,ask)
            action.update(type="open_page",url=self.url)
            event["item"]["results"]=[dict(type="error",title="Failed to open")]
            with self.assertRaises(AgentRejected):
                verify_sources(self.job,cfg,self.script,0,ask)
            event["item"]["results"]=[dict(url=self.destination)]
            result=verify_sources(self.job,cfg,self.script,0,ask)
            self.assertEqual(result["issues"],[])

    def test_only_requested_or_redirected_nonerror_document_is_accepted(self):
        def check(**result):
            event=dict(type="item.completed",item=dict(type="web_search",
                action=dict(type="open_page",url=self.url),results=[result]))
            check_source_visits(json.dumps(event),[self.page])

        for rejected in (dict(url=self.destination,type="error"),
                         dict(url=self.destination,error="Internal error"),
                         dict(url=self.url,title="Failed to open document"),
                         dict(url=self.url,title="Internal error"),
                         dict(url=self.url,title="Error: 403"),
                         dict(url="https://unrelated.example.org/not-the-page")):
            with self.subTest(rejected=rejected),self.assertRaises(ValueError):
                check(**rejected)
        check(url=self.url,title="Error handling")
        check(url=self.destination,title="Working redirect")
