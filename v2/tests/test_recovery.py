"""Generic recovery, editor and account checks with no VPS state."""
from time import time
from copy import deepcopy
import unittest
from unittest.mock import patch
from agent import AgentRejected
from allowance import latest, public_window
from config import ROOT
from editor import submit
from jobs import read,write,status,check_approval
from script_check import review_script,apply_topic_reframes
from topic_fit import audience_reading
from production import prepare_script
from queue_view import activity
from test_owner import mocked_chain
from test_phase1 import Workspace
from worker import recover,resume_export,process,PreviewLayoutError
from writer import partition,draft


class Recovery(Workspace,unittest.TestCase):
    def test_final_topic_repair_is_checked_again_before_script_approval(self):
        for passes in (True,False):
            with self.subTest(passes=passes):
                job=submit(self.settings,dict(title='Can a queue recover?',intent='create',nonce=('a' if passes else 'b')*32))
                answers,invoke=mocked_chain(read(ROOT/'fixtures/topics.json')[3])
                prepare_script(job,self.settings,invoke)
                original=read(job/'writing.json')
                write(job/'editorial-before-polish.json',original)
                answers['script reviewer']=dict(decision='repair',hook=0,topicMatch=False,
                    reason='The ending moved to the next lesson',changes=['Restore the current takeaway'])
                answers['final editor']=dict(decision='approve',reason='Restore the current question',direction='Keep the example',
                    edits=[dict(id=original['beats'][-2]['id'],line='Verify the saved result before retrying.',stress='Verify')])
                failed=dict(matches=[False]*3,reasons=['Unanswered']*3)
                after=dict(matches=[passes]*3,reasons=['Checked the final takeaway']*3)
                with patch('script_check.compare_scope',side_effect=[failed,after]) as scope:
                    if passes:
                        review_script(job,self.settings,invoke)
                        check_approval(job,self.settings)
                        self.assertEqual(read(job/'writing.json')['beats'][-2]['line'],'Verify the saved result before retrying.')
                    else:
                        with self.assertRaisesRegex(ValueError,'Final editorial repair'):
                            review_script(job,self.settings,invoke)
                        self.assertFalse((job/'approval.json').exists())
                        self.assertEqual(read(job/'writing.json'),original)
                self.assertEqual(scope.call_count,2)

    def test_timing_editor_rejects_over_budget_copy_at_the_agent_boundary(self):
        from contracts import validate
        job=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/'fixtures/topics.json')[3])
        prepare_script(job,self.settings,invoke)
        original=read(job/'writing.json');proposal=deepcopy(answers['writer'])
        proposal['beats'][2]['line']=' '.join(['Long']*25)
        def editor(c,role,prompt,schema,check):
            if role=='writer':
                try:check(proposal)
                except ValueError as exc:raise ValueError('writer rejected twice: '+str(exc)) from exc
            self.assertEqual(role,'timing copy editor')
            self.assertIn('ownerBrief',prompt)
            response=dict(hooks=original['hooks'],lines=[b['line'] for b in original['beats'][1:-1]])
            invalid=deepcopy(response);invalid['lines'][0]=' '.join(['Long']*18)
            with self.assertRaises(ValueError):validate(schema,invalid)
            return check(response)
        context={k:original[k] for k in ('topicId','format','language','claims','diagram')}
        fixed=draft(self.settings,read(job/'brief.json'),context,['hook',*(['Example']*4),'CTA'],editor)
        self.assertEqual(fixed['claims'],original['claims'])

    def test_director_rejects_control_characters_before_accepting_the_plan(self):
        from storyboard import direct_lesson
        job=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/'fixtures/topics.json')[3])
        prepare_script(job,self.settings,invoke)
        invalid=deepcopy(answers['director'])
        invalid['instructions'][-1]['title']='Want to learn more?\n'
        def attempt(config,role,prompt,schema,check):
            with self.assertRaisesRegex(ValueError,'printable single-line'):
                check(invalid)
            return check(answers['director'])
        _,movie=direct_lesson(read(job/'brief.json'),read(job/'writing.json'),0,self.settings,attempt)
        self.assertNotIn('\n',movie['scenes'][-1]['title'])

    def test_release_retry_archives_invalid_plan_but_preserves_script_and_assets(self):
        from worker import retry_failed
        from storyboard import direct_lesson
        job=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/'fixtures/topics.json')[3])
        answers['script reviewer']=dict(decision='use',hook=0,topicMatch=True,reason='Clear',changes=[])
        prepare_script(job,self.settings,invoke)
        review_script(job,self.settings,invoke)
        direction,movie=direct_lesson(read(job/'brief.json'),read(job/'writing.json'),0,self.settings,invoke)
        movie['scenes'][-1]['title']='Learn more?\n'
        write(job/'scenes.json',movie)
        write(job/'direction.json',direction)
        write(job/'placements.json',dict(requirements={'sentinel':{}}))
        write(job/'stills-approval.json',dict(digest='old-checkpoint'))
        (job/'assets').mkdir()
        approval=read(job/'approval.json')
        status(job,'failed','Unprintable closing heading')
        retry_failed(job,self.settings)
        self.assertEqual(read(job/'state.json')['stage'],'queued')
        self.assertEqual(read(job/'approval.json'),approval)
        self.assertTrue((job/'assets').is_dir())
        self.assertFalse((job/'scenes.json').exists())
        archives=list((job/'release-retries').glob('*/scenes.json'))
        self.assertEqual(len(archives),1)
        self.assertEqual(read(archives[0]),movie)

    def test_release_retry_keeps_script_approval_and_prior_recovery_budget(self):
        from worker import retry_failed
        job=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/'fixtures/topics.json')[3])
        answers['script reviewer']=dict(decision='use',hook=0,topicMatch=True,reason='Clear',changes=[])
        prepare_script(job,self.settings,invoke)
        review_script(job,self.settings,invoke)
        approval=read(job/'approval.json')
        write(job/'recovery.json',dict(reason='Earlier failure',resume='queued'))
        status(job,'failed','Director failed')
        retry_failed(job,self.settings)
        self.assertEqual(read(job/'state.json')['stage'],'queued')
        self.assertEqual(read(job/'approval.json'),approval)
        self.assertEqual(read(job/'recovery.json')['reason'],'Earlier failure')
        check_approval(job,self.settings)

    def test_operator_release_retry_is_bounded_and_keeps_previous_failure(self):
        from worker import retry_failed
        job=self.automatic()
        _,invoke=mocked_chain(read(ROOT/'fixtures/topics.json')[3])
        prepare_script(job,self.settings,invoke)
        before=read(job/'writing.json')
        status(job,'failed','Saved failure from the prior release')
        retry_failed(job,self.settings)
        self.assertEqual(read(job/'state.json')['stage'],'script_check')
        self.assertEqual(read(job/'writing.json'),before)
        records=list((job/'release-retries').glob('*.json'))
        self.assertEqual(len(records),1)
        self.assertEqual(read(records[0])['previous']['message'],'Saved failure from the prior release')
        status(job,'failed','Still unresolved')
        with self.assertRaisesRegex(ValueError,'already retried'):
            retry_failed(job,self.settings)
        self.assertEqual(read(job/'state.json')['stage'],'failed')
        (job/'video.mp4').touch()
        with self.assertRaisesRegex(ValueError,'unexported'):
            retry_failed(job,self.settings)

    def test_release_retry_resumes_saved_research(self):
        from worker import retry_failed
        job=self.automatic()
        write(job/'research.json',dict(saved='source work'))
        status(job,'failed','Timing editor exceeded its word limit')
        retry_failed(job,self.settings)
        self.assertEqual(read(job/'state.json')['stage'],'writing')
        self.assertEqual(read(job/'research.json'),dict(saved='source work'))

    def test_release_retry_archives_source_hold(self):
        from worker import retry_failed
        other=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/'fixtures/topics.json')[3])
        prepare_script(other,self.settings,invoke)
        write(other/'editorial-hold.json',dict(message='Earlier source objection'))
        status(other,'rewrite','Earlier source objection')
        retry_failed(other,self.settings)
        self.assertEqual(read(other/'state.json')['stage'],'script_check')
        self.assertFalse((other/'editorial-hold.json').exists())
        archives=list((other/'release-retries').glob('*/editorial-hold.json'))
        self.assertEqual(len(archives),1)
        self.assertEqual(read(archives[0])['message'],'Earlier source objection')

    def test_distinct_unreadable_sources_get_bounded_fresh_passes_with_history(self):
        from source_retry import recover_unreadable_source
        from production import research_check
        job=self.automatic()
        blocked='https://docs.example.org/unreadable'
        available='https://docs.example.org/working'
        evidence=dict(focus='Example',gap='Gap',mustShow=[dict(concept='Example',claimIds=['S1']),
                     dict(concept='Result',claimIds=['S1'])],avoid='No guess',
                     claims=[dict(id='S1',claim='An example fact.',url=blocked,location='Body')])
        write(job/'research.json',evidence)
        write(job/'editorial-hold.json',dict(message='Source inaccessible'))
        write(job/'source-pages-example.json',dict(review=dict(pages=[
            dict(url=blocked,status='inaccessible'),dict(url=available,status='available')])))
        self.assertTrue(recover_unreadable_source(job,'Source inaccessible'))
        self.assertEqual(read(job/'state.json')['stage'],'researching')
        self.assertFalse((job/'research.json').exists())
        self.assertEqual(read(job/'source-retry-history/research.json'),evidence)
        self.assertEqual(read(job/'source-retry.json')['blocked'],[blocked])
        self.assertFalse(recover_unreadable_source(job,'Again'))
        new='https://docs.example.org/second-unreadable'
        write(job/'research.json',dict(saved='second draft'))
        write(job/'editorial-hold.json',dict(message='S1: source inaccessible'))
        write(job/'source-pages-second.json',dict(review=dict(pages=[dict(url=new,status='inaccessible')])))
        self.assertTrue(recover_unreadable_source(job,'S1: source inaccessible'))
        self.assertEqual(set(read(job/'source-retry.json')['blocked']),{blocked,new})
        self.assertEqual(read(job/'source-retry-history-2/research.json'),dict(saved='second draft'))
        self.assertFalse(recover_unreadable_source(job,'S1: source inaccessible'))
        for attempt in (3,4):
            newer=f'https://docs.example.org/unreadable-{attempt}'
            write(job/'research.json',dict(saved=f'draft {attempt}'))
            write(job/'editorial-hold.json',dict(message='S1: source inaccessible'))
            write(job/f'source-pages-{attempt}.json',dict(review=dict(pages=[dict(url=newer,status='inaccessible')])))
            self.assertEqual(recover_unreadable_source(job,'S1: source inaccessible'),attempt==3)
        self.assertEqual(read(job/'source-retry.json')['attempt'],3)
        with self.assertRaisesRegex(ValueError,'different public reference'):
            research_check(evidence,[blocked])
        evidence['claims'][0]['url']=available
        self.assertEqual(research_check(evidence,[blocked]),evidence)
        pdf='https://docs.example.org/unreadable.pdf'
        evidence['claims'][0]['url']='https://docs.example.org/another.pdf'
        with self.assertRaisesRegex(ValueError,'HTML or raw-text'):
            research_check(evidence,[pdf])
        self.assertEqual(research_check(evidence),evidence)

    def test_interrupted_source_archive_replays_before_any_agent_call(self):
        job=self.automatic()
        write(job/'research.json',dict(saved='old draft'))
        write(job/'source-retry.json',dict(blocked=['https://docs.example.org/old'],
                                          available=[],reason='Unreadable',completed=False))
        status(job,'script_check','Interrupted source archive')
        process(job,self.settings)
        self.assertEqual(read(job/'state.json')['stage'],'researching')
        self.assertEqual(read(job/'source-retry-history/research.json'),dict(saved='old draft'))
        self.assertTrue(read(job/'source-retry.json')['completed'])

    def test_distinct_topic_failure_gets_one_bounded_second_research_pass(self):
        from topic_retry import recover_topic_mismatch
        job=self.automatic()
        objection="Final editorial repair still does not answer the owner's topic. The example is too narrow."
        write(job/'research.json',dict(saved='narrow draft'))
        write(job/'editorial-hold.json',dict(message=objection))
        write(job/'source-retry.json',dict(blocked=['https://docs.example.org/unreadable'],
                                           available=[],reason='Earlier page failed',completed=True))
        self.assertTrue(recover_topic_mismatch(job,objection))
        self.assertEqual(read(job/'state.json')['stage'],'researching')
        self.assertEqual(read(job/'topic-retry-history/research.json'),dict(saved='narrow draft'))
        self.assertEqual(read(job/'source-retry.json')['blocked'],['https://docs.example.org/unreadable'])
        self.assertFalse(recover_topic_mismatch(job,objection))
        second="No clear opening answers the owner's topic at the same scope."
        write(job/'research.json',dict(saved='still too narrow'))
        write(job/'editorial-hold.json',dict(message=second))
        self.assertTrue(recover_topic_mismatch(job,second))
        self.assertEqual(read(job/'topic-retry-history-2/research.json'),dict(saved='still too narrow'))
        self.assertEqual(read(job/'topic-retry.json')['attempt'],2)
        self.assertFalse(recover_topic_mismatch(job,"Final editorial repair still does not answer the owner's topic. Third objection."))

    def test_interrupted_topic_archive_replays_before_any_agent_call(self):
        job=self.automatic()
        write(job/'research.json',dict(saved='old draft'))
        write(job/'topic-retry.json',dict(reason='Topic mismatch',completed=False))
        status(job,'script_check','Interrupted topic archive')
        process(job,self.settings)
        self.assertEqual(read(job/'state.json')['stage'],'researching')
        self.assertEqual(read(job/'topic-retry-history/research.json'),dict(saved='old draft'))
        self.assertTrue(read(job/'topic-retry.json')['completed'])

    def test_live_agent_validation_routes_overlong_line_to_editor_once(self):
        from agent import ask, AgentRejected, rejected_by
        from pathlib import Path
        from types import SimpleNamespace
        import json
        job=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        before=read(job/"writing.json")
        too_long=deepcopy(answers["writer"])
        too_long["beats"][2]["line"]=" ".join(["Long"]*20)
        correction=dict(hooks=before["hooks"],lines=[b["line"] for b in before["beats"][1:-1]])
        outputs=iter([too_long,too_long,correction])
        def reply(args,**options):
            Path(args[args.index("--output-last-message")+1]).write_text(json.dumps(next(outputs)))
            return SimpleNamespace(returncode=0)
        context={k:before[k] for k in ("topicId","format","language","claims","diagram")}
        with patch("agent.subprocess.run",side_effect=reply) as cli:
            fixed=draft(self.settings,read(job/"brief.json"),context,["hook",*(["Example"]*4),"CTA"],ask)
        self.assertEqual(cli.call_count,3)
        self.assertEqual(fixed["beats"],before["beats"])
        self.assertEqual(fixed["claims"],before["claims"])
        self.assertTrue(rejected_by("writer rejected after 2 attempt(s): timing","writer"))
        self.assertFalse(rejected_by(AgentRejected("director",2,"invalid"),"writer"))
        self.assertFalse(rejected_by("writer unavailable","writer"))

    def test_overlong_writer_gets_one_focused_edit_with_evidence_preserved(self):
        job=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        before=read(job/"writing.json")
        proposal=deepcopy(answers["writer"])
        proposal["hooks"][1]="Can this long opening ever fit into seven words?"
        proposal["beats"][2]["line"]=" ".join(["Long"]*23)
        roles=[]
        def edit(c,role,prompt,schema,check):
            roles.append(role)
            if role=="writer":
                try:check(proposal)
                except ValueError as error:raise ValueError("writer rejected twice: "+str(error)) from error
                self.fail("The invalid hook should be rejected")
            self.assertEqual(role,"timing copy editor")
            return check(dict(hooks=before["hooks"],lines=[b["line"] for b in before["beats"][1:-1]]))
        context={k:before[k] for k in ("topicId","format","language","claims","diagram")}
        result=draft(self.settings,read(job/"brief.json"),context,["hook",*(["Example"]*4),"CTA"],edit)
        self.assertEqual(roles,["writer","timing copy editor"])
        for key in ("claims","diagram","language","topicId"):
            self.assertEqual(result[key],before[key])
        self.assertEqual([b["claimIds"] for b in result["beats"]],[b["claimIds"] for b in before["beats"]])
        roles.clear()
        def fail(c,role,prompt,schema,check):
            if role=="writer":return edit(c,role,prompt,schema,check)
            roles.append(role)
            raise ValueError("timing copy editor rejected twice: sentence still too long")
        with self.assertRaisesRegex(ValueError,"timing copy editor rejected twice"):
            draft(self.settings,read(job/"brief.json"),context,["hook",*(["Example"]*4),"CTA"],fail)
        self.assertEqual(roles,["writer","timing copy editor"])

    def test_timing_editor_salvages_valid_copy_and_repairs_only_bad_fields(self):
        job=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        before=read(job/"writing.json")
        proposal=deepcopy(answers["writer"])
        proposal["beats"][2]["line"]=" ".join(["Long"]*23)
        proposal["hooks"][1]="Could this longer question still count as a short hook?"
        response=dict(hooks=deepcopy(before["hooks"]),lines=[b["line"] for b in before["beats"][1:-1]])
        response["hooks"][1]="Can this very long opening ever fit within seven spoken words?"
        roles=[]
        def edit(c,role,prompt,schema,check):
            roles.append(role)
            if role=="writer":
                try:check(proposal)
                except ValueError as error:raise AgentRejected(role,2,error) from error
            if role=="timing copy editor":
                raise AgentRejected(role,2,"hooks.1 exceeds seven words",response)
            self.assertEqual(role,"timing line editor")
            return check(dict(line=before["hooks"][1]))
        context={k:before[k] for k in ("topicId","format","language","claims","diagram")}
        result=draft(self.settings,read(job/"brief.json"),context,["hook",*(["Example"]*4),"CTA"],edit)
        self.assertEqual(roles,["writer","timing copy editor","timing line editor"])
        self.assertEqual(result["beats"],before["beats"])

    def test_final_editor_repairs_only_the_overlong_sentence(self):
        from script_check import finalize
        job=self.automatic()
        _,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        script=read(job/"writing.json")
        first,second=script["beats"][1:3]
        proposal=dict(decision="approve",reason="Keep the lesson",direction="No visual change",
                      edits=[dict(id=first["id"],line=first["line"],stress=first["stress"]),
                             dict(id=second["id"],line=" ".join(["Long"]*20),stress="Long")])
        roles=[]
        def answer(config,role,prompt,schema,check):
            roles.append(role)
            if role=="final editor":
                raise AgentRejected(role,2,"edits.1.line exceeds the word budget",proposal)
            self.assertEqual(role,"final line editor")
            return check(dict(line=second["line"],stress=second["stress"]))
        path,corrected=finalize(job,self.settings,script,dict(hook=0,changes=["Shorten the second line"]),answer)
        self.assertEqual(path.name,"final-editor.json")
        self.assertEqual(roles,["final editor","final line editor"])
        self.assertEqual(corrected["beats"],script["beats"])
        self.assertTrue((job/"final-proposal.json").exists())

    def test_final_line_editor_exhaustion_keeps_prior_valid_line_for_final_verification(self):
        from script_check import finalize
        job=self.automatic()
        _,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        script=read(job/"writing.json")
        beat=script["beats"][2]
        proposal=dict(decision="approve",reason="Clarify wording",direction="No visual change",
                      edits=[dict(id=beat["id"],line=" ".join(["Long"]*20),stress="Long")])
        def answer(config,role,prompt,schema,check):
            if role=="final editor":
                raise AgentRejected(role,2,"over word budget",proposal)
            self.assertEqual(role,"final line editor")
            raise AgentRejected(role,2,"still over word budget",dict(line=" ".join(["Long"]*20),stress="Long"))
        _,corrected=finalize(job,self.settings,script,dict(hook=0,changes=["Clarify the wording"]),answer)
        self.assertEqual(corrected["beats"],script["beats"])
        self.assertEqual(read(job/"final-line-fallback.json")["ids"],[beat["id"]])

    def test_script_reviewer_cannot_override_failed_blind_topic_scope(self):
        job=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        answers["topic scope critic"]=dict(matches=[False,False,False],reasons=["Only the example"]*3)
        answers["script reviewer"]=dict(decision="use",hook=0,topicMatch=True,
                                        reason="I think the example fits",changes=[])
        with self.assertRaisesRegex(ValueError,"blind topic comparison"):
            review_script(job,self.settings,invoke)
        self.assertFalse((job/"approval.json").exists())

    def test_blind_topic_reading_is_cached_by_spoken_lines(self):
        job=self.automatic()
        _,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        script=read(job/"writing.json")
        calls=[]
        def reader(config,role,prompt,schema,check):
            self.assertEqual(role,"blind audience reader")
            self.assertNotIn('"ownerRequest"',prompt)
            calls.append(prompt)
            return invoke(config,role,prompt,schema,check)
        audience_reading(job,self.settings,script,reader)
        audience_reading(job,self.settings,script,reader)
        altered=deepcopy(script)
        altered["beats"][1]["line"]+=" Today."
        audience_reading(job,self.settings,altered,reader)
        self.assertEqual(len(calls),2)

    def test_topic_drift_reframes_research_and_outline_before_approval(self):
        job=self.automatic()
        _,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        old=read(job/"writing.json")
        improved=deepcopy(old)
        improved["beats"][1].update(line="Engineer checks the risk before retrying.",stress="Engineer",
                                    groups=["Engineer checks the","risk before retrying."])
        evidence=read(job/"research.json")
        outline=read(job/"outline.json")
        brief=read(job/"brief.json")
        decisions=iter([False,True])
        def reviewer(config,role,prompt,schema,check):
            if role=="script reviewer":
                matched=next(decisions)
                return check(dict(decision="use" if matched else "repair",hook=0,
                                  topicMatch=matched,reason="Compare the owner brief",
                                  changes=[] if matched else ["Reconnect the example to the submitted subject"]))
            return invoke(config,role,prompt,schema,check)
        with patch("script_check.reframe_script",return_value=(evidence,outline,improved,brief)) as reframe:
            review_script(job,self.settings,reviewer)
        self.assertEqual(reframe.call_count,1)
        self.assertEqual(read(job/"writing.json")["beats"][1]["line"],improved["beats"][1]["line"])
        self.assertEqual(read(job/"state.json")["stage"],"queued")
        self.assertTrue((job/"editorial-original.json").is_file())
        self.assertEqual(check_approval(job,self.settings),0)

    def test_interrupted_topic_reframe_replays_the_complete_checkpoint(self):
        job=self.automatic()
        _,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        original=read(job/"writing.json")
        revised=deepcopy(original)
        revised["description"]="A revised topic-consistent story"
        checkpoint=dict(before=original,research=read(job/"research.json"),
                        outline=read(job/"outline.json"),writing=revised,brief=read(job/"brief.json"))
        write(job/"topic-reframe-0.json",checkpoint)
        write(job/"writing.json",dict(original,description="Incomplete update"))
        apply_topic_reframes(job)
        apply_topic_reframes(job)
        self.assertEqual(read(job/"writing.json"),revised)
        self.assertEqual(read(job/"editorial-original.json"),original)

    def test_app_is_pinned_and_only_the_selected_listing_enters_the_post(self):
        from dataclasses import replace
        from companions import recording_material
        from jobs import job_app
        from storyboard import direct_lesson
        link="https://play.google.com/store/apps/details?id=org.example.learning&hl=en"
        form=dict(title="What changed?",intent="create",nonce="4"*32,appName="Personal course",storeUrl=link)
        for value in ["http://play.google.com/store/apps/details?id=test.app",link+"&id=other.app",
                      link.replace("play.google.com","play.google.com.example.org"),"javascript:alert(1)"]:
            with self.assertRaises(ValueError):
                submit(self.settings,dict(form,storeUrl=value))
        job=submit(self.settings,form)
        self.login()
        data,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        data["script reviewer"]=dict(decision="use",topicMatch=True,reason="Pass",hook=0,changes=[])
        review_script(job,self.settings,invoke)
        defaults=replace(self.settings,app=dict(self.settings.app,name="Future app",storeUrl=""))
        chosen=replace(defaults,app=job_app(job,defaults))
        selected=check_approval(job,defaults)
        _,movie=direct_lesson(read(job/"brief.json"),read(job/"writing.json"),selected,chosen,invoke)
        self.assertEqual(movie["appName"],"Personal course")
        write(job/"scenes.json",movie)
        recording_material(job,defaults)
        self.assertEqual((job/"post.txt").read_text().splitlines()[-2:],["Personal course",link])
        self.assertNotEqual(job_app(self.automatic(),self.settings)["name"],movie["appName"])
        req=read(job/"request.json")
        req["app"]["name"]="Changed"
        write(job/"request.json",req)
        with self.assertRaisesRegex(ValueError,"changed"):
            check_approval(job,self.settings)

    def automatic(self):
        return submit(self.settings,dict(title="Why do loaves collapse?",intent="create",nonce="3"*32))

    def test_remaining_is_private_fresh_and_weekly(self):
        now=int(time())
        window=dict(windowDurationMins=10080,usedPercent=17,resetsAt=now+900)
        data=dict(rateLimits=dict(primary=dict(windowDurationMins=300,usedPercent=1),secondary=window),account="do not send")
        snap=public_window(data,now)
        self.assertEqual(snap,dict(remaining=83,reset=now+900,checked=now))
        write(self.settings.data/"weekly.json",dict(snap,user="example"))
        self.login()
        resp=self.client.get("/v3/api/allowance",base_url=self.base)
        self.assertEqual(resp.json,snap)
        write(self.settings.data/"weekly.json",dict(snap,checked=now-601))
        self.assertIsNone(latest(self.settings))
        window.update(usedPercent=True)
        self.assertIsNone(public_window(data,now))

    def test_no_carving_sentences_to_fit_caption_slots(self):
        for line in ["Aapki team agree kare toh pehle result aur phir wohi request check karein.",
                     "At 120 hertz, that comes to about eight milliseconds between refreshes.",
                     "What happens when a five word group ends with punctuation?"]:
            groups=partition(line.split())
            self.assertEqual(" ".join(groups),line)
            self.assertTrue(all(0<len(g.split())<=4 for g in groups))

    def test_correction_preserves_evidence_and_approval(self):
        job=self.automatic()
        data,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        before=read(job/"writing.json")
        replies=iter(["repair","repair","use"])
        def fake(c,role,prompt,schema,check):
            if role=="script reviewer":
                decision=next(replies)
                return check(dict(decision=decision,hook=0,topicMatch=True,reason="Review",changes=[] if decision=="use" else ["Finish the sentence"]))
            if role=="copy editor":
                return check(dict(lines=["Pehle ye dekhiye.","Long "*20,"Kya badla?","Dono results milaiye."],
                                  concise=["Dekhiye.","Ab phir se wohi kaam karte hain.","Badla?","Milaiye."]))
            return invoke(c,role,prompt,schema,check)
        review_script(job,self.settings,fake)
        actual=read(job/"writing.json")
        self.assertEqual(before["claims"],actual["claims"])
        self.assertEqual(actual["beats"][2]["line"],"Ab phir se wohi kaam karte hain.")
        self.assertEqual(check_approval(job,self.settings),0)
        self.assertEqual(len(list((self.settings.data/"jobs").iterdir())),1)

    def test_failed_rewrite_recovers_with_a_line_edit_and_fresh_review(self):
        job=self.automatic()
        _,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        before=read(job/"writing.json")
        write(job/"recovery.json",dict(stage="script_check",resume="script_check"))
        reason="writer rejected twice: Provide three distinct hooks of at most seven words"
        status(job,"failed",reason)
        self.assertTrue(recover(job,reason))
        self.assertFalse(recover(job,reason))
        calls=[]
        def fake(c,role,prompt,schema,check):
            if role in {"blind audience reader","topic scope critic","audience classifier","isolated opening reader","source verifier","source reader"}:
                return invoke(c,role,prompt,schema,check)
            calls.append(role)
            if role=="script reviewer":
                repair=len(calls)==1
                return check(dict(decision="repair" if repair else "use",hook=2,
                                  topicMatch=True,reason="Check",changes=["Clarify step-2"] if repair else []))
            self.assertEqual(role,"copy editor")
            lines=[b["line"] for b in before["beats"][1:-1]]
            lines[1]="Dono results alag hain."
            return check(dict(lines=lines,concise=lines))
        review_script(job,self.settings,fake)
        self.assertEqual(calls,["script reviewer","copy editor","script reviewer"])
        after=read(job/"writing.json")
        for k in ("hooks","claims","diagram"):
            self.assertEqual(before[k],after[k])
        self.assertEqual(before["beats"][-1],after["beats"][-1])
        self.assertEqual(check_approval(job,self.settings),2)
        self.assertFalse(recover(job,reason))

    def test_final_editor_can_correct_copy_but_cannot_approve_unsafe_claims(self):
        job=self.automatic()
        _,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        before=read(job/"writing.json")
        def fake(c,role,prompt,schema,check):
            if role=="script reviewer":
                return check(dict(decision="repair",hook=1,topicMatch=True,reason="Review",changes=["Narrow the claim"]))
            if role=="copy editor":
                lines=[b["line"] for b in before["beats"][1:-1]]
                return check(dict(lines=lines,concise=lines))
            if role=="final editor":
                return check(dict(decision=verdict,reason="Check the claim",direction="Show the example",
                           edits=[dict(id="step-2",line="Check the example again.",stress="example")]))
            return invoke(c,role,prompt,schema,check)
        verdict="unsafe"
        with self.assertRaisesRegex(ValueError,"Unresolved factual error"):
            review_script(job,self.settings,fake)
        self.assertFalse((job/"approval.json").exists())
        self.assertFalse((job/"video.mp4").exists())
        self.assertFalse((job/"final-editor.json").exists())
        self.assertEqual(read(job/"final-proposal.json")["result"]["decision"],"unsafe")
        verdict="approve"
        with self.assertRaisesRegex(ValueError,"Unresolved factual error"):
            review_script(job,self.settings,fake)
        # An explicit fresh request has its own budget. A restart cannot un-reject a proposal.
        job=submit(self.settings,dict(title="Why do loaves collapse?",intent="create",nonce="8"*32))
        prepare_script(job,self.settings,invoke)
        review_script(job,self.settings,fake)
        self.assertEqual(check_approval(job,self.settings),1)
        self.assertEqual(read(job/"approval.json")["reviewFile"],"final-editor.json")
        after=read(job/"writing.json")
        self.assertEqual(before["claims"],after["claims"])
        self.assertEqual(after["beats"][2]["line"],"Check the example again.")
        self.assertEqual(after["beats"][2]["claimIds"],before["beats"][2]["claimIds"])

    def test_recovery_is_bounded_and_does_not_rewrite_a_movie(self):
        job=self.automatic()
        status(job,"failed","copy")
        self.assertTrue(recover(job,"repair"))
        self.assertFalse(recover(job,"repair"))
        status(job,"failed","interrupted")
        self.assertFalse(resume_export(job,self.settings))
        write(job/"stills-approval.json",{})
        with patch("worker.check_previews"),patch("worker.check_render_approval"):
            self.assertTrue(resume_export(job,self.settings))
            status(job,"failed","again")
            self.assertFalse(resume_export(job,self.settings))
            (job/"video.mp4").write_bytes(b"existing")
            self.assertFalse(recover(job,"again"))
            self.assertFalse(resume_export(job,self.settings))

    def test_layout_can_recover_after_writing_retry_but_only_once(self):
        job=self.automatic()
        answers,invoke=mocked_chain(read(ROOT/"fixtures/topics.json")[3])
        prepare_script(job,self.settings,invoke)
        answers["script reviewer"]=dict(decision="use",hook=0,topicMatch=True,reason="Clear",changes=[])
        review_script(job,self.settings,invoke)
        from storyboard import compile_notes
        script=read(job/"writing.json")
        for note,beat in zip(answers["director"]["instructions"],script["beats"]):
            note["move"]["cue"]=beat["groups"][0]
        direction,movie=compile_notes(read(job/"brief.json"),script,0,self.settings,answers["director"])
        write(job/"scenes.json",movie)
        write(job/"direction.json",direction)
        write(job/"recovery.json",dict(stage="writing",reason="shorten a line"))
        before=read(job/"approval.json")
        target=movie["scenes"][2]
        frames=[s["start"]+e["offset"]+14 for s in movie["scenes"] for e in s["events"]]
        (job/"preflight").mkdir()
        write(job/"preflight/previews.json",[dict(frame=n) for n in frames[:3]])
        samples=[dict(frame=n,count=4,issues=[]) for n in [0,*frames]]
        for row in samples:
            if target["start"]<=row["frame"]<target["start"]+target["duration"]:
                row.update(issues=["presenter over text: Result"],repair="compact-presenter")
        write(job/"preflight/layout.json",samples)
        with patch("worker.run_renderer") as render,patch("worker.acquire"),patch("worker.finish") as encode:
            process(job,self.settings)
            self.assertEqual(read(job/"state.json")["stage"],"previewing")
            self.assertEqual(read(job/"presenter-reflow.json")["scenes"],[target["id"]])
            process(job,self.settings)
            self.assertEqual(read(job/"placements.json")["compactPresenters"],[target["id"]])
            self.assertEqual(read(job/"state.json")["stage"],"failed")
            self.assertEqual(render.call_count,2)
            encode.assert_not_called()
        self.assertEqual(before,read(job/"approval.json"))
        self.assertEqual(script,read(job/"writing.json"))
        self.assertEqual(read(job/"recovery.json")["stage"],"writing")

    def test_other_errors_never_trigger_a_presenter_retry(self):
        job=self.automatic()
        write(job/"approval.json",{})
        status(job,"previewing","Checking")
        actor=dict(frame=42,count=3,issues=["overlap"],repair="compact-presenter")
        for other in [dict(frame=10,count=3,issues=["overflow"]),
                      dict(frame=11,count=0,issues=["missing measurement"])]:
            self.assertFalse(recover(job,PreviewLayoutError([actor,other])))
        write(job/"approval.json",dict(previewFirst=True))
        self.assertFalse(recover(job,PreviewLayoutError([actor])))
        self.assertFalse((job/"presenter-reflow.json").exists())
        self.assertFalse((job/"recovery.json").exists())

    def test_all_titles_are_owned_and_display_once(self):
        self.login()
        job=self.automatic()
        folder=self.settings.data/"tests"/"examples"
        folder.mkdir(parents=True)
        write(folder/"matrix.json",{"x":job.name})
        page=self.client.get("/v3/videos",base_url=self.base).text
        self.assertIn("Why do loaves collapse?",page)
        self.assertNotIn("Studio tests",page)
        self.assertEqual(page.count("/jobs/"+job.name),1)
        self.assertEqual(activity(self.settings,job,read(job/"state.json"))["name"],"In queue")
