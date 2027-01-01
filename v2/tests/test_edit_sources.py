"""Exercise the owner form and source recheck with private, synthetic jobs."""
import unittest

from contracts import WRITING, validate
from editor import edit_script, revise, submit, version
from jobs import check_approval, read, status
from production import prepare_script
from script_check import EditorialHold, check_resume
from test_owner import form_for, mocked_chain
from test_phase1 import Workspace


class EditSources(Workspace, unittest.TestCase):
    def setUp(self):
        super().setUp()
        topic=dict(title="How does paper dry?",hook="Where does the water go?",format="B",
                   required=["Evaporation","Air"],reject="Paper disappears")
        self.job=submit(self.settings,dict(title=topic["title"],intent="write",nonce="e"*32))
        self.data,self.invoke=mocked_chain(topic)
        prepare_script(self.job,self.settings,self.invoke)

    def test_missing_page_can_be_replaced_on_a_copy_and_rechecked(self):
        edit_script(self.job,form_for(self.job,2,"approve"),self.settings)
        page=self.data["source verifier"]["pages"][0]
        page.update(status="missing",note="HTTP 404",claims=[])
        with self.assertRaisesRegex(EditorialHold,"source missing"):
            check_resume(self.job,self.settings,2,self.invoke)
        status(self.job,"rewrite","Replace the missing page")
        original={p.name:p.read_bytes() for p in self.job.glob("*.json")}
        copy=revise(self.settings,self.job)
        self.login()
        path="/v3/jobs/"+copy.name
        html=self.client.get(path,base_url=self.base).text
        self.assertIn('name="sourceUrl0" maxlength="2048"',html)
        self.assertIn('name="sourceLocation0"',html)
        url="https://docs.example.org/manual?lang=en&edition=2"
        locator="Section 3, table 2 & notes"
        form=form_for(copy,2)
        form.update(dict(csrf=self.csrf,sourceUrl0=url+"#drying",sourceLocation0=locator))
        self.assertEqual(self.client.post(path+"/approve",data=form,base_url=self.base).status_code,303)
        self.assertEqual(self.client.post(path+"/approve",data=form,base_url=self.base).status_code,409)
        html=self.client.get(path,base_url=self.base).text
        self.assertIn("lang=en&amp;edition=2#drying",html)
        self.assertIn("table 2 &amp; notes",html)
        self.assertFalse((copy/"approval.json").exists())
        expected=read(self.job/"writing.json")
        expected["claims"][0].update(url=url+"#drying",location=locator)
        self.assertEqual(validate(WRITING,read(copy/"writing.json")),expected)
        self.assertEqual((copy/"research.json").read_bytes(),original["research.json"])
        edit_script(copy,form_for(copy,2,"preview"),self.settings)
        self.assertTrue(read(copy/"approval.json")["previewFirst"])
        page.update(url=url,finalUrl=url,status="available",note="Opened",
                    claims=[dict(id="example",passage="The water evaporates.")])
        check_resume(copy,self.settings,check_approval(copy,self.settings),self.invoke)
        checked=read(next(copy.glob("source-pages-*.json")))
        self.assertEqual(checked["inputs"],{url:[dict(id="example",anchor="drying",location=locator)]})
        self.assertEqual(check_approval(copy,self.settings),2)
        self.assertEqual(check_approval(self.job,self.settings),2)
        self.assertEqual({p.name:p.read_bytes() for p in self.job.glob("*.json")},original)

    def test_invalid_source_edits_fail_before_any_write(self):
        baseline=version(self.job)
        urls=["", "http://docs.example.org/old", "https://docs.example.org",
              "https://alice:secret@docs.example.org/doc", "https://@docs.example.org/doc",
              "https://localhost/doc", "https://127.0.0.1/doc", "https://host.internal/doc",
              "https://docs.example.org:81/doc", "https://docs.example.org/doc\nnext",
              "https://docs.example.org/a b", "https://docs.example.org/"+"x"*2048]
        for key,values in (("sourceUrl0",urls),("sourceLocation0",["","   ","x"*501,"bad\x00data"])):
            for value in values:
                form=form_for(self.job,1,"approve")
                form[key]=value
                with self.subTest(key=key,value=value[:40]), self.assertRaises(ValueError):
                    edit_script(self.job,form,self.settings)
                self.assertEqual(version(self.job),baseline)
                self.assertFalse((self.job/"approval.json").exists())

    def test_limits_and_locked_source_identity(self):
        expected=read(self.job/"writing.json")
        base="https://docs.example.org/"
        url=base+"x"*(2048-len(base))
        form=form_for(self.job,0,"approve")
        form.update(dict(sourceUrl0=url,sourceLocation0="x"*500,sourceId0="other",sourceClaim0="New claim"))
        edit_script(self.job,form,self.settings)
        expected["claims"][0].update(url=url,location="x"*500)
        self.assertEqual(read(self.job/"writing.json"),expected)
        form=form_for(self.job,0)
        form["sourceUrl0"]="https://docs.example.org/different"
        with self.assertRaisesRegex(ValueError,"locked"):
            edit_script(self.job,form,self.settings)
        self.assertEqual(check_approval(self.job,self.settings),0)
        self.assertEqual(read(self.job/"writing.json"),expected)
