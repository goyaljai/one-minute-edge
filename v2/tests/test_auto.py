"""Exercise the same unattended path for both languages and a fresh subject."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from config import ROOT
from contracts import validate
from editor import submit
from jobs import read,check_approval
from production import prepare_script
from script_check import review_script
from storyboard import direct_lesson, directed_script
from timeline import compile_movie
from test_owner import mocked_chain
from test_phase1 import Workspace
from worker import work


class Flow(Workspace,unittest.TestCase):
    def test_force_views_require_one_subject_while_comparisons_keep_two(self):
        from storyboard import compile_notes
        topic=read(ROOT/"fixtures/topics.json")[3]
        job=submit(self.settings,dict(title=topic["title"],intent="create",nonce="6"*32))
        answers,invoke=mocked_chain(topic)
        prepare_script(job,self.settings,invoke)
        brief,writing=read(job/"brief.json"),read(job/"writing.json")
        visual=answers["director"]
        for beat,note in zip(writing["beats"],visual["instructions"]):note["move"]["cue"]=beat["groups"][0]
        visual["demonstrations"]=[dict(step,view="auto") for step in writing["diagram"]["steps"]]
        for view in ("balance","pivot","resolve","project","compensate"):
            step=visual["demonstrations"][0]
            step.update(view=view,target=writing["diagram"]["steps"][0]["target"])
            with self.assertRaisesRegex(ValueError,"one physical subject"):
                compile_notes(brief,writing,0,self.settings,visual)
            step["target"]=step["source"]
            direction,_=compile_notes(brief,writing,0,self.settings,visual)
            self.assertEqual(direction["placements"]["views"][writing["beats"][1]["id"]],view)
        visual["demonstrations"][0].update(view="auto",target=writing["diagram"]["steps"][0]["target"])
        direction,_=compile_notes(brief,writing,0,self.settings,visual)
        self.assertNotIn("views",direction["placements"])
        # A repaired relationship may no longer need auxiliary symbol artwork.
        subject=writing["diagram"]["props"][0]["slot"]
        for step in visual["demonstrations"]:step.update(source=subject,target=subject,view="balance")
        direction,movie=compile_notes(brief,writing,0,self.settings,visual)
        self.assertEqual([p["slot"] for p in movie["scenes"][0]["diagram"]["props"]],[subject])
        self.assertEqual({p["slot"] for p in direction["resources"] if p["kind"]=="prop"},{subject})
        visual["lead"]=subject
        for step in visual["demonstrations"]:step["target"]=writing["diagram"]["props"][1]["slot"]
        direction,normalized=compile_notes(brief,writing,0,self.settings,visual)
        self.assertEqual([s["line"] for s in normalized["scenes"]],[s["line"] for s in movie["scenes"]])
        self.assertTrue(all(r["source"]==r["target"]==subject for r in normalized["scenes"][0]["diagram"]["steps"]))

    def test_visual_correction_goes_to_director_without_rewriting_speech(self):
        from director import direct
        topic=read(ROOT/"fixtures/topics.json")[0]
        job=submit(self.settings,dict(title=topic["title"],intent="create",nonce="7"*32))
        answers,invoke=mocked_chain(topic)
        prepare_script(job,self.settings,invoke)
        before=read(job/"writing.json")
        change="Show the input and output together in step-2"
        answers["script reviewer"]=dict(decision="visual",hook=1,topicMatch=True,reason="Fix the diagram",changes=[change])
        review_script(job,self.settings,invoke)
        after=read(job/"writing.json")
        self.assertEqual(before,after)
        self.assertFalse((job/"editorial-original.json").exists())
        chosen=check_approval(job,self.settings)
        self.assertEqual(chosen,1)
        with patch("director.direct_lesson") as make_plan:
            direct(job,read(job/"brief.json"),after,chosen,self.settings)
            self.assertIn(change,make_plan.call_args.args[5])

    def test_measured_pace_decides_instead_of_the_conservative_writing_estimate(self):
        from timeline import NeedsRewrite, schedule
        topic=read(ROOT/"fixtures/topics.json")[1]
        job=submit(self.settings,dict(title=topic["title"],intent="create",nonce="8"*32))
        answers,invoke=mocked_chain(topic)
        line="One small change lets us compare the same two results without losing sight of the first one."
        self.assertEqual(len(line.split()),17)
        answers["writer"]["beats"][1].update(line=line,stress="compare",pause=.4)
        prepare_script(job,self.settings,invoke)
        script=read(job/"writing.json")
        self.assertEqual(script["beats"][1]["line"],line)
        self.assertEqual(schedule(script,0,2.3)[1][1],234)
        script["beats"][1]["pause"]=.65
        with self.assertRaisesRegex(NeedsRewrite,"step-1.*16 words"):
            schedule(script,0,2.3)

    def test_comparison_values_remain_tied_to_script(self):
        from storyboard import compile_notes
        topic=read(ROOT/"fixtures/topics.json")[3]
        job=submit(self.settings,dict(title=topic["title"],intent="create",nonce="b"*32))
        answers,invoke=mocked_chain(topic)
        prepare_script(job,self.settings,invoke)
        brief,writing=read(job/"brief.json"),read(job/"writing.json")
        visual=answers["director"]
        for line,note in zip(writing["beats"],visual["instructions"]):
            note["move"]["cue"]=line["groups"][0]
        visual["demonstrations"]=[dict(step,view="auto") for step in writing["diagram"]["steps"]]
        visual["demonstrations"][-1].update(view="compare",change="contrast")
        pair=visual["instructions"][-2]
        pair.update(detail="Earlier response",result="New response")
        direction,_=compile_notes(brief,writing,0,self.settings,visual)
        self.assertEqual(direction["placements"]["views"],{pair["id"]:"compare"})
        for bad in ["New response","Earlier response 61%"]:
            pair["detail"]=bad
            with self.assertRaises(ValueError):
                compile_notes(brief,writing,0,self.settings,visual)

    def test_twenty_bilingual_cases_plus_unrelated(self):
        subjects=read(ROOT/"fixtures/topics.json")+[
            dict(id=11,title="Why does bread rise?",required=["gas","dough"],
                 reject="Gas appears from nowhere",format="B",hook="Why does bread rise?")]
        for lang in ("hinglish","english"):
            for brief in subjects:
                with self.subTest(brief=brief['id'],lang=lang):
                    form=dict(title=brief["title"],language=lang,intent="create",
                              nonce=f"{brief['id']+100*(lang=='english'):032x}")
                    job=submit(self.settings,form)
                    outputs,invoke=mocked_chain(brief)
                    if lang=="english":
                        copy=outputs["writer"]
                        copy["hooks"][0]="What changed here?"
                        copy["beats"][0].update(line=copy["hooks"][0],stress="What")
                        copy["beats"][-1].update(line="Download the app from the Play Store.",stress="app")
                    outputs["script reviewer"]=dict(hook=0,decision="use",topicMatch=True,reason="Specific and grounded",changes=[])
                    prepare_script(job,self.settings,invoke)
                    self.assertEqual(read(job/"state.json")["stage"],"script_check")
                    review_script(job,self.settings,invoke)
                    self.assertEqual(read(job/"approval.json")["reviewedBy"],"independent-script-reviewer")
                    self.assertEqual(read(job/"state.json")["stage"],"queued")
                    script=read(job/"writing.json")
                    self.assertEqual(script["language"],lang)
                    for line,note in zip(script["beats"],outputs["director"]["instructions"]):
                        note["move"]["cue"]=line["groups"][0]
                    visual=outputs["director"]
                    visual["intent"]={s["id"]:dict(subject="mechanism",concept=s["id"],initial="initial reading",
                        action="move a part",result="show the new reading",evidence="changed reading",
                        holdFrames=18,view="native",direction="none",tags=[]) for s in script["beats"]}
                    visual["performance"]=dict(scene="step-2",art=dict(subject="Lift a finger",style="Hold",tags=["lift","hand"]))
                    visual["diagram"]=dict(scene="step-3",art=dict(subject="Two objects",style="Ink",tags=["draw","pairs"]))
                    visual["demonstrations"]=[dict(step,view="auto") for step in script["diagram"]["steps"]]
                    visual["demonstrations"][0]["view"]="detail"
                    visual["demonstrations"][1]["outcome"]="Result checked"
                    selected=check_approval(job,self.settings)
                    direction,movie=direct_lesson(read(job/"brief.json"),script,selected,self.settings,invoke,commissions=True)
                    self.assertEqual(movie["scenes"][2]["diagram"]["steps"][1]["outcome"],"Result checked")
                    self.assertEqual(direction["placements"]["views"],{"step-1":"detail"})
                    self.assertEqual(script["diagram"]["steps"][1]["outcome"],"Example")
                    self.assertEqual(movie,compile_movie(read(job/"brief.json"),directed_script(script,direction),
                                                        selected,self.settings.wps,self.settings.app["name"]))
                    direction["demonstrations"][1]["outcome"]="Result 18 ms"
                    with self.assertRaisesRegex(ValueError,"final line"):
                        directed_script(script,direction)
                    self.assertEqual(movie["topic"],brief["title"])
                    self.assertEqual(movie["scenes"][-1]["duration"],150)
                    self.assertTrue(all("move" in s for s in movie["scenes"]))

    def test_repair_is_before_render_and_bounded(self):
        subject=read(ROOT/"fixtures/topics.json")[5]
        job=submit(self.settings,dict(title=subject["title"],intent="create",nonce="9"*32))
        outputs,fake=mocked_chain(subject)
        prepare_script(job,self.settings,fake)
        calls=[]
        def review(config,role,prompt,schema,check):
            if role in {"blind audience reader","topic scope critic","audience classifier","isolated opening reader","source verifier","source reader"}:
                return fake(config,role,prompt,schema,check)
            calls.append(role)
            if role=="script reviewer":
                return check(dict(decision="repair" if len(calls)==1 else "use",reason="Source",
                                  changes=["Correct the example"] if len(calls)==1 else [],hook=1,topicMatch=True))
            outputs["writer"]["description"]="New example"
            return fake(config,role,prompt,schema,check)
        review_script(job,self.settings,review)
        self.assertEqual(calls,["script reviewer","writer","script reviewer"])
        self.assertEqual(check_approval(job,self.settings),1)
        self.assertTrue((job/"editorial-original.json").exists())
        self.assertFalse((job/"video.mp4").exists())

    def test_measured_display_and_refresh_intervals_are_separate(self):
        from timeline import verify_illustration
        trace=read(ROOT/"fixtures/android.json")["diagram"]
        verify_illustration(trace,["Compare the expected and actual frames for missed deadlines."])
        for line in ("120 Hz deadline?", "It missed a deadline of 8.3 ms", "The refresh deadline passed"):
            with self.assertRaises(ValueError):
                verify_illustration(trace,[line])

    def test_private_owner_ticket_is_scoped_and_single_use(self):
        from dataclasses import replace
        from app import create_app
        from pairing import ticket
        import re
        cfg=replace(self.settings,prefix="/v3/owner")
        base="https://studio.test"
        start=cfg.prefix+"/"
        c=create_app(cfg).test_client()
        secret=ticket(cfg)
        def login(client,key):
            r=client.get(start,base_url=base)
            self.assertIn("Path=/v3/owner",r.headers["Set-Cookie"])
            csrf=re.search('name="csrf" value="([^"]+)"',r.text)[1]
            return client.post(start+"session",data=dict(csrf=csrf,pair=key),base_url=base)
        self.assertEqual(login(c,secret).status_code,303)
        self.assertEqual(login(create_app(cfg).test_client(),secret).status_code,401)
        self.assertIn("Create video",c.get(start,base_url=base).text)
        self.assertEqual(c.get('/v3/',base_url=base).status_code,404)
        with self.assertRaises(ValueError):
            ticket(replace(cfg,preview="d"*32))
