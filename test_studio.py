import unittest, tempfile, copy, time, json, os, subprocess
from pathlib import Path
from unittest.mock import patch
import media, worker, studio, codex_quota
import cinema, render, mix, listening

class Contracts(unittest.TestCase):
    def test_artist_restores_approved_prop_when_wide_shot_is_left_empty(self):
        shots=[{'camera_mode':'wide','prop':'none','scene':{'prop':'none'}},
               {'camera_mode':'presenter','prop':'none'}]
        beats=[{'prop':'phone'},{'prop':'none','camera_mode':'presenter'}]
        props,blockers=worker.resolve_artist_props(shots,beats,['none','none'])
        self.assertEqual(props,['phone','none'])
        self.assertEqual(blockers,[])
        props,blockers=worker.resolve_artist_props([shots[0]],[{'prop':'none'}],['none'])
        self.assertTrue(blockers)
    def test_visual_adapter_failure_identifies_invalid_scene_field(self):
        error=b'ZodError: [{"message":"String must contain at most 24 character(s)","path":["scenes",6,"artifact","id"]}]\n at parse'
        self.assertEqual(worker.visual_adapter_issue(error),
                         'scenes.6.artifact.id: String must contain at most 24 character(s)')
        self.assertEqual(worker.visual_adapter_issue('Error: EACCES: permission denied'),
                         'EACCES: permission denied')
    def test_codex_weekly_usage_selects_real_week_window_without_account_details(self):
        data={'accountId':'private','rateLimits':{
            'primary':{'windowDurationMins':300,'usedPercent':80,'resetsAt':1100},
            'secondary':{'windowDurationMins':10080,'usedPercent':42,'resetsAt':1900}}}
        self.assertEqual(codex_quota.weekly_window(data,now=1000),
                         {'status':'ready','remainingPercent':58,'resetsAt':1900,'checkedAt':1000})
        self.assertEqual(codex_quota.weekly_window({'rateLimits':{'primary':data['rateLimits']['primary']}},now=1000),
                         {'status':'unavailable'})

    def test_nonessential_director_question_keeps_complete_handoff(self):
        response={'status':'needs_user_input','handoff':{'shots':[{'screen':'A'}]},
                  'questions':[{'question':'Should I pad the approved recording?'}]}
        self.assertTrue(worker.defaulted_handoff('director',response,[]))
        self.assertFalse(worker.defaulted_handoff('director',response,response['questions']))
        self.assertFalse(worker.defaulted_handoff('intake',response,[]))
        self.assertFalse(worker.defaulted_handoff('director',{**response,'handoff':{}},[]))

    def test_complete_text_source_review_requires_a_shared_input_and_output(self):
        review={'findings':[{'evidence':'The complete source excerpt is missing from the demonstration.'},
                            {'repair':'Keep the same input beside a readable sample result.'}]}
        self.assertTrue(worker.needs_source_result_proof(review))
        self.assertFalse(worker.has_source_result_proof({'scenes':[{'diagram':{'labels':['Source','Result']}}]}))
        self.assertFalse(worker.has_source_result_proof({'scenes':[{'artifact':{'id':'A','phase':'output'}}]}))
        self.assertTrue(worker.has_source_result_proof({'scenes':[{'artifact':{'id':'A','phase':'processing'}},
                                                                {'artifact':{'id':'A','phase':'output'}}]}))
        self.assertFalse(worker.has_source_result_proof({'scenes':[{'artifact':{'id':'A','phase':'input'}},
                                                                 {'artifact':{'id':'B','phase':'output'}}]}))
        self.assertFalse(worker.needs_source_result_proof({'findings':[{'evidence':'The rotor spins backward.'}]}))
        self.assertTrue(worker.needs_source_result_proof({'findings':[{'evidence':'The source excerpt is visible, but the summary never shows a separate output artifact.'}]}))
        early={'findings':[{'evidence':'The sample bullet is already visible before the first result word.'}]}
        self.assertTrue(worker.needs_delayed_artifact_result(early))
        self.assertFalse(worker.has_delayed_artifact_result({'scenes':[{'artifact':{'phase':'output'}}]}))
        self.assertTrue(worker.has_delayed_artifact_result({'scenes':[{'artifact':{'phase':'output','revealCue':49}}]}))
        self.assertFalse(worker.has_visible_interactive_controls({'scenes':[{'artifact':{'id':'A'},'diagram':{'control':'Send'}}]}))
        self.assertTrue(worker.has_visible_interactive_controls({'scenes':[{'artifact':{'id':'A','phase':'output','revealCue':64},'diagram':{'control':'Summarize','controlDisabled':True,'presses':[]}}]}))
        self.assertTrue(worker.has_visible_interactive_controls({'scenes':[{'artifact':{'id':'A','phase':'output','revealCue':64},'diagram':{'control':'Summarize','presses':[15]}}]}))
        self.assertFalse(worker.has_visible_interactive_controls({'scenes':[{'artifact':{'id':'A','phase':'output','revealCue':64},'diagram':{'control':'Summarize','presses':[64]}}]}))
        self.assertTrue(worker.has_visible_interactive_controls({'scenes':[{'artifact':{'id':'A'},'diagram':{'labels':['Input','Output']}}]}))
        small={'findings':[{'evidence':'The source article and sample result are too small at phone size.'}]}
        self.assertTrue(worker.needs_large_text_views(small))
        self.assertTrue(worker.needs_large_text_views({'findings':[{'evidence':'The article and sample bullet use very small type.'}]}))
        self.assertTrue(worker.needs_large_text_views({'findings':[{'evidence':'The source text and sample result sit in narrow cards; the type is 8 px high.'}]}))
        unrelated={'findings':[{'evidence':'The route marker is small and the source relationship is unclear.'},
                               {'evidence':'The result card drops the server condition.'}]}
        self.assertFalse(worker.needs_large_text_views(unrelated))
        route={'findings':[{'evidence':'The small route does not show which source supplies the screen result.',
                            'repair':'Connect the cache record to the screen at the measured word.'}]}
        self.assertFalse(worker.needs_large_text_views(route))
        self.assertFalse(worker.has_large_text_views({'scenes':[{'artifact':{'view':'pair'}}]}))
        self.assertTrue(worker.has_large_text_views({'scenes':[{'artifact':{'view':'source'}},
                                                               {'artifact':{'view':'result'}}]}))

    def test_narration_scope_mismatch_repairs_teaching_payoff_before_opening(self):
        beats=[{'text':'Are developers ready for local AI?'},
               {'text':'Run one offline test.'},{'text':'Measure memory and latency.'},
               {'text':'Download the app.'}]
        verdict={'approved':False,'answer_beat':1,'findings':[{'beat':0,'repair':'The test does not establish readiness.'}]}
        targeted=worker.narration_payoff_findings(verdict,beats)
        self.assertEqual(targeted[0]['beat'],2)
        self.assertIn('criterion',targeted[0]['repair'])
        verdict['findings']=[{'beat':2,'repair':'A result condition is missing.'}]
        self.assertEqual(worker.narration_payoff_findings(verdict,beats),verdict['findings'])

    def test_rejected_narration_retries_from_its_accepted_story(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            for name in ('story.json','research.json','audio-direction.json'):
                studio.write(p/name,{})
            studio.write(p/'narration-review.json',{'approved':False})
            info={'stage':'critic','status':'quality_blocked','script_retry':8}
            self.assertTrue(studio.can_resume_narration(p,info))
            studio.restart_script(p,info,'The answer does not resolve the question.')
            self.assertTrue((p/'story.json').exists())
            self.assertTrue((p/'narration-retry.json').exists())
            self.assertEqual(info['payoff_retry'],1)
            self.assertEqual(info['status'],'queued')

    def test_spoken_repair_cache_changes_with_finding_and_actual_line(self):
        key=worker.speech_repair_key('payoff',[{'beat':2,'repair':'Name the condition'}],[2],['Original'])
        self.assertNotEqual(key,worker.speech_repair_key('payoff',[{'beat':2,'repair':'Name the condition'}],[2],['Revised']))
        self.assertNotEqual(key,worker.speech_repair_key('payoff',[{'beat':2,'repair':'Name the exception'}],[2],['Original']))

    def test_artifact_preflight_exposes_hidden_control_small_result_and_early_reveal(self):
        from visual.quality import text_artifact_findings
        plan={'fps':30,'height':1920,'scenes':[
            {'frames':90,'artifact':{'id':'A','phase':'input'},'diagram':{'control':'Summarize'}},
            {'frames':120,'artifact':{'id':'A','phase':'output','outputText':'A full sample sentence that needs several readable lines.'},
             'diagram':{'states':[{'frame':0,'accents':['blue','blue']},{'frame':35,'accents':['blue','mint']}]}}]}
        findings=text_artifact_findings(plan)
        self.assertEqual(len(findings),3)
        self.assertIn('hiding',findings[0]['evidence'])
        plan['scenes'][0].pop('artifact')
        plan['scenes'][1]['artifact'].update(view='result',revealCue=35)
        self.assertEqual(text_artifact_findings(plan),[])
        plan['scenes'][1]['artifact'].update(view='compare')
        plan['scenes'][1]['diagram']['cue']=57
        self.assertIn('comparison condition',text_artifact_findings(plan)[0]['evidence'])
        plan['scenes'][1]['artifact']['compareCue']=57
        self.assertEqual(text_artifact_findings(plan),[])
        plan['scenes'][1]['diagram'].update(control='Summarize',controlDisabled=True,presses=[])
        self.assertEqual(text_artifact_findings(plan),[])
        plan['scenes'][1]['diagram']['presses']=[20]
        self.assertIn('hiding',text_artifact_findings(plan)[0]['evidence'])

    def test_text_transformation_requires_visible_output_after_input(self):
        from visual.quality import text_artifact_findings
        plan={'fps':30,'height':1920,'scenes':[
            {'frames':90,'artifact':{'id':'A','phase':'input','sourceText':'Tuesday','outputText':'Thursday'}},
            {'frames':90,'diagram':{'control':'Summarize'}},
            {'frames':90,'diagram':{'labels':['Expected Thursday','Example Thursday']}}]}
        findings=text_artifact_findings(plan)
        self.assertEqual(len(findings),1)
        self.assertIn('completed output',findings[0]['evidence'])
        self.assertTrue(worker.needs_source_result_proof({'findings':findings}))
        plan['scenes'][2]['artifact']={'id':'A','phase':'output','sourceText':'Tuesday',
                                      'outputText':'Thursday','view':'result','revealCue':25}
        self.assertEqual(text_artifact_findings(plan),[])

    def test_input_artifact_waits_for_timed_setup_states(self):
        from visual.quality import text_artifact_findings
        plan={'fps':30,'height':1920,'scenes':[
            {'frames':90,'diagram':{'states':[{'frame':15,'rows':['First']},{'frame':45,'rows':['Ready']}]},
             'artifact':{'id':'A','phase':'input','sourceText':'Input','outputText':'Result','revealCue':30}},
            {'frames':90,'artifact':{'id':'A','phase':'output','sourceText':'Input','outputText':'Result','revealCue':20,'view':'result'}}]}
        self.assertIn('timed setup states',text_artifact_findings(plan)[0]['evidence'])
        plan['scenes'][0]['artifact']['revealCue']=45
        self.assertEqual(text_artifact_findings(plan),[])

    def test_prepress_text_does_not_flash_for_six_frames(self):
        from visual.quality import transient_prepress_findings
        scene={'frames':170,'diagram':{'control':'Summarize','presses':[137],
              'states':[{'frame':30,'rows':['Reader','AVAILABLE']},
                        {'frame':123,'rows':['Reader','Airplane on • Wi-Fi off']},
                        {'frame':131,'rows':['Reader','Ready for offline test']},
                        {'frame':137,'rows':['Reader','Preparing saved article']}]}}
        plan={'fps':30,'scenes':[scene]}
        self.assertEqual(len(transient_prepress_findings(plan)),1)
        scene['diagram']['states'].pop(2)
        self.assertEqual(transient_prepress_findings(plan),[])

    def test_unstaged_core_demonstration_is_sent_back_to_director(self):
        shots=[{'prop':'phone'} for _ in range(8)]
        self.assertEqual(worker.unstaged_core_shots(shots),[3,4,5])
        shots[4]['scene']={'mode':'single','rows':['Input','Output']}
        self.assertEqual(worker.unstaged_core_shots(shots),[])
        self.assertEqual(worker.unstaged_core_shots([{'prop':'phone'} for _ in range(4)]),[])

    def test_silent_direction_rejects_repeated_static_labels(self):
        shots=[{'prop':'phone','scene':{'mode':'single','rows':['Action','Result']}} for _ in range(8)]
        self.assertEqual(worker.repetitive_silent_shots(shots),[2,3,4,5])
        shots[2]['scene']={'mode':'cards','rows':['Offline','Pending'],
                           'rows_after':['Offline','Saved'],'change_word':2}
        shots[4]['scene']={'artifact':{'id':'note','phase':'output'}}
        self.assertEqual(worker.repetitive_silent_shots(shots),[])
        shots=[{'prop':'none','scene':{}}]+[
            {'prop':'phone','scene':{'mode':'cards','surface':'device','rows':['Prompt','Pending'],
                                     'state_sequence':[{'word':1,'rows':['Prompt','Result']}] }},
            {'prop':'path','scene':{'mode':'single','steps':[{'label':'Input'},{'label':'Result'}]}},
            *[{'prop':'book','scene':{'mode':'cards','surface':surface,'rows':['Field','Check'],
                                     'state_sequence':[{'word':2,'rows':['Field','Result']}]}}
              for surface in ('document','diagnostic','document')],
            {'prop':'none','scene':{}}]
        self.assertEqual(worker.repetitive_silent_shots(shots),[4])
        text_only=[{'prop':'none','scene':{}}]+[
            {'prop':'book','scene':{'surface':'document','steps':[
                {'label':'Preparing','word':0},{'label':'Prepared','word':2}]}}
            for _ in range(4)]+[{'prop':'none','scene':{}}]
        self.assertEqual(worker.repetitive_silent_shots(text_only),[2,3])

    def test_explicit_video_duration_is_distinct_from_topic_numbers(self):
        self.assertEqual(worker.requested_duration_window('Create a 45–50 second video about 166 runs'),(45,50))
        self.assertEqual(worker.requested_duration_window('Make a 30 to 45 sec explainer'),(30,45))
        self.assertEqual(worker.requested_duration_window('Make a 60–75 second explainer'),(60,75))
        self.assertIsNone(worker.requested_duration_window('Compare 40 results across 8 hours'))
        self.assertIsNone(worker.requested_duration_window('A 75–90 second video exceeds the reel limit'))

    def test_silent_runtime_allows_natural_pace_through_75_seconds(self):
        story={'beats':[{'text':'Why did the save succeed?'},
                        {'text':' '.join(['Inspect the cache and the fresh read.']*18)},
                        {'text':'Want more content like this? Download the app.'}]}
        self.assertGreater(worker.validate_silent_runtime(story),60)
        story['beats'][1]['text']=' '.join(['Inspect the cache and the fresh read.']*22)
        with self.assertRaisesRegex(ValueError,'video limit is 75s'):
            worker.validate_silent_runtime(story)

    def test_silent_script_retry_discards_only_stale_pre_render_visuals(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            for name in ('story.json','storyboard.json','visual-overrides.json',
                         'plan.json','visual-ready.json','research.json'):
                studio.write(p/name,{})
            info={'silent':True,'stage':'writer','status':'quality_blocked'}
            studio.restart_script(p,info,'Revise the explanation')
            self.assertEqual(info['script_retry'],1)
            self.assertTrue((p/'research.json').exists())
            self.assertFalse((p/'storyboard.json').exists())
            self.assertFalse((p/'visual-overrides.json').exists())
            self.assertFalse((p/'plan.json').exists())

    def test_long_video_request_is_not_silently_converted_to_a_short(self):
        self.assertEqual(studio.long_output_request_seconds('Give me 10 hours of video on drones.'),36000)
        self.assertEqual(studio.long_output_request_seconds('Create a 90-minute video on drones.'),5400)
        self.assertEqual(studio.long_output_request_seconds('I want a video 1.5 hours long.'),5400)
        self.assertIsNone(studio.long_output_request_seconds('Make a short video about my 10 hours of experiments.'))
        self.assertIsNone(studio.long_output_request_seconds('Summarize 10 hours of video in a short Reel.'))

    def test_measured_duration_retry_reuses_verified_voice_without_padding(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            studio.write(p/'packet.json',{'topic':'Make a 45–50 second video about 166 runs',
                                          'visual':'reel','discovery':True})
            story={'beats':[{'text':'First question?'},{'text':'The useful explanation goes here.'},
                            {'text':'See you next time.'}]}
            studio.write(p/'story.json',story)
            for name in ('research.json','audio-direction.json'):studio.write(p/name,{})
            studio.write(p/'audio.json',{'duration':40})
            studio.write(p/'storyboard.json',[{'start_frame':0,'end_frame':100},
                                             {'start_frame':100,'end_frame':1100},
                                             {'start_frame':1100,'end_frame':1200}])
            studio.write(p/'speech-check.json',{'verified':True})
            info={'stage':'critic','status':'quality_blocked','script_retry':8}
            repair=studio.duration_repair_context(p,info)
            self.assertEqual(repair['preferred_window'],[45,50])
            self.assertEqual(repair['mode'],'review_measured')
            self.assertTrue(studio.can_resume_duration(p,info))
            studio.restart_script(p,info,'The measured video is too short.')
            self.assertEqual(info['duration_retry'],1)
            self.assertEqual(studio.read(p/'duration-retry.json'),repair)
            self.assertEqual(studio.read(p/'story.json'),story)
            self.assertFalse(studio.can_resume_duration(p,{'stage':'critic','duration_retry':2}))
            studio.write(p/'critic-measured.json',{'approved':False,'findings':['Missing teaching step']})
            self.assertFalse(studio.can_resume_duration(p,{'stage':'critic'}))

    def test_director_retry_keeps_verified_audio_and_story(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            for name in ('story.json','research.json','audio-direction.json','audio.json'):
                studio.write(p/name,{'accepted':True})
            studio.write(p/'speech-check.json',{'verified':True})
            info={'stage':'director','status':'quality_blocked','script_retry':8}
            self.assertTrue(studio.can_resume_production(p,info))
            studio.restart_script(p,info,'An optional question blocked the shot list.')
            self.assertEqual(info['production_retry'],1)
            self.assertEqual(info['status'],'queued')
            self.assertTrue((p/'production-retry.json').exists())
            self.assertTrue((p/'story.json').exists())
            self.assertTrue((p/'audio.json').exists())
            self.assertFalse(studio.can_resume_production(p,{'stage':'director','production_retry':2}))

    def test_automatic_repairs_share_a_two_cut_and_active_time_budget(self):
        with patch('studio.time.time',return_value=1000):
            fresh={'status':'running','production_started':900,'episode_processing_used':120}
            self.assertEqual(studio.processing_used(fresh),220)
            self.assertEqual(studio.remaining_episode_seconds(fresh),2480)
            self.assertTrue(studio.automatic_budget_available(fresh))
            self.assertTrue(studio.automatic_budget_available({**fresh,'auto_repair_count':2}))
            self.assertFalse(studio.automatic_budget_available({**fresh,'auto_repair_count':3}))
            self.assertFalse(studio.automatic_budget_available({**fresh,'episode_processing_used':2700}))
            finished={**fresh,'status':'quality_blocked','production_finished':920,'updated':999}
            self.assertEqual(studio.processing_used(finished),140)
            self.assertEqual(studio.processing_used({**finished,'updated':1200}),140)

    def test_visual_pause_shifts_audio_and_subtitles_without_changing_source(self):
        import wave
        from visual.pacing import prepare_pause
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            original=bytes([7,0])*300
            with wave.open(str(root/'mix.wav'),'wb') as audio:
                audio.setparams((1,2,300,0,'NONE','not compressed'))
                audio.writeframes(original)
            timing={'captions':[{'start':.1,'end':.5,'text':'First'},
                                {'start':.6,'end':.9,'text':'Second'}],
                    'subtitle_cues':[{'start':.6,'end':.9,'text':'Second','words':[
                        {'start':.6,'end':.9,'text':'Second'}]}],
                    'speech':[{'start_frame':0,'end_frame':15,'words':[]},
                              {'start_frame':15,'end_frame':30,'words':[]}]}
            def captions(path,story):
                (path/'timing.json').write_text(json.dumps(timing))
            plan={'scenes':[{'frames':27,'pauseAfterFrames':12},{'frames':15}]}
            with patch('media.write_captions',side_effect=captions):
                self.assertTrue(prepare_pause(root,plan,{}))
                self.assertTrue(prepare_pause(root,plan,{}))
            with wave.open(str(root/'dialogue.wav'),'rb') as audio:
                self.assertEqual(audio.getnframes(),420)
                data=audio.readframes(420)
            self.assertEqual(data[300:540],bytes(240))
            self.assertEqual((root/'mix.wav').stat().st_size,44+len(original))
            shifted=json.loads((root/'timing.json').read_text())
            self.assertEqual(shifted['speech'][1]['start_frame'],27)
            self.assertEqual(shifted['captions'][1]['start'],1.0)
            self.assertIn('00:00:01,000', (root/'subtitles.srt').read_text())

    def test_second_cut_pause_uses_original_mix_once(self):
        import wave
        from visual.pacing import prepare_revision_audio
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            revised=root/'visual-revision'
            revised.mkdir()
            with wave.open(str(root/'mix.wav'),'wb') as audio:
                audio.setparams((1,2,300,0,'NONE','not compressed'))
                audio.writeframes(bytes([7,0])*300)
            (root/'dialogue.wav').write_bytes(b'prior paused take')
            plan={'scenes':[{'frames':27,'pauseAfterFrames':12},{'frames':15}]}
            def captions(path,story):
                (path/'timing.json').write_text(json.dumps({'captions':[],'speech':[]}))
            with patch('media.write_captions',side_effect=captions):
                self.assertTrue(prepare_revision_audio(root,revised,plan,{}))
            with wave.open(str(revised/'dialogue.wav'),'rb') as audio:
                self.assertEqual(audio.getnframes(),420)
            plain=root/'plain-revision'
            plain.mkdir()
            self.assertFalse(prepare_revision_audio(root,plain,{'scenes':[{'frames':15}]},{}))
            self.assertEqual((plain/'dialogue.wav').read_bytes(),b'prior paused take')

    def test_failed_visual_repair_can_keep_a_checked_source_cut(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            parent=root/('a'*32)
            parent.mkdir()
            (parent/'cut1.mp4').write_bytes(b'video')
            (parent/'checks1.json').write_text('{}')
            with patch.object(worker,'RUNS',root):
                self.assertTrue(worker.checked_source_cut({'source':parent.name}))
                (parent/'checks1.json').unlink()
                self.assertFalse(worker.checked_source_cut({'source':parent.name}))

    def test_visual_pause_qa_exempts_only_the_short_planned_hold(self):
        from visual.quality import classify_visual_pauses
        plan={'fps':30,'scenes':[{'frames':108},{'frames':174,'pauseAfterFrames':21},
                                 {'frames':100}]}
        audio={'silences':[(8.46,9.56),(12.0,13.7)]}
        checked=classify_visual_pauses(audio,plan)
        self.assertEqual(checked['intentional_visual_pauses'],[(8.46,9.56)])
        self.assertEqual(checked['silences'],[(12.0,13.7)])

    def test_visual_pause_qa_accepts_natural_tail_around_planned_result_hold(self):
        from visual.quality import classify_visual_pauses
        plan={'fps':30,'scenes':[{'frames':1105,'pauseAfterFrames':12,
                    'words':[{'end':35.93}]},
                    {'frames':150,'words':[{'start':.16}]}]}
        checked=classify_visual_pauses({'silences':[(35.88,36.98),(37.7,39.1)]},plan)
        self.assertEqual(checked['intentional_visual_pauses'],[(35.88,36.98)])
        self.assertEqual(checked['silences'],[(37.7,39.1)])

    def test_critic_line_number_resolves_against_changed_beats(self):
        from worker import critic_change_index
        changes=[{'beat':5,'before':'old','after':'new'}]
        self.assertEqual(critic_change_index({'line':'Beat 5, old wording'},changes),5)
        self.assertEqual(critic_change_index({'line':'Beat 6, new wording'},changes),5)
        self.assertIsNone(critic_change_index({'line':'Beat 5'},[{'beat':4},{'beat':5}]))
        two=[{'beat':4,'after':'First outcome'},{'beat':5,'after':'Second outcome'}]
        self.assertEqual(critic_change_index({'line':'Beat 5, “Second outcome”'},two),5)

    def test_code_result_review_flags_raw_values_after_typeof_without_invalidating_old_plans(self):
        from visual.quality import code_example_findings
        plan={'fps':30,'scenes':[{'frames':90,'diagram':{'labels':['typeof priceA · "10"','typeof priceB · "5"']}},
                                 {'frames':90,'diagram':{'labels':['typeof priceA · "string"','priceB = "5"']}}]}
        before=json.dumps(plan,sort_keys=True)
        findings=code_example_findings(plan)
        self.assertEqual(len(findings),2)
        self.assertIn('typeof priceA',findings[0]['evidence'])
        self.assertEqual(json.dumps(plan,sort_keys=True),before)

    def test_numeric_result_waits_for_spoken_number(self):
        from visual.quality import numeric_result_cue_findings
        plan={'fps':30,'scenes':[{'frames':180,'words':[
            {'text':'a','start':4.68},{'text':'14-day','start':4.77}],
            'diagram':{'type':'comparison','after':['Trace: current, 14 days','Bot: 14 days'],'cue':140}}]}
        self.assertEqual(len(numeric_result_cue_findings(plan)),1)
        plan['scenes'][0]['diagram']['cue']=143
        self.assertEqual(numeric_result_cue_findings(plan),[])

    def test_unmarked_answer_first_trace_requires_causal_path(self):
        from visual.quality import causal_trace_findings
        plan={'fps':30,'scenes':[{'frames':150,'title':'Policy trace','diagram':{
            'type':'flow','surface':'console','steps':[{'label':'Bot: 30 days'},
                                                    {'label':'Model input: old policy'}]}}]}
        self.assertEqual(len(causal_trace_findings(plan)),1)
        plan['scenes'][0]['diagram']['steps'].reverse()
        self.assertEqual(causal_trace_findings(plan),[])
        plan['scenes'][0]['diagram']['steps'].reverse()
        plan['scenes'][0]['title']='Backward policy trace'
        self.assertEqual(causal_trace_findings(plan),[])
        plan['scenes'][0]['title']='Policy trace'
        plan['scenes'][0]['diagram']['setup']={'label':'Trace back from the answer'}
        self.assertEqual(causal_trace_findings(plan),[])

    def test_visual_preflight_combines_independent_findings(self):
        from visual.quality import visual_preflight_findings
        plan={'fps':30,'scenes':[{'frames':150,'title':'Policy trace','words':[
            {'text':'a','start':4.0},{'text':'14-day','start':4.1}],
            'diagram':{'type':'flow','surface':'console','steps':[
                {'label':'Bot: 30 days'},{'label':'Model input: old policy'}],
                'after':['Bot: 14 days'],'cue':120}}]}
        findings=visual_preflight_findings(plan)
        self.assertEqual(len(findings),2)

    def test_poster_number_waits_for_measured_spoken_number(self):
        from visual.quality import poster_numeric_cue_finding
        plan={'fps':30,'scenes':[{'openingPlate':True,'posterClue':{
            'before':'Policy · 14 days','after':'Bot · 30 days','cue':27},
            'words':[{'text':'Why','start':0.3},{'text':'30','start':1.8}]}]}
        finding=poster_numeric_cue_finding(plan)
        self.assertIn('frame 54',finding['repair'])
        plan['scenes'][0]['posterClue']['cue']=54
        self.assertIsNone(poster_numeric_cue_finding(plan))

    def test_completed_export_gets_one_bounded_review_continuation(self):
        with tempfile.TemporaryDirectory() as folder, patch('worker.time.time',return_value=1000):
            path=Path(folder)
            (path/'cut1.mp4').write_bytes(b'video')
            (path/'checks1.json').write_text('{}')
            info={'status':'running','production_started':900,'episode_processing_used':2700,
                  'review_grace_until':1300}
            self.assertEqual(worker.review_budget_seconds(info,path),300)
            (path/'review.json').write_text('{}')
            self.assertLess(worker.review_budget_seconds(info,path),0)
            (path/'review.json').unlink()
            self.assertEqual(worker.review_budget_seconds({**info,'review_grace_until':900},path),0)

    def test_silent_encode_continues_through_qa_once(self):
        with tempfile.TemporaryDirectory() as folder, patch('worker.time.time',return_value=1000), patch.object(worker,'state') as update:
            path=Path(folder)
            info={'silent':True,'status':'running','production_started':0,
                  'episode_processing_used':2700,'review_grace_until':1300}
            self.assertFalse(worker.resume_completed_silent_review(path,info))
            (path/'silent.mp4').write_bytes(b'video')
            self.assertTrue(worker.resume_completed_silent_review(path,info))
            self.assertEqual(update.call_args.kwargs['status'],'queued')
            self.assertEqual(update.call_args.kwargs['review_grace_until'],1300)
            self.assertEqual(worker.review_budget_seconds(info,path),300)
            self.assertFalse(worker.resume_completed_silent_review(path,{**info,'silent_review_grace_used':True}))
            (path/'silent.mp4').rename(path/'cut3.mp4')
            self.assertEqual(worker.review_budget_seconds(info,path),300)
            (path/'visual-review3.json').write_text('{}')
            self.assertLess(worker.review_budget_seconds(info,path),0)

    def test_visual_repair_keeps_its_plan_after_an_audio_pickup(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            old=root/('a'*32)
            pickup=root/('b'*32)
            repair=root/('c'*32)
            for path in (old,pickup,repair):path.mkdir()
            approved=json.loads(Path('visual/presets/drone-plan.json').read_text())
            approved['scenes'][0]['diagram']={'type':'rotors','labels':['Old sensor','Old actor'],
                'flight':'tilt','afterFlight':'roll','lowSide':'right','cue':60,'levelCue':100}
            newer=copy.deepcopy(approved)
            newer['scenes'][0]['diagram']['labels']=['Sensor','Controller']
            newer['scenes'][0]['diagram']['labelCue']=30
            (old/'plan.json').write_text(json.dumps(approved))
            (pickup/'draft.json').write_text(json.dumps({'audio_retry':True}))
            (pickup/'state.json').write_text(json.dumps({'source':old.name}))
            (repair/'state.json').write_text(json.dumps({'source':pickup.name}))
            (repair/'plan.json').write_text(json.dumps(newer))
            (repair/'storyboard.json').write_text('[]')
            (repair/'visual-feedback.json').write_text(json.dumps({'findings':[]}))
            (repair/'packet.json').write_text(json.dumps({'visual':'editorial','run_id':repair.name}))
            env=dict(os.environ,STUDIO_DATA=str(root/'data'))
            result=subprocess.run(['node','visual/adapter.mjs',str(repair),'editorial'],
                input=b'{}',capture_output=True,env=env)
            self.assertEqual(result.returncode,0,result.stderr.decode()[:600])
            diagram=json.loads((repair/'plan.json').read_text())['scenes'][0]['diagram']
            self.assertEqual(diagram['labels'],['Sensor','Controller'])
            self.assertEqual(diagram['labelCue'],30)

    def test_visual_review_routes_only_exact_spoken_defects_to_pickup(self):
        story={'beats':[{'text':'The edge stays low.'},
                        {'text':'Will that edge rise again?'}]}
        review={'spoken_defects':[
            {'beat':1,'quote':'again','evidence':'No earlier recovery is shown.',
             'repair':'Ask whether the edge rises, without implying an earlier rise.'},
            {'beat':0,'quote':'again','evidence':'Wrong beat.','repair':'Rewrite.'},
            {'beat':True,'quote':'low','evidence':'Invalid index.','repair':'Rewrite.'},
            {'beat':1,'quote':'edge flies','evidence':'Not spoken.','repair':'Rewrite.'}]}
        self.assertEqual(worker.spoken_visual_defects(review,story),[review['spoken_defects'][0]])
        self.assertEqual(worker.spoken_visual_defects({'findings':[]},story),[])

    def test_voice_pickup_renders_one_final_cut_without_a_unused_preview(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            self.assertEqual(worker.visual_render_modes({}, path,1200),('preview','final'))
            (path/'draft.json').write_text(json.dumps({'audio_retry':True}))
            self.assertEqual(worker.visual_render_modes({}, path,1200),('final',))
            self.assertEqual(worker.visual_render_modes({}, path,300),('final',))

    def test_visual_agent_shorthand_is_canonicalized_without_changing_claims(self):
        repairs=[{'shot':0,'posterObject':'chat','posterClue':['Policy: 14 days','Bot: 30 days'],'clueWord':7},
                 {'shot':1,'surface':'document'}]
        result=worker.normalize_visual_repairs(repairs)
        self.assertEqual(result[0]['posterObject'],'phone')
        self.assertEqual(result[0]['posterClue'],{'before':'Policy: 14 days','after':'Bot: 30 days'})
        self.assertEqual(result[1],repairs[1])
        self.assertEqual(repairs[0]['posterObject'],'chat')
        self.assertEqual(worker.normalize_visual_repairs([{'shot':0,'posterClue':['one']}])[0]['posterClue'],['one'])

    def test_opening_polish_keeps_a_directed_surface(self):
        plan={'scenes':[{'diagram':{'surface':'diagnostic'}},{'diagram':{}}]}
        changes=[{'shot':0,'surface':'console'},
                 {'shot':0,'surface':'console','posterClue':{'before':'A','after':'B'}},
                 {'shot':1,'surface':'device'}]
        self.assertEqual(worker.preserve_directed_surfaces(plan,changes),[
            {'shot':0,'posterClue':{'before':'A','after':'B'}},
            {'shot':1,'surface':'device'}])
        self.assertEqual(plan['scenes'][0]['diagram']['surface'],'diagnostic')

    def test_invalid_visual_surface_does_not_discard_a_valid_scene_repair(self):
        source=Path('visual/presets/drone-plan.json')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            (path/'plan.json').write_bytes(source.read_bytes())
            accepted,rejected=worker.apply_valid_visual_repairs(path,[
                {'shot':1,'title':'The frame still turns'},
                {'shot':2,'surface':'console'}])
            self.assertEqual(accepted,[{'shot':1,'title':'The frame still turns'}])
            self.assertEqual([item['shot'] for item in rejected],[2])
            plan=json.loads((path/'plan-repaired.json').read_text())
            self.assertEqual(plan['scenes'][1]['title'],'The frame still turns')

    def test_invalid_heading_cue_does_not_discard_a_valid_actor_repair(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            original=json.loads(Path('visual/presets/drone-plan.json').read_text())
            scene=original['scenes'][1]
            scene['diagram']={'type':'rotors','labels':['Sensor','Controller'],
                              'flight':'tilt','afterFlight':'roll','lowSide':'right',
                              'cue':70,'levelCue':100}
            scene['words']=[{'text':'Sensor','start':0,'end':.2},
                            {'text':'Controller','start':1,'end':1.2},
                            {'text':'adjusts','start':2,'end':2.2}]
            (path/'plan.json').write_text(json.dumps(original))
            accepted,rejected=worker.apply_valid_visual_repairs(path,[
                {'shot':1,'labels':['Sensor','Controller'],'labelWord':1,'switchWord':2},
                {'shot':2,'finalTitle':'Result','finalTitleWord':0}])
            self.assertEqual([item['shot'] for item in accepted],[1])
            self.assertEqual([item['shot'] for item in rejected],[2])
            diagram=json.loads((path/'plan-repaired.json').read_text())['scenes'][1]['diagram']
            self.assertEqual(diagram['labelCue'],30)
            self.assertEqual(diagram['cue'],60)

    def test_timed_card_states_fail_before_render_when_cues_reorder(self):
        beat={'start_frame':0,'end_frame':90,
              'words':[{'text':word,'start':index*.5,'end':index*.5+.2}
                       for index,word in enumerate(('Choose','send','trace','result'))],
              'scene':{'mode':'cards','rows':['Selected','Ready'],
                       'state_sequence':[{'word':2,'rows':['Sent','Pending']},
                                         {'word':1,'rows':['Sent','Done']}]}}
        with self.assertRaisesRegex(ValueError,'ascending'):
            render.scene_timing(beat)

    def test_artist_blockers_repair_only_the_rejected_shot_before_render(self):
        run=worker.Run.__new__(worker.Run)
        original=[{'screen':'Opening','prop':'none','camera_mode':'presenter'}, {'screen':'Result','prop':'steps'}]
        repaired=[original[0],{'screen':'Result','prop':'steps','scene':{'steps':[{'label':'Verified','word':0}]}}]
        calls=[]
        responses=[{'render_ready':False,'blockers':['The result is not visible.'],'props':['none','steps']},
                   {'shots':repaired},
                   {'render_ready':True,'blockers':[],'props':['none','steps']}]
        run.context={'director':{'shots':original}}
        def answer(role,request):
            calls.append(role)
            return responses.pop(0)
        run.agent=answer
        shots,props=run.prepare_artist(original,[{'words':[],'prop':'none','camera_mode':'presenter'},
                                                 {'words':[{'text':'Verified'}],'prop':'steps'}])
        self.assertEqual(shots,repaired)
        self.assertEqual(props,['none','steps'])
        self.assertEqual(run.context['director']['shots'],repaired)
        self.assertEqual(calls,['artist','director-artist-repair-1','artist-after-repair-1'])
        self.assertIn('Repair only the artist blockers',worker.role_prompt(
            'director-artist-repair-1',{'visual':'reel','language':'english'},{}))

    def test_card_heavy_story_is_flagged_before_encoding(self):
        from visual.quality import card_dominance_finding
        card={'diagram':{'type':'comparison','surface':'device','labels':['Input','Result']}}
        scenes=[{'type':'establishing'}]+[copy.deepcopy(card) for _ in range(5)]+[
            {'diagram':{'type':'flow','steps':[{'label':'Input'},{'label':'Result'}]}},
            {'type':'conclusion'}]
        plan={'fps':30,'scenes':scenes}
        finding=card_dominance_finding(plan)
        self.assertIn('5 of 6',finding['evidence'])
        self.assertIn('route',finding['repair'])
        scenes[2]['diagram']['route']={'from':'App','to':'Model','send':8}
        self.assertIsNone(card_dominance_finding(plan))

    def test_silent_improvement_applies_reviewed_visual_feedback_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            studio.write(path/'plan.json',{'scenes':[{'title':'Pending'}]})
            studio.write(path/'visual-feedback.json',{'findings':[{'evidence':'The result is hidden.'}]})
            run=worker.Run.__new__(worker.Run)
            run.path=path
            calls=[]
            def repair(report,role):
                calls.append(role)
                studio.write(path/'plan-repaired.json',{'scenes':[{'title':'Result visible'}]})
            run.revise_visual_plan=repair
            run.apply_silent_feedback()
            run.apply_silent_feedback()
            self.assertEqual(calls,['editor-visual-silent-feedback'])
            self.assertEqual(studio.read(path/'plan.json')['scenes'][0]['title'],'Result visible')

    def test_blocked_but_complete_art_repair_gets_independent_artist_check(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            studio.write(path/'packet.json',{'answers':{},'assumptions':[]})
            studio.write(path/'state.json',{'history':[]})
            original=[{'screen':'Opening','prop':'none','camera_mode':'presenter'}, {'screen':'Result','prop':'steps'}]
            revised=[original[0],{'screen':'Result','prop':'steps',
                                  'scene':{'steps':[{'label':'Check output','word':0}]}}]
            responses=[
                {'status':'blocked','handoff':{'render_ready':False,'props':['none','steps'],
                                             'blockers':[{'shot':1,'issue':'Result is hidden','fix':'Show the check'}]}},
                {'status':'blocked','handoff':{'shots':revised}},
                {'status':'complete','handoff':{'render_ready':True,'blockers':[],
                                              'props':['none','steps']}}]
            responses=[dict(response,questions=[],assumptions=[]) for response in responses]
            run=worker.Run(path)
            run.context={'director':{'shots':original}}
            with patch.object(worker,'invoke',side_effect=responses) as invoked:
                shots,props=run.prepare_artist(original,[{'words':[],'prop':'none','camera_mode':'presenter'},
                                                         {'words':[{'text':'Check'}],'prop':'steps'}])
            self.assertEqual(shots,revised)
            self.assertEqual(props,['none','steps'])
            self.assertEqual(invoked.call_count,3)
            self.assertIn('hypothetical example',worker.role_prompt(
                'director-artist-repair-1',{'visual':'reel','language':'english'},{}))
            self.assertIn('hypothetical teaching example',worker.role_prompt(
                'artist',{'visual':'reel','language':'english'},{}))

    def test_incomplete_blocked_art_repair_stays_blocked_without_dumping_handoff(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            studio.write(path/'packet.json',{'answers':{},'assumptions':[]})
            studio.write(path/'state.json',{'history':[]})
            response={'status':'blocked','questions':[],'assumptions':[],
                      'handoff':{'shots':[{'screen':'Only one'}]}}
            with patch.object(worker,'invoke',return_value=response):
                with self.assertRaisesRegex(worker.Block,'complete shot per approved beat'):
                    worker.Run(path).agent('director-artist-repair-1',
                                           {'shots':[{'screen':'One'},{'screen':'Two'}]})

    def test_complete_art_repair_survives_worker_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            studio.write(path/'packet.json',{'answers':{},'assumptions':[]})
            studio.write(path/'state.json',{'history':[]})
            prior=path/'agents'/'director-artist-repair-1'
            prior.mkdir(parents=True)
            shots=[{'screen':'One'},{'screen':'Two'}]
            studio.write(prior/'1-response.json',{'status':'blocked','handoff':{'shots':shots}})
            with patch.object(worker,'invoke') as invoked:
                handoff=worker.Run(path).agent('director-artist-repair-1',{'shots':shots})
            self.assertEqual(handoff['shots'],shots)
            invoked.assert_not_called()
            self.assertEqual(studio.read(path/'director-artist-repair-1.json'),handoff)

    def test_artist_repair_keeps_unflagged_shots_and_evidence_links(self):
        old=[{'screen':'Opening','source_claim_ids':['C1']},
             {'screen':'Result','source_claim_ids':['C2']}]
        revised=[{'screen':'Generic opening','source_claim_ids':['C3']},
                 {'screen':'Clear result','source_claim_ids':['C3']}]
        result=worker.keep_unflagged_shots(old,revised,['Shot 1 hides the result.'])
        self.assertEqual(result[0],old[0])
        self.assertEqual(result[1]['screen'],'Clear result')
        self.assertEqual(result[1]['source_claim_ids'],['C2'])

    def test_artist_accepts_structured_fixable_blockers(self):
        handoff={'render_ready':False,'props':['steps'],
                 'blockers':[{'shot':5,'issue':'The result is hidden','fix':'Reveal it at word 8'}]}
        self.assertEqual(worker.artist_blockers(handoff),
                         ['Shot 5: The result is hidden. Repair: Reveal it at word 8'])
        numbered={'props':['phone'],'blockers':[
            {'beat':7,'issue':'The phone result is hidden','fix':'Show the saved result'},
            {'issue':'The 56-second runtime exceeds the 50-second target','fix':'Shorten the film'}]}
        self.assertEqual(worker.artist_blockers(numbered,56),
                         ['Shot 6: The phone result is hidden. Repair: Show the saved result'])
        self.assertEqual(len(worker.artist_blockers(numbered,76)),2)
        self.assertIn('ready to render',worker.artist_blockers({'render_ready':False,'blockers':[]} )[0])

    def test_artist_preflight_repairs_invalid_artifact_without_changing_other_shots(self):
        source='Maya: Tuesday? Leo: Move it to Thursday.'
        artifact={'id':'review','phase':'submit','sourceText':source,'excerpt':'Leo: Thursday',
                  'outputText':'Review Thursday','highlight':'Thursday','minimumCharacters':None}
        original=[{'screen':'Opening'}, {'screen':'Input','scene':{'artifact':{**artifact,'phase':'input'}}},
                  {'screen':'Action','scene':{'artifact':artifact,'control':'Summarize'}},
                  {'screen':'Result','scene':{}}, {'screen':'Closing'}]
        blockers=worker.artifact_scene_blockers(original)
        self.assertTrue(any('Shot 1' in item and 'verbatim' in item for item in blockers))
        self.assertTrue(any('Shot 2' in item and 'live control' in item for item in blockers))
        self.assertTrue(any('Shot 3' in item and 'completed output' in item for item in blockers))
        repaired=[{'screen':'Changed opening'},
                  {'screen':'Input','scene':{'artifact':{**artifact,'phase':'input','excerpt':'Leo: Move it to Thursday.'}}},
                  {'screen':'Action','scene':{'control':'Summarize'}},
                  {'screen':'Result','scene':{'artifact':{**artifact,'phase':'output','excerpt':'Leo: Move it to Thursday.'}}},
                  {'screen':'Closing'}]
        self.assertEqual(worker.artifact_scene_blockers(repaired),[])
        self.assertEqual(worker.keep_unflagged_shots(original,repaired,blockers)[0],original[0])

    def test_visual_repair_normalizes_only_an_idle_control_and_required_large_result(self):
        plan={'scenes':[{'diagram':{'control':'Summarize','presses':[]}}]}
        artifact={'id':'A','phase':'output','view':'compare'}
        result=worker.normalize_visual_repairs([{'shot':0,'artifact':artifact}],plan,True)
        self.assertIsNone(result[0]['control'])
        self.assertEqual(result[0]['artifact']['view'],'result')
        self.assertEqual(artifact['view'],'compare')
        plan['scenes'][0]['diagram']['presses']=[20]
        pressed=worker.normalize_visual_repairs([{'shot':0,'artifact':artifact}],plan,True)
        self.assertNotIn('control',pressed[0])
        self.assertEqual(worker.normalize_visual_repairs([{'shot':0,'artifact':artifact}],plan,False)[0]['artifact']['view'],'compare')

    def test_audio_pickup_does_not_reart_direct_when_inheriting_remake_notes(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            (path/'draft.json').write_text(json.dumps({'audio_retry':True}))
            self.assertFalse(worker.fresh_visual_plan({'source':'approved-cut'},
                {'review_notes':'Rewrite the earlier hook'},path))
            (path/'draft.json').unlink()
            self.assertTrue(worker.fresh_visual_plan({'source':'earlier-draft'},
                {'review_notes':'Rewrite the earlier hook'},path))

    def test_restored_code_operator_remains_a_separate_timed_subtitle(self):
        spoken=['Swap','the','double','pipe','for','two','question','marks.']
        words=[{'text':word,'start':i*.2,'end':(i+1)*.2} for i,word in enumerate(spoken)]
        visible=media.display_words(words,{'double pipe':'||','two question marks':'??'})
        self.assertEqual([word['text'] for word in visible],['Swap','the','||','for','??.'])
        self.assertEqual(visible[-1]['start'],words[5]['start'])
        self.assertTrue(visible[-1]['literal'])

    def test_dense_explanation_cannot_be_accelerated(self):
        explanation={'text':'Check each input before the formatter runs because the visible total can hide a different stored value entirely underneath.',
                     'delivery':'explanation'}
        self.assertEqual(worker.paced_speed(explanation,1.04,'english'),.9)
        self.assertEqual(worker.paced_speed({'text':'Check the result now.','delivery':'explanation'},1.04,'english'),1.04)
        self.assertEqual(worker.paced_speed({**explanation,'delivery':'question'},1.04,'english'),1.04)
        self.assertEqual(worker.paced_speed(explanation,1.04,'hinglish'),1.04)

    def test_discovery_closing_names_the_configured_app_in_both_languages(self):
        english=worker.closing_invitation('Level up with Jai','english')
        self.assertEqual(english['text'],
                         'Want more content like this? Download Level up with Jai from Google Play.')
        hinglish=worker.closing_invitation('Level up with Jai','hinglish')
        self.assertIn('Level up with Jai',hinglish['text'])
        self.assertIn('ऐसे और कंटेंट चाहिए?',hinglish['speech'])
        self.assertIn('Level up with Jai',hinglish['speech'])
        prompt=worker.role_prompt('writer',{'discovery':True,'language':'english',
                                              'app':'Level up with Jai'}, {})
        self.assertIn(english['text'],prompt)
        revised=worker.role_prompt('editor',{'discovery':True,'language':'english',
            'app':'Level up with Jai','_existing_closing':'Download the app from Play Store.'}, {})
        self.assertIn('The required closing invitation is exactly "Download the app from Play Store."',revised)
        self.assertNotIn(english['text'],revised)
        self.assertTrue(media.valid_closing_line({'cta_policy':'more_content_v2',
            'app':'Level up with Jai','language':'english'},english['text']))
        self.assertTrue(media.valid_closing_line({'cta_policy':'more_content_v2',
            'app':'Level up with Jai','language':'english'},
            'Want more content like this? Download Level up with Jai on Google Play.'))
        self.assertFalse(media.valid_closing_line({'cta_policy':'more_content_v2',
            'app':'Level up with Jai','language':'english'},'Download the app from Play Store.'))
        self.assertTrue(media.valid_closing_line({'discovery':True,'app':'Level up with Jai',
            'language':'english'},'Download the app from Play Store.'))
        self.assertTrue(media.valid_closing_line({'discovery':True,'app':'Level up with Jai',
            'language':'english'},english['text']))
        self.assertFalse(media.valid_closing_line({'discovery':True,'app':'Level up with Jai',
            'language':'english'},'Download another app on Google Play.'))

    def test_legacy_closing_pickup_uses_the_requested_configured_line(self):
        story={'discovery':True,'app':'Level up with Jai','language':'english',
               'beats':[{'text':'A useful lesson','speed':1.0},
                        {'text':'Download the app from Play Store.','speed':1.04}]}
        exact=media.closing_invitation(story['app'],story['language'])['text']
        findings=[{'beat':1,'evidence':'The final spoken line must be: '+exact,'repair':'Record it again.'}]
        replacements=worker.enforce_requested_closing_pickup(story,[],findings)
        self.assertEqual(replacements,[{'beat':1,'speed':1.04,'delivery':'invitation','text':exact,'speech':exact}])
        self.assertEqual(story['cta_policy'],'more_content_v2')
        self.assertEqual(story['beats'][-1]['screen'],'Level up with Jai')
        self.assertEqual(worker.enforce_requested_closing_pickup(story,[],[{'beat':0,'evidence':'Different line'}]),[])

    def test_normalized_closing_is_the_same_in_writer_context_and_story(self):
        writer={'cta_line':'Download the app from Play Store.'}
        story={'discovery':True,'app':'Level up with Jai','language':'english',
               'beats':[{'text':'Payoff'}, {'text':'Download the app from Play Store.',
                                     'screen':'Old label','speech':'stale speech','ids':['old']} ]}
        normalized=worker.normalize_discovery_closing(story,writer)
        expected='Want more content like this? Download Level up with Jai from Google Play.'
        self.assertEqual(normalized['beats'][-1]['text'],expected)
        self.assertEqual(normalized['cta_line'],writer['cta_line'])
        self.assertEqual(writer['cta_line'],expected)
        self.assertNotIn('speech',normalized['beats'][-1])
        self.assertEqual(normalized['beats'][-1]['screen'],'Level up with Jai')

    def test_invitation_keeps_the_directors_question_in_either_layout(self):
        question='Can you explain the result?'
        self.assertEqual(worker.invitation_hook({'scene':{'invitation_hook':question}}),question)
        self.assertEqual(worker.invitation_hook({'direction':{'invitation_hook':question}}),question)
        self.assertEqual(worker.invitation_hook({'scene':{'invitation_hook':'A\nB'}}),'')
        self.assertEqual(worker.invitation_hook({'direction':{'invitation_hook':'A'*45}}),'')

    def test_role_prompts_match_the_renderer_and_voice(self):
        packet={'language':'hinglish','voice':'rohit','visual':'reel'}
        director=worker.role_prompt('director',packet,{})
        self.assertIn('digits with units',director)
        self.assertIn('first spoken distinctive word or quantity',director)
        self.assertNotIn('night workshop',director)
        self.assertNotIn('no digits',director)
        legacy=worker.role_prompt('director',dict(packet,visual=None),{})
        self.assertIn('card rows free of digits',legacy)
        self.assertNotIn('digits with units',legacy)
        self.assertIn('95–105',worker.role_prompt('writer',packet,{}))
        self.assertNotIn('95–105',worker.role_prompt('writer',dict(packet,voice='eric'),{}))
        self.assertIn('spoken-word budget',worker.role_prompt('critic',packet,{}))
        research=worker.role_prompt('research',packet,{})
        self.assertNotIn('required closing invitation',research)
        self.assertIn('required closing invitation',worker.role_prompt('writer',packet,{}))
        self.assertIn('five-second sequence',worker.role_prompt('feed',packet,{'request':{'headline':'Resume'}}))
        self.assertIn('title may be read verbatim',worker.role_prompt('feed',packet,{'request':{'headline':'Resume'}}))
        self.assertIn('without an invented numerical surprise',worker.role_prompt('critic',packet,{}))

    def test_rohit_word_budget_catches_overlong_script_before_tts(self):
        story={'voice':'rohit','language':'hinglish','target_seconds':50,
               'beats':[{'text':' '.join(['word']*111)}]}
        with self.assertRaisesRegex(ValueError,'limit 110'):
            worker.validate_voice_script_budget(story)
        story['beats'][0]['text']=' '.join(['word']*105)
        worker.validate_voice_script_budget(story)
        worker.validate_voice_script_budget(dict(story,voice='eric'))

    def test_rohit_recording_checks_remaining_episode_time_before_tts(self):
        with self.assertRaises(worker.ProductionLimit):
            worker.require_recording_budget('rohit',719,2)
        worker.require_recording_budget('rohit',720,2)
        worker.require_recording_budget('rohit',100,0)
        worker.require_recording_budget('eric',100,8)

    def test_opening_plate_changes_only_opted_in_reel_prompts(self):
        packet={'language':'english','voice':'eric','visual':'reel','discovery':True,'opening_plate':True}
        self.assertTrue(worker.opening_plate_enabled(packet))
        self.assertIn('cover opening',worker.role_prompt('writer',packet,{}))
        self.assertIn('explicitly names a subject',worker.role_prompt('writer',packet,{}))
        self.assertIn('poster opening',worker.role_prompt('director',packet,{}))
        self.assertIn('not underscores or an ellipsis',worker.role_prompt('director',packet,{}))
        review=worker.role_prompt('editor-visual-final',packet,{'plan':{'scenes':[{'openingPlate':True}]}})
        self.assertIn('renderer suppresses its retained diagram',review)
        legacy=worker.role_prompt('editor-visual-final',packet,{'plan':{'scenes':[{}]}})
        self.assertNotIn('renderer suppresses its retained diagram',legacy)
        self.assertIn('beat zero’s educational diagram and subtitles are hidden',worker.hook_review_request(packet))
        self.assertIn('explicitly named subject or scope',worker.hook_review_request(packet))
        self.assertIn('title can name the skill while the first line asks',worker.hook_review_request(packet))
        self.assertIn('visible title and first spoken line together',worker.role_prompt('editor-hook',packet,{}))
        self.assertNotIn('concrete contrast in the first frame',worker.hook_review_request(packet))
        self.assertIn('concrete contrast in the first frame',worker.hook_review_request(dict(packet,visual='editorial')))
        self.assertEqual(worker.opening_word_count('Does your résumé prove your engineering skills?'),7)
        story={'language':'english','beats':[{'text':'Does your résumé prove your engineering skills?'}]}
        worker.validate_opening_plate(story,packet)
        story['beats'][0]['text']='Does quoting I worked with PostgreSQL on your résumé prove your engineering skills?'
        with self.assertRaises(ValueError):worker.validate_opening_plate(story,packet)
        hinglish={'language':'hinglish','beats':[{'text':'ड्रोन हवा में कैसे उड़ता है?','speech':'Drone hawa mein kaise udta hai?'}]}
        worker.validate_opening_plate(hinglish,dict(packet,language='hinglish',voice='rohit'))
        hinglish['beats'][0]['speech']='Drone hawa mein apni direction ke saath balance kaise banata hai?'
        with self.assertRaises(ValueError):worker.validate_opening_plate(hinglish,dict(packet,language='hinglish',voice='rohit'))
        self.assertFalse(worker.opening_plate_enabled(dict(packet,visual='editorial')))

    def test_requested_remake_runs_before_new_queued_episode(self):
        self.assertLess(worker.queue_priority({'source':'earlier-run'}),worker.queue_priority({}))
        self.assertLess(worker.queue_priority({'automatic_repair':True}),worker.queue_priority({'source':'earlier-run'}))

    def test_sentence_pickup_reuses_unchanged_clips(self):
        from narration.pickups import sentences,key,join
        import numpy as np, wave
        original='पहले सारे रिकॉर्ड ठीक से देखो। फिर एक नया रिकॉर्ड जोड़ कर देखो। आखिर में पूरे नतीजे को चेक करो।'
        revised=original.replace('नया रिकॉर्ड','दूसरा रिकॉर्ड')
        first=[key('v1','talk',x) for x in sentences(original)]
        second=[key('v1','talk',x) for x in sentences(revised)]
        self.assertEqual([a==b for a,b in zip(first,second)],[True,False,True])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'source.wav'
            with wave.open(str(path),'wb') as handle:
                handle.setparams((1,2,24000,0,'NONE','NONE'))
                handle.writeframes((np.sin(np.arange(24000)*.08)*9000).astype('<i2').tobytes())
            source=path.read_bytes()
            output=path.parent/'joined.wav'
            join([path,path],output)
            self.assertEqual(path.read_bytes(),source)
            with wave.open(str(output)) as wav: self.assertEqual(wav.getnframes(),52320)

    def test_reel_soundtrack_flags_silence_on_encoded_track(self):
        from visual.quality import soundtrack
        import numpy as np
        samples=np.r_[np.full(24000,4000,dtype='<i2'),np.zeros(28800,dtype='<i2'),np.full(24000,4000,dtype='<i2')]
        with patch('visual.quality.subprocess.check_output',return_value=samples.tobytes()):
            report=soundtrack('sample.mp4')
        self.assertEqual(report['silences'],[(1,2.2)])
        self.assertEqual(report['clipped_samples'],0)

    def test_reel_repair_shortens_only_quiet_tails_and_moves_all_later_cues(self):
        import numpy as np, wave
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            beats=[]
            samples=np.zeros(6*media.RATE)
            for i in range(3):
                start=2*i
                samples[round((start+.15)*media.RATE):round((start+.9)*media.RATE)]=3000
                beats.append(dict(text='Check',start_frame=start*30,end_frame=(start+2)*30,fps=30,
                    timing_quality='estimated',words=[dict(text='Check',start=start+.15,end=start+1.6)],
                    visemes=[dict(text='PP',start=start+.9,end=start+1.95)]))
            beats[1]['timing_quality']='aligned'
            mix.apply(path,samples,beats,leveled=True)
            media.save(path/'audio.json',{'duration':6})
            story=dict(beats=beats,visual='reel')
            self.assertTrue(media.compact_pauses(path,story))
            self.assertFalse(media.compact_pauses(path,story))
            self.assertEqual(beats[1]['end_frame'],beats[2]['start_frame'])
            self.assertAlmostEqual(beats[2]['words'][0]['start'],beats[2]['start_frame']/30+.15)
            with wave.open(str(path/'narration.wav')) as wav:
                result=np.frombuffer(wav.readframes(wav.getnframes()),dtype='<i2')
            self.assertEqual(np.count_nonzero(result),np.count_nonzero(samples))
            self.assertEqual(len(result),beats[-1]['end_frame']*media.SAMPLES)

    def test_voice_preparation_preserves_display_and_scopes_overrides(self):
        from narration.production import prepare
        line='Android API: 3 + 2 = 5'
        result=prepare(line,overrides={'Android':'एंड्रॉइड'})
        self.assertEqual(result['display_text'],line)
        self.assertIn('ए पी आई',result['spoken_text'])
        self.assertIn('तीन जोड़ दो बराबर पाँच',result['spoken_text'])
        self.assertEqual(prepare('API','ए पी आई')['spoken_text'],'ए पी आई')
        self.assertEqual(prepare('LLM','एल एल एम')['spoken_text'],'लार्ज लैंग्वेज मॉडल')
        self.assertEqual(prepare('IDs','आई डीज़')['spoken_text'],'आई, डी, एस')
        self.assertEqual(prepare('IDs','आई, डी, एस')['spoken_text'],'आई, डी, एस')
        self.assertEqual(prepare('IDs','आई डीज़',{'IDs':'आइ डीज़'})['spoken_text'],'आइ डीज़')
        self.assertEqual(prepare('ID and IDs','आई डी और आई डीज़')['spoken_text'],'आई डी और आई, डी, एस')
        self.assertEqual(media.normalized_english('I-D-S and eye dee ess',{}),['ids','and','ids'])
        self.assertNotEqual(media.normalized_english('idds',{}),['ids'])
        self.assertEqual(prepare('LLM','एल एल एम',{'LLM':'एल एल एम'})['spoken_text'],'एल एल एम')

    def test_voice_master_preserves_source_and_timing(self):
        from narration.production import master,analyze
        import numpy as np, wave
        with tempfile.TemporaryDirectory() as folder:
            raw=Path(folder)/'raw.wav'
            processed=Path(folder)/'master.wav'
            with wave.open(str(raw),'wb') as out:
                out.setparams((1,2,24000,0,'NONE','NONE'))
                signal=8000*np.sin(np.arange(48000)*.08)*np.sin(np.linspace(0,np.pi,48000))
                out.writeframes(signal.astype('<i2').tobytes())
            original=raw.read_bytes()
            report=master(raw,processed)
            self.assertEqual(raw.read_bytes(),original)
            self.assertEqual(report['metrics']['duration'],analyze(raw)['duration'])
            self.assertNotIn('clipped',report['metrics']['flags'])

    def setUp(self):
        self.story=media.load(Path('pilot.json'))
        self.timed=media.load(Path('fixture/storyboard.json'))
    def test_rohit_cache_hit_skips_loading_the_model(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict('os.environ',{'STUDIO_DATA':folder}):
                import parler
                path=Path(folder)
                lines=[dict(speech='नमस्ते',speed=1,delivery='question')]
                def record(speech,prompt,seed,wav):
                    wav.write_bytes(b'cached voice')
                with patch.object(parler,'load_renderer',return_value=record) as load:
                    parler.produce(path,lines)
                    parler.produce(path,lines)
                    load.assert_called_once()
                    parler.produce(path,[dict(lines[0],delivery='surprise')])
                    self.assertEqual(load.call_count,2)

    def test_opening_fits_by_reducing_padding_only(self):
        rate=media.RATE
        self.assertEqual(media.opening_lead(4*rate),round(.29*rate))
        length=round(4.64*rate)
        self.assertEqual(media.opening_lead(length)+length+round(.13*rate),5*rate)
        self.assertEqual(media.opening_lead(5*rate),round(.21*rate))

    def test_duration_and_gaps(self):
        media.timing(self.timed)
        for n in (1440,1441):
            beats=copy.deepcopy(self.timed)
            beats[-1]['end_frame']=n
            with self.assertRaises(ValueError): media.timing(beats)
        for delta in [-1,1]:
            beats=copy.deepcopy(self.timed)
            beats[2]['start_frame']+=delta
            with self.assertRaises(ValueError): media.timing(beats)
    def test_missing_ledger_and_placeholders(self):
        media.validate(self.story)
        self.story['beats'][1]['ids']=['invented']
        with self.assertRaises(ValueError): media.validate(self.story)
    def test_presenter_without_prop(self):
        self.story['beats'][-1].update(camera_mode='presenter',prop='none')
        media.validate(self.story)
        self.story['beats'][-1]['camera_mode']='insert'
        with self.assertRaises(ValueError): media.validate(self.story)
    def test_visual_may_reuse_verified_evidence(self):
        beat=self.story['beats'][0]
        source=next(c for c in self.story['claims'] if c['id'] not in beat['ids'])
        source['claim']+=' The wait was twelve hours.'
        beat['screen']='12 hours'
        beat['visual_ids']=[*beat['ids'],source['id']]
        media.validate(self.story)
        beat['visual_ids'].append('unknown')
        with self.assertRaisesRegex(ValueError,'Unverified visual source'): media.validate(self.story)
        beat['visual_ids']=[source['id']]
        with self.assertRaisesRegex(ValueError,'Unverified visual source'): media.validate(self.story)
    def test_director_cannot_drop_the_spoken_claim_or_add_a_fake_one(self):
        beat=self.story['beats'][0]
        shot={'source_claim_ids':[]}
        worker.link_visual_sources(beat,shot)
        self.assertEqual(beat['visual_ids'],beat['ids'])
        self.assertEqual(shot['source_claim_ids'],beat['ids'])
        media.validate(self.story)
        worker.link_visual_sources(beat,{'source_claim_ids':['missing']})
        with self.assertRaisesRegex(ValueError,'Unverified visual source'):
            media.validate(self.story)
    def test_spoken_answer_uses_only_dialogue(self):
        with tempfile.TemporaryDirectory() as folder:
            run=object.__new__(worker.Run)
            run.path=Path(folder)
            self.story['title']='Why is the reply slow?'
            self.story['language']='english'
            self.story['beats'][0]['screen']='Only on screen'
            result={'approved':True,'answer':'Only on screen','answer_beat':0}
            with patch.object(run,'agent',return_value=result) as agent:
                with self.assertRaisesRegex(ValueError,'verbatim'):
                    run.check_narration(self.story)
                dialogue=agent.call_args.args[1]
                self.assertEqual(set(dialogue),{'language','title','dialogue'})
                self.assertNotIn('Only on screen',str(dialogue))
                result['answer']=self.story['beats'][0]['text']
                self.assertTrue(run.check_narration(self.story)['approved'])
    def test_voice_take_selection_preserves_the_first_reading(self):
        with tempfile.TemporaryDirectory() as folder:
            run=object.__new__(worker.Run)
            run.path=Path(folder)
            first=run.path/'beat2.wav'
            first.write_bytes(b'first')
            target=run.path/'alternate'
            target.mkdir()
            (target/'beat0.wav').write_bytes(b'second')
            (target/'beat0.parler').write_text('new')
            beat=self.story['beats'][2]
            with patch('media.alternate_recording',return_value=(target,{})),patch('listening.performance',return_value='sample'):
                with patch.object(run,'agent',return_value={'choice':None,'reason':'unclear'}):
                    run.audition_take(beat,2,{})
                    self.assertEqual(first.read_bytes(),b'first')
                with patch.object(run,'agent',return_value={'choice':1,'reason':'clearer'}):
                    run.audition_take(beat,2,{})
                    self.assertTrue(beat['alternate_take'])
                    self.assertEqual(first.read_bytes(),b'second')
                    self.assertEqual((target/'first.wav').read_bytes(),b'first')

    def test_remake_resumes_recorded_opening(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            studio.write(p/'state.json',{'history':[]})
            studio.write(p/'packet.json',{})
            studio.write(p/'draft.json',{'opening':'revise','story':{'title':'Old'},'review':{}})
            studio.write(p/'research.json',{})
            studio.write(p/'story.json',self.story)
            studio.write(p/'speech-check.json',{'verified':False})
            studio.write(p/'storyboard.json',self.story['beats'])
            run=worker.Run(p)
            with patch.object(run,'produce') as produce:
                run.execute()
                produce.assert_called_once_with(self.story)
                self.assertEqual(run.context['writer'],self.story)

    def test_audio_recheck_only_changes_the_disputed_lines(self):
        run=object.__new__(worker.Run)
        story=copy.deepcopy(self.story)
        story['language']='english'
        original=copy.deepcopy(story['beats'])
        changes=[{'beat':1,'before':original[1]['text'],'after':'An unclear line'}]
        fix={'replacements':[{'beat':1,'text':original[1]['text']}]}
        with patch.object(run,'agent',side_effect=[fix,{'approved':True}]) as call:
            verdict=run.recheck_audio_edits(story,changes,{'findings':[]},'revision')
            self.assertTrue(verdict['approved'])
            self.assertEqual(story['beats'],original)
            self.assertEqual(call.call_count,2)
        with patch.object(run,'agent',return_value={'replacements':[{'beat':0,'text':'Outside scope'}]}):
            with self.assertRaisesRegex(ValueError,'scope'):
                run.recheck_audio_edits(story,changes,{'findings':[]},'revision')

    def test_rejected_recording_repair_preserves_verified_source(self):
        with tempfile.TemporaryDirectory() as folder:
            run=object.__new__(worker.Run)
            run.path=Path(folder)
            rejected={'approved':False,'findings':[{'evidence':'The new line omits a condition.'}]}
            with patch.object(run,'render_draft') as render_draft:
                with self.assertRaises(worker.Block):
                    run.reject_audio_repair(rejected)
                render_draft.assert_not_called()
                studio.write(run.path/'speech-check.json',{'verified':False})
                studio.write(run.path/'storyboard.json',[])
                studio.write(run.path/'audio.json',{})
                studio.write(run.path/'narration-review.json',{'approved':True})
                run.reject_audio_repair(rejected)
                render_draft.assert_called_once()
                self.assertEqual(studio.read(run.path/'rejected-repair.json'),rejected)

    def test_speech_pickup_preserves_presenter(self):
        with tempfile.TemporaryDirectory() as folder:
            run=object.__new__(worker.Run)
            run.path=Path(folder)
            run.context={}
            self.story['language']='english'
            for beat in self.story['beats']:
                beat.update(prop='none',camera_mode='presenter')
            correction={'replacements':[{'beat':0,'text':'My phone still keeps me waiting.','speed':1.0}]}
            with patch.object(run,'agent',side_effect=[correction,{'approved':True}]):
                run.revise_speech(self.story,{'defects':[{'beat':0}]},None,'payoff')
            self.assertTrue(all(b['camera_mode']=='presenter' for b in self.story['beats']))
            media.validate(self.story)
    def test_listening_samples_target_uncertain_lines_and_refresh_on_new_audio(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            media.save(path/'storyboard.json',self.timed)
            media.save(path/'speech-check.json',{'findings':[{'line':'Beat 3: disputed','severity':'pronunciation_check'}]})
            movie=path/'cut1.mp4'
            movie.write_bytes(b'first')
            with patch('listening.listen',side_effect=lambda movie,window:dict(window,heard='test')) as listener:
                report=listening.inspect(path,1,lambda i,n:None)
                self.assertEqual([c['beat'] for c in report['samples']],[0,2,len(self.timed)-1])
                listening.inspect(path,1,lambda i,n:None)
                self.assertEqual(listener.call_count,3)
                movie.write_bytes(b'changed')
                listening.inspect(path,1,lambda i,n:None)
                self.assertEqual(listener.call_count,6)
    def test_out_of_scope_pickup_is_retried_before_touching_approved_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            run=object.__new__(worker.Run)
            run.path=Path(folder)
            run.context={}
            self.story['language']='english'
            original=self.story['beats'][1]['text']
            repair={'beat':0,'text':'My phone still keeps me waiting.','speed':1.0}
            extra={'beat':1,'text':'A different answer.','speed':1.0}
            responses=[{'replacements':[repair,extra]},{'replacements':[repair]},{'approved':True}]
            with patch.object(run,'agent',side_effect=responses) as agent:
                run.revise_speech(self.story,{'defects':[{'beat':0}]},None,'payoff')
                self.assertEqual(agent.call_args_list[1].args[1]['allowed_beats'],[0])
                check=agent.call_args_list[-1].args[1]
                self.assertEqual(check['claims'],self.story['claims'])
                self.assertEqual([(item['beat'],item['after']) for item in check['changes']],[(0,repair['text'])])
            self.assertEqual(self.story['beats'][0]['text'],repair['text'])
            self.assertEqual(self.story['beats'][1]['text'],original)

    def test_pickup_retries_a_pronunciation_note_without_a_new_read(self):
        with tempfile.TemporaryDirectory() as folder:
            run=object.__new__(worker.Run)
            run.path=Path(folder)
            run.context={}
            self.story['language']='english'
            same={'beat':0,'text':self.story['beats'][0]['text'],'speech':'Different note','speed':1.0}
            lines=[beat['text'] for beat in self.story['beats']]
            lines[0]='My phone still keeps me waiting.'
            responses=[{'replacements':[same]},{'corrected_lines':lines},{'approved':True}]
            with patch.object(run,'agent',side_effect=responses) as agent:
                run.revise_speech(self.story,{'defects':[{'beat':0}]},None,'pickup')
                self.assertEqual(agent.call_args_list[1].args[0],'audio-pickup-spoken')
            self.assertEqual(self.story['beats'][0]['text'],lines[0])

    def test_feed_rechecks_changed_openings_without_prior_context(self):
        run=object.__new__(worker.Run)
        run.packet={'topic':'A story about express trains'}
        story={'title':'What went wrong?', 'beats':[{'text':'The express arrived last.', 'screen':'Two trains',
            'label':'Train race','prop':'timer'}, {'text':'The next beat reveals the answer.'}],
            'hook_options':[{'text':'The express arrived last.','first_visible_action':'Unrendered scene'}]}
        with patch.object(run,'agent',return_value={'approved':False}) as agent:
            run.check_feed(story)
            role,preview=agent.call_args.args
            self.assertEqual(set(preview),{'title','opening','headline','label','prop','brief_headline','next_narration','story_arc'})
            self.assertEqual(preview['brief_headline'],'A story about express trains')
            self.assertEqual(preview['next_narration'],'The next beat reveals the answer.')
            self.assertEqual(preview['story_arc'],['The express arrived last.','The next beat reveals the answer.'])
            self.assertNotIn('next_line',preview)
            self.assertNotIn('visible_action',preview)
            story['title']='Why did the express arrive last?'
            run.check_feed(story)
            self.assertNotEqual(agent.call_args.args[0],role)
            run.packet['topic']=story['title']+' Show the two routes.'
            run.check_feed(story)
            self.assertTrue(agent.call_args.args[1]['title_from_brief'])

    def test_feed_only_reviews_renderable_question_covers(self):
        run=object.__new__(worker.Run)
        run.packet={'topic':'A phone model project','discovery':True,'visual':'reel','opening_plate':True}
        valid='Can you prove the model ran on your phone?'
        too_long='Portfolio mein on-device AI aur SLM kaise verify karein?'
        story={'title':valid,'titles':[valid,too_long,'A statement'],
               'beats':[{'text':valid,'screen':'Phone model'}, {'text':'Show a local trace.','screen':'Trace'}]}
        with patch.object(run,'agent',return_value={'approved':True}) as agent:
            run.check_feed(story)
        self.assertEqual(agent.call_args.args[1]['question_options'],[valid])

    def test_episode_title_replaces_default_branding(self):
        def headings(title='',series=''):
            calls=[]
            canvas=media.Image.new('RGB',(720,1280))
            cinema.title(canvas,'What changed?','macro',lambda draw,text,*args,**kw:calls.append(text),
                         render.font,opening_title=title,series=series)
            return calls
        self.assertEqual(headings('Why is my phone slow?'),['Why is my phone slow?','What changed?'])
        self.assertEqual(headings('What changed?'),['What changed?'])
        self.assertEqual(headings(),['What changed?'])
        self.assertEqual(headings(series='Android Lab'),['Android Lab','What changed?'])
    def test_overlong_title_uses_a_readable_alternative(self):
        story={'title':'A'*56,'titles':['A'*56,'Why did the phone freeze?','A short option']}
        worker.validate_title(story)
        self.assertEqual(story['title'],'Why did the phone freeze?')
        story.update(title='A'*56,titles=['A'*56,'B'*56,'C'*56])
        with self.assertRaises(ValueError): worker.validate_title(story)
    def test_question_titles_survive_fallback(self):
        story=dict(title='The screen went dark',titles=['The screen went dark','Why did the screen go dark?','Black display'])
        worker.validate_title(story,question=True)
        self.assertEqual(story['title'],'Why did the screen go dark?')
        story=dict(title='A statement',titles=['A statement','Another statement','One more'])
        with self.assertRaisesRegex(ValueError,'question title'):worker.validate_title(story,question=True)
        selected='Portfolio mein on-device AI aur SLM kaise verify karein?'
        story=dict(title=selected,titles=[selected,'Interview mein offline AI?','SLM offline?'])
        with self.assertRaisesRegex(ValueError,'Selected question title does not fit'):
            worker.validate_title(story,question=True)
        self.assertEqual(story['title'],selected)

    def test_selected_cut_includes_shared_and_unscoped_defects(self):
        issues=[{'version':1},{'versions':[1,2]},{'version':2},{'severity':'major'}]
        self.assertEqual(worker.selected_defects({'defects':issues},2),issues[1:])
        self.assertEqual(worker.selected_defects({'defects':issues},1),[issues[0],issues[1],issues[3]])
    def test_explicit_caveat(self):
        self.story['beats'][4]['text']='Faster results aren’t guaranteed.'
        self.story['beats'][4]['screen']='No speed guarantee'
        media.validate(self.story)
        self.story['beats'][4]['text']='Faster results guaranteed.'
        with self.assertRaises(ValueError): media.validate(self.story)
    def test_reuse_only_matching_speech_timing(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            wav=path/'beat0.wav'
            wav.write_bytes(b'same recording')
            beat={'speech':'नमस्ते','text':'Namaste'}
            segment={'expected':beat['speech'],'display':beat['text'],'heard':'नमस्ते'}
            media.save(path/'beat0.json',{'words':['Namaste']})
            media.save(path/'beat0.recognition',{'audio':media.hashlib.sha256(wav.read_bytes()).hexdigest(),'segment':segment})
            with patch('faster_whisper.WhisperModel',side_effect=ValueError('new decode required')):
                self.assertEqual(media.mixed_timing(path,[beat]),[segment])
                with self.assertRaisesRegex(ValueError,'new decode required'):
                    media.mixed_timing(path,[dict(beat,text='Changed')])
                wav.write_bytes(b'new recording')
                with self.assertRaisesRegex(ValueError,'new decode required'):
                    media.mixed_timing(path,[beat])
    def test_spoken_alias(self):
        self.story['beats'][0].update(text='Cue Bee is waiting.',screen='QB')
        self.assertEqual(media.pronunciations(self.story,{'pronunciation':{'QB':'Cue Bee, pronounced as written'}}),{'Cue Bee':'QB'})
        cues=[{'term':'QB','speech':'क्यू बी','cue':'Say both letters'}]
        self.assertEqual(media.pronunciations(self.story,{'pronunciation':cues}),{})
        self.story['beats'][1]['ids']=['Q1']
        self.story['beats'][-1]['screen']='Get [APP NAME]'
        with self.assertRaises(ValueError): media.validate(self.story)
    def test_question_limit(self):
        packet={'answers':{},'assumptions':[]}
        q=lambda n:dict(question=str(n),why_material='Changes audience',default_if_unanswered='Students')
        for n in (0,1,2):
            self.assertEqual(len(worker.question_set(packet,'writer',{'questions':[q(n),q(n)]})),1)
        self.assertEqual(worker.question_set(packet,'writer',{'questions':[q(3)]}),[])
        self.assertEqual(len(packet['assumptions']),1)
    def test_envelope(self):
        valid=dict(schema_version=1,status='complete',questions=[],artifacts=[],assumptions=[],handoff={})
        worker.validate_response(valid)
        for key in valid:
            with self.assertRaises(Exception): worker.validate_response({k:v for k,v in valid.items() if k!=key})
    def test_writer_approval_request_reaches_the_script_review(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            studio.write(p/'packet.json',dict(answers={},assumptions=[]))
            studio.write(p/'state.json',dict(history=[]))
            run=worker.Run(p)
            question=dict(question='Approve this opening?',why_material='Opening',default_if_unanswered='Review it')
            response=dict(status='needs_user_input',assumptions=[],questions=[question],
                          handoff={'title':'One tap, two orders','beats':[{'text':'Check the logs.'}]})
            with patch.object(worker,'invoke',return_value=response):
                self.assertEqual(run.agent('writer-critique-1'),response['handoff'])
                self.assertEqual(studio.read(p/'packet.json')['assumptions'],['Review it'])
                response['handoff']={}
                with self.assertRaises(worker.Block): run.agent('writer-critique-2')

    def test_pending_render_proposal_is_not_a_review_verdict(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            studio.write(p/'packet.json',dict(answers={},assumptions=[]))
            studio.write(p/'state.json',dict(history=[]))
            proposal={'repairs':[{'shot':0,'sideBySide':True}],'verification':{'status':'pending_render_review'}}
            response=dict(status='blocked',questions=[],assumptions=[],handoff=proposal)
            with patch('worker.invoke',return_value=response),patch('studio.DATA',p):
                run=worker.Run(p)
                self.assertEqual(run.agent('editor-visual-repair'),proposal)
                with self.assertRaises(worker.Block): run.agent('editor-visual-final')
                with self.assertRaises(worker.Block): run.agent('review')
                proposal['verification']['status']='unresolved'
                with self.assertRaises(worker.Block): run.agent('editor-visual-repair-retry')

    def test_review_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            studio.write(p/'packet.json',dict(answers={},assumptions=[]))
            studio.write(p/'state.json',dict(history=[]))
            response=dict(schema_version=1,status='complete',questions=[],artifacts=[],assumptions=[],handoff={})
            with patch('worker.invoke',return_value=response) as invoke,patch('studio.DATA',p):
                for _ in range(2):
                    run=worker.Run(p)
                    run.agent('review')
                    run.agent('comparison')
                self.assertEqual(invoke.call_count,2)
    def test_score(self):
        report={'scores':{k:4 for k in worker.CRITERIA}}
        self.assertEqual(worker.score(report),4)
        report['scores']['hook']=6
        with self.assertRaises(ValueError): worker.score(report)
    def test_hinglish_caveat(self):
        story=media.load(Path('hinglish-pilot.json'))
        media.validate(story)
        story['beats'][4]['text']='Faster replies ki guarantee hai.'
        with self.assertRaises(ValueError): media.validate(story)
    def test_cinematic_framing(self):
        for mode in ('wide','macro','reverse','insert','presenter'):
            for pos in (0,.5,1):
                actor,prop=cinema.layout(mode,pos)
                if prop:
                    x,y,scale=prop
                    self.assertGreaterEqual(x-140*scale,10)
                    self.assertLessEqual(x+140*scale,710)
                    self.assertGreaterEqual(y-220*scale,284)
                    self.assertLessEqual(y+220*scale,965)
                if actor and prop: self.assertNotEqual(actor[0],prop[0])
    def test_caption_numbers_and_missing_words(self):
        text='Base model ke weights four bits mein store hote hain.'
        words=[dict(text=word,start=i/3,end=(i+1)/3) for i,word in enumerate(text.split())]
        beat=dict(text=text,words=words,end_frame=120)
        story=dict(language='hinglish',beats=[beat])
        with tempfile.TemporaryDirectory() as path:
            captions=media.write_captions(Path(path),story)
            self.assertTrue(any('four bits' in caption['text'] for caption in captions))
            self.assertEqual(' '.join(c['text'] for c in captions),text)
            beat['words'].pop()
            with self.assertRaises(ValueError): media.write_captions(Path(path),story)
    def test_critic_correction_requires_second_verdict(self):
        run=worker.Run.__new__(worker.Run)
        story=copy.deepcopy(self.story)
        story['language']='english'
        original=copy.deepcopy(story['beats'][1:])
        feedback={'findings':[dict(line='Beat 1 — opening',severity='blocker')],
                  'corrected_lines':['The result came early.']}
        with patch.object(run,'agent',return_value={'approved':True}) as critic:
            run.repair_rejected_lines(story,feedback,'payoff')
            critic.assert_called_once()
        self.assertEqual(story['hook'],feedback['corrected_lines'][0])
        self.assertEqual(original,story['beats'][1:])
        with patch.object(run,'agent',return_value={'approved':False,'findings':['Unclear']}):
            with self.assertRaises(worker.Block):run.repair_rejected_lines(story,feedback,'payoff')
    def test_critic_line_numbers(self):
        for line in (1,'1. Opening','Beat 1 — opening'):
            self.assertEqual(worker.finding_beat({'line':line}),0)
        self.assertEqual(worker.finding_beat({'beat':0}),0)
        self.assertIsNone(worker.finding_beat({'line':'Opening'}))
        beats=[{'text':'Original sentence.'},{'text':'A different ending.'}]
        self.assertEqual(worker.finding_beat({'line':'Beat 1 · A different ending.'},beats),1)
    def test_voice_pickup_rebinds_scene_cues(self):
        before={'prop':'phone','camera_mode':'wide','scene':{'mode':'cards','change_word':3,'pulse_words':[1,3]},
                'words':[{'text':w} for w in 'The old status changed'.split()]}
        after={'prop':'phone','words':[{'text':w} for w in 'The status changed'.split()]}
        worker.preserve_scene(before,after)
        self.assertEqual(after['scene']['change_word'],2)
        self.assertEqual(after['scene']['pulse_words'],[2])
        self.assertEqual(before['scene']['change_word'],3)
    def test_pickup_rebinds_teaching_without_inventing_missing_cues(self):
        original={'prop':'phone','scene':{'teaching':{'kind':'request-path','sendWord':1,'resultWord':3}},
                  'words':[{'text':w} for w in 'Now send then receive'.split()]}
        revised={'prop':'phone','words':[{'text':w} for w in 'Send then receive'.split()]}
        worker.preserve_scene(original,revised)
        self.assertEqual(revised['scene']['teaching']['sendWord'],0)
        self.assertEqual(revised['scene']['teaching']['resultWord'],2)
        missing={'prop':'phone','words':[{'text':'Wait'}]}
        worker.preserve_scene(original,missing)
        self.assertNotIn('teaching',missing['scene'])
        self.assertEqual(original['scene']['teaching']['sendWord'],1)

    def test_pickup_preserves_the_measured_interaction(self):
        original={'prop':'phone','scene':{'mode':'cards','control':'Run','pulse_words':[1],
            'change_word':3,'title_word':3,'route':{'from':'App','to':'Server','send_word':1,'reply_word':3}},
            'words':[{'text':word} for word in 'Now send and wait'.split()]}
        revised={'prop':'phone','words':[{'text':word} for word in 'Send and wait here'.split()]}
        worker.preserve_scene(original,revised)
        self.assertEqual(revised['scene']['pulse_words'],[0])
        self.assertEqual(revised['scene']['title_word'],2)
        self.assertEqual(revised['scene']['route']['reply_word'],2)
        self.assertEqual(original['scene']['route']['reply_word'],3)
        removed={'prop':'phone','words':[{'text':'Send'}]}
        worker.preserve_scene(original,removed)
        self.assertNotIn('scene',removed)
    def test_two_card_visual(self):
        beat=dict(prop='phone',label='Example',scene={'mode':'cards','rows':['First item','Second item']})
        frame=render.scene_graphic(beat,.5,0,False)
        self.assertNotEqual(frame.crop((0,0,280,160)).tobytes(),frame.crop((0,160,280,320)).tobytes())
        beat['scene']['rows'][1]='123'
        with self.assertRaises(ValueError): render.scene_graphic(beat,.5,0,False)
    def test_comparison_preserves_units_and_ignores_non_numeric_labels(self):
        self.assertEqual(render.comparison_values('42 ms vs 7 ms'),['42 ms','7 ms'])
        self.assertEqual(render.comparison_values('8 GB → 2 GB'),['8 GB','2 GB'])
        self.assertIsNone(render.comparison_values('First input vs output'))
        self.assertIsNone(render.comparison_values('Version 1 vs unknown'))
        canvas=media.Image.new('RGB',(720,1280))
        render.comparison_plate(canvas,['42 ms','7 ms'])
        self.assertEqual(canvas.getpixel((108,380)),(255,253,247))
        self.assertEqual(canvas.getpixel((108,620)),(245,167,126))
    def test_visual_change_follows_word(self):
        beat=dict(prop='phone',label='Result',start_frame=90,end_frame=210,
                  words=[{'start':3.2},{'start':4.6},{'start':5.5}],
                  scene=dict(mode='cards',rows=['Original','Pending'],rows_after=['Original','Complete'],change_word=1))
        self.assertIn(138,render.review_frames(beat))
        self.assertIn(150,render.review_frames(beat))
        beat['scene']=render.scene_timing(beat)
        first=render.scene_graphic(beat,.39,0,False)
        second=render.scene_graphic(beat,.4,0,False)
        self.assertEqual(first.crop((0,0,280,165)).tobytes(),second.crop((0,0,280,165)).tobytes())
        self.assertNotEqual(first.tobytes(),second.tobytes())
        beat['scene']['change_word']=9
        with self.assertRaises(ValueError): render.scene_timing(beat)
    def test_review_samples_cross_shot_boundaries(self):
        beat=dict(start_frame=96,end_frame=270,words=[{'start':6.52}],
                  scene=dict(switch_word=0),effects=[dict(type='tap',word=0)])
        frames=render.review_frames(beat)
        self.assertTrue({96,150,195,196,240,269}.issubset(frames))
    def test_illustrative_number_requires_spoken_match(self):
        beat=dict(text='Chaar baje',screen='4 baje',label='Result')
        media.spell_example_numbers(beat)
        self.assertEqual(beat['screen'],'Chaar baje')
        beat.update(screen='5 baje')
        media.spell_example_numbers(beat)
        self.assertEqual(beat['screen'],'5 baje')
    def test_numbers_in_claims_match_whole_quantities(self):
        self.assertEqual(media.claim_numbers('1,000,000 rows, 1,20,000 users and 10,000 sessions'),{1000000,120000,10000})
        self.assertEqual(media.display_numbers('1, 2 and 3,4'),{1,2,3,4})
        claims=[{'id':'a','claim':'Ten thousand requests.'}]
        self.assertEqual(media.unsupported_numbers(claims,['a'],'10,000 requests')[0],set())
        self.assertEqual(media.unsupported_numbers(claims,['a'],'10 requests')[0],{10})
        self.assertEqual(media.unsupported_numbers(claims,['a'],'1,000 requests')[0],{1000})
        self.assertEqual(media.claim_numbers('Two hours and twelve minutes, forty jobs, one hundred and sixty-six runs, exit code zero.'),{2,12,40,166,0})
        self.assertEqual(media.claim_numbers('An estimate of eight to twelve hours and 118 configurations.'),{8,12,118})
        beat=self.story['beats'][0]
        claim=next(c for c in self.story['claims'] if c['id'] in beat['ids'])
        claim['claim']='Two hours and twelve minutes for forty jobs.'
        beat.update(screen='2h 12m',label='40 jobs')
        media.validate(self.story)
        beat.update(label='4 jobs')
        with self.assertRaisesRegex(ValueError,'unsupported screen numbers'): media.validate(self.story)
    def test_user_supplied_year_can_label_scene_without_authorizing_new_year(self):
        story=copy.deepcopy(self.story)
        story['topic']='How on-device AI can help your career in 2027'
        story['beats'][0]['screen']='2027 interview check'
        media.validate(story)
        story['beats'][0]['screen']='2028 interview check'
        with self.assertRaisesRegex(ValueError,'unsupported screen numbers'):
            media.validate(story)
    def test_director_cannot_erase_approved_screen_or_label(self):
        approved={'screen':'Can AI code overcharge?','label':'AI code review'}
        self.assertEqual(worker.required_shot_text({'screen':'','label':''},approved),
                         ('Can AI code overcharge?','AI code review'))
        self.assertEqual(worker.required_shot_text({'screen':'New view','label':'Evidence'},approved),
                         ('New view','Evidence'))

    def test_director_recovers_unverified_transition_label_without_losing_board(self):
        original=copy.deepcopy(self.story['beats'])
        beat=self.story['beats'][0]
        beat['visual_ids']=beat['ids']
        beat['scene']={'after_screen':'Result 987654321','rows_after':['Input','Result']}
        beat['direction']={'scene':beat['scene']}
        with self.assertRaisesRegex(ValueError,'unsupported screen numbers'):
            media.validate(self.story)
        for other in self.story['beats'][1:]:
            other['visual_ids']=other['ids']
        worker.retain_sourced_labels(self.story,original)
        media.validate(self.story)
        self.assertNotIn('after_screen',beat['direction']['scene'])
        self.assertEqual(beat['scene']['rows_after'],['Input','Result'])

    def test_english_transcription_records_verification_only_for_matching_words(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp, patch('faster_whisper.WhisperModel') as model:
            path=Path(tmp)
            media.save(path/'storyboard.json',[{'text':'The test did not fail.'}])
            transcribe=model.return_value.transcribe
            transcribe.return_value=([SimpleNamespace(text='The test did not fail.')],None)
            media.transcribe(path)
            self.assertTrue(media.load(path/'speech-check.json')['verified'])
            transcribe.return_value=([SimpleNamespace(text='The test did fail.')],None)
            with self.assertRaisesRegex(ValueError,'Speech mismatch'):
                media.transcribe(path)
            self.assertFalse(media.load(path/'speech-check.json')['verified'])

    def test_english_recognition_preserves_numbers_and_negatives(self):
        self.assertEqual(media.normalized_english('Does your résumé prove it?',{}),
                         media.normalized_english('Does your resume prove it?',{}))
        self.assertEqual(media.normalized_english('To review the checkout',{}),media.normalized_english('Too review the check out',{}))
        self.assertNotEqual(media.normalized_english('Two orders',{}),media.normalized_english('Too orders',{}))
        self.assertEqual(media.normalized_english('The backend expects four zero four',{}),media.normalized_english('The back end expects 404',{}))
        self.assertEqual(media.normalized_english('Return a status code of five zero three',{}),media.normalized_english('Return a status code of 503',{}))
        self.assertNotEqual(media.normalized_english('Return four zero four',{}),media.normalized_english('Return 403',{}))
        self.assertNotEqual(media.normalized_english('Read 4 0 4',{}),media.normalized_english('Read 404',{}))
        self.assertNotEqual(media.normalized_english('Return four zero four',{}),media.normalized_english('Return for offer',{}))
        self.assertEqual(media.normalized_english('What’ll happen at twelve percent?',{}),media.normalized_english('What will happen at 12%?',{}))
        self.assertNotEqual(media.normalized_english('12%',{}),media.normalized_english('12',{}))
        self.assertEqual(media.normalized_english('10,000 users',{}),media.normalized_english('10000 users',{}))
        self.assertNotEqual(media.normalized_english('10,000',{}),media.normalized_english('1,000',{}))
        expected='Forty runs, eight to twelve hours, exit code zero, one hundred and sixty-six experiments. Trainer dot train.'
        heard='40 runs, 8 to 12 hours, exit code 0, 166 experiments. trainer.train.'
        self.assertEqual(media.normalized_english(expected,{}),media.normalized_english(heard,{}))
        self.assertNotEqual(media.normalized_english(expected,{}),media.normalized_english(heard.replace('40','4'),{}))
        self.assertNotEqual(media.normalized_english('The run did not fail',{}),media.normalized_english('The run did fail',{}))
        self.assertNotEqual(media.normalized_english('AI can help',{}),media.normalized_english('I can help',{}))
        self.assertEqual(media.normalized_english('We have two GPUs',{}),['we','have','2','gpus'])
        self.assertNotEqual(media.normalized_english('We have two GPUs',{}),media.normalized_english('We have to GPUs',{}))
        self.assertEqual(media.normalized_english('one hundred and sixteen',{}),['116'])
        self.assertEqual(media.normalized_english('I tried two different settings',{}),media.normalized_english('I tried 2 different settings',{}))
        self.assertEqual(media.normalized_english('model dot generate',{}),media.normalized_english('model.generate',{}))
        self.assertEqual(media.normalized_english('Read userName',{}),media.normalized_english('Read user name',{}))
        self.assertNotEqual(media.normalized_english('Read userName',{}),media.normalized_english('Read name',{}))
        self.assertNotEqual(media.normalized_english('undefined',{}),media.normalized_english('defined',{}))
    def test_end_hold_preserves_voice_and_resolves_effect(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            beats=[]
            for i in range(3):
                start=i*2
                beats.append(dict(text='Check',start_frame=start*30,end_frame=(start+2)*30,fps=30,
                    words=[dict(text='Check',start=start+1,end=start+1.5)],
                    visemes=[dict(text='aa',start=start+1,end=start+1.5)]))
            beats[1].update(scene=dict(rows_after=['A','B'],change_word=0),effects=[dict(type='tap',at=.4)])
            original=np.zeros(6*media.RATE)
            original[7200:30000]=3000
            original[5*media.RATE:]=4500
            mix.apply(path,original,beats,leveled=True)
            media.save(path/'audio.json',{'duration':6})
            story=dict(beats=beats)
            media.finish_timing(path,story)
            self.assertAlmostEqual(media.load(path/'audio.json')['sfx'][0]['at'],3)
            self.assertEqual(beats[1]['end_frame'],beats[2]['start_frame'])
            self.assertGreaterEqual(beats[1]['end_frame']-90,98)
            self.assertEqual(beats[2]['words'][0]['start'],beats[2]['start_frame']/30+1)
            with media.wave.open(str(path/'narration.wav')) as f:
                corrected=f.readframes(f.getnframes())
            self.assertEqual(corrected[-2*media.RATE:],original.astype('<i2').tobytes()[-2*media.RATE:])
            end=beats[-1]['end_frame']
            media.finish_timing(path,story)
            self.assertEqual(beats[-1]['end_frame'],end)
    def test_effects_are_separate_from_narration(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            speech=np.zeros(24000)
            speech[7200:21000]=12000*np.sin(np.arange(13800)*.13)
            beat=dict(start_frame=0,end_frame=30,fps=30,words=[dict(text='Hello',start=.3,end=.8)],
                      effects=[dict(type='tap',at=.04),dict(type='tap',at=.18)])
            report=mix.apply(Path(folder),speech,[beat])
            self.assertEqual(report['narration']['lead_in'],.3)
            self.assertEqual(report['mix']['lead_in'],.04)
            self.assertEqual(report['mix']['clipped_samples'],0)
            self.assertEqual([event['at'] for event in report['effects']],[.04,.18])

    def test_passive_control_has_no_tap_and_does_not_require_pulse_words(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            media.save(path/'audio.json',{'duration':1})
            media.save(path/'mix-check.json',{'mix':{}})
            for scene in ({'control':'Wait'}, {'control':'Wait','control_disabled':True}):
                beats=[{'scene':scene,'effects':[]},{'scene':{}}]
                media.finish_timing(path,{'beats':beats})
                self.assertEqual(beats[0]['effects'],[])

    def test_reel_hold_never_creates_a_multi_second_silent_gap(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            beats=[]
            for i in range(3):
                start=i*2
                beats.append(dict(text='Check',start_frame=start*30,end_frame=(start+2)*30,fps=30,
                    words=[dict(text='Check',start=start+.1,end=start+1.85)],
                    visemes=[dict(text='aa',start=start+.1,end=start+1.85)]))
            beats[1]['scene']=dict(rows_after=['A','B'],change_word=0)
            audio=np.zeros(6*media.RATE)
            for i in range(3):
                audio[round((2*i+.1)*media.RATE):round((2*i+1.85)*media.RATE)]=3000
            mix.apply(path,audio,beats,leveled=True)
            media.save(path/'audio.json',{'duration':6})
            story=dict(beats=beats,visual='reel')
            media.finish_timing(path,story)
            self.assertLess(media.load(path/'mix-check.json')['mix']['longest_pause'],.9)
            self.assertFalse(media.shorten_result_pause(path,story))
            self.assertEqual(beats[1]['end_frame'],beats[2]['start_frame'])
            self.assertAlmostEqual(beats[2]['words'][0]['start'],beats[2]['start_frame']/30+.1)
    def test_headline_with_arrow(self):
        image=render.Image.new('RGB',(720,1280))
        render.aligned(render.ImageDraw.Draw(image),'Start → Finish',media.ZONES['headline'],68)
        self.assertIsNotNone(image.getbbox())
        with self.assertRaises(ValueError):
            render.aligned(render.ImageDraw.Draw(image),'\U0010ffff',media.ZONES['headline'],68)
    def test_subtitle_spans_and_sentence_breaks(self):
        text='I checked the log. I ran trainer dot train. A I works!'
        words=[dict(text=w,start=i*.2,end=i*.2+.18) for i,w in enumerate(text.split())]
        beat=dict(text=text,end_frame=100,words=words)
        with tempfile.TemporaryDirectory() as path:
            folder=Path(path)
            result=media.write_captions(folder,dict(beats=[beat],pronunciations={'trainer dot train':'trainer.train()'}))
            self.assertEqual([c['text'] for c in result],['I checked the log.','I ran trainer.train().','AI works!'])
            cues=media.load(folder/'timing.json')['subtitle_cues']
            self.assertEqual(cues[1]['words'][-1],dict(text='trainer.train().',start=words[6]['start'],end=words[8]['end'],literal=True))
            self.assertEqual(cues[2]['words'][1]['start'],words[-1]['start'])
            self.assertIn('trainer.train().',(folder/'subtitles.srt').read_text())
    def test_pronunciation_from_reveal(self):
        story={'beats':[dict(text='Call step dot run.',screen='Start',label='Run',scene={'after_screen':'step.run()'})]}
        self.assertEqual(media.pronunciations(story,{'pronunciation':{'step.run()':'step dot run'}}),{'step dot run':'step.run()'})

    def test_anchored_mixed_language_timing(self):
        from types import SimpleNamespace
        heard=[SimpleNamespace(word=w,start=t,end=t+.1) for w,t in [('एक',0),('तीन',.7),('चार',1.1)]]
        times=media.align_recognition('ek do teen chaar'.split(),'एक दो तीन चार',heard)
        self.assertEqual(list(times[:4]),[0,.35,.7,1.1])

    def test_caption_punctuation_before_letter(self):
        text='First option, A. Next choice, B.'
        beat=dict(text=text,end_frame=180,words=[dict(text=w,start=i,end=i+1) for i,w in enumerate(text.split())])
        with tempfile.TemporaryDirectory() as path:
            result=media.write_captions(Path(path),dict(language='hinglish',beats=[beat]))
            self.assertEqual([item['text'] for item in result],['First option, A.','Next choice, B.'])
    def test_spoken_property_paths_stay_together_with_the_original_timing(self):
        words=[dict(text=w,start=i,end=i+1) for i,w in enumerate('Use ‘state dot userName.’ Then retry.'.split())]
        visible=media.display_words(words,{})
        self.assertEqual(visible[1],dict(text='‘state.userName’.',start=1,end=4))
        self.assertEqual([len(g) for g in media.caption_groups(visible,[],'english')],[2,2])
        plain=[dict(text=w,start=i,end=i+1) for i,w in enumerate('A red dot appears'.split())]
        self.assertEqual(media.display_words(plain,{}),plain)
    def test_english_captions_keep_connectors_with_their_phrases(self):
        text='Replay the same test with the cache enabled. Check both values and the final result.'
        words=[dict(text=w,start=i*.3,end=i*.3+.28) for i,w in enumerate(text.split())]
        groups=list(media.caption_groups(words,[],'english'))
        self.assertEqual([w for group in groups for w in group],words)
        self.assertEqual([group[-1]['text'] for group in groups],['test','enabled.','result.'])
    def test_lips_follow_distinct_visemes(self):
        closed=render.mouth_shape('PP',2)
        rounded=render.mouth_shape('O',2)
        open_mouth=render.mouth_shape('aa',2)
        self.assertLess(closed.getbbox()[3]-closed.getbbox()[1],rounded.getbbox()[3]-rounded.getbbox()[1])
        self.assertNotEqual(rounded.tobytes(),open_mouth.tobytes())
        self.assertNotEqual(closed.tobytes(),render.mouth_shape('PP',4).tobytes())

    def test_interaction_renders_press_before_result(self):
        beat={'prop':'phone','start_frame':0,'end_frame':120,'label':'Print',
              'words':[{'start':v} for v in (.3,1,2,3)],
              'scene':dict(mode='cards',control='Print',pulse_words=[1,2],change_word=3,
                           rows=['Document','Queued'],rows_after=['Document','Printed'])}
        beat['scene']=render.scene_timing(beat)
        frames=[render.scene_graphic(beat,t,0,False) for t in (.1,.25,.5,.8)]
        self.assertEqual(len(set(frame.tobytes() for frame in frames)),4)
        self.assertEqual(frames[0].getpixel((40,197)),frames[2].getpixel((40,197)))
        self.assertNotEqual(frames[0].getpixel((40,197)),frames[3].getpixel((40,197)))
        self.assertTrue({30,34,60,64,90}<=set(render.review_frames(beat)))

    def test_disabled_control_renders_without_a_spoken_tap(self):
        beat={'prop':'phone','start_frame':0,'end_frame':90,'label':'Result',
              'words':[{'start':.3,'end':.5}],
              'scene':{'mode':'cards','control':'Retry','control_disabled':True,
                       'rows':['Request','Waiting']}}
        beat['scene']=render.scene_timing(beat)
        self.assertNotIn('pulse_at',beat['scene'])
        self.assertTrue(render.review_frames(beat))
        frame=render.scene_graphic(beat,.5,0,False)
        self.assertEqual(frame.size,(280,440))

    def test_animated_stack_and_reply_cues(self):
        stack={'prop':'stack','label':'Frozen base'}
        before=render.scene_graphic(stack,.15,0,False)
        after=render.scene_graphic(stack,.72,0,False)
        self.assertEqual(before.crop((0,220,280,440)).tobytes(),after.crop((0,220,280,440)).tobytes())
        self.assertNotEqual(before.tobytes(),after.tobytes())
        scene={'mode':'replies','names':['Original','Adapted'],'replies':['Send it today.','Please send it.'],
               'first_word_at':1,'full_reply_at':2}
        beat={'prop':'timer','label':'Replies','scene':scene,'start_frame':0,'end_frame':120,
              'words':[{'start':s} for s in (0,1.5,2.5)]}
        frames=[render.scene_graphic(beat,t,0,False) for t in (.1,.3,.4,.65,.95)]
        self.assertEqual(len(set(frame.tobytes() for frame in frames)),5)
        clock=(85,233,195,343)
        self.assertEqual(frames[2].crop(clock).tobytes(),frames[4].crop(clock).tobytes())
        self.assertNotEqual(frames[0].crop(clock).tobytes(),frames[1].crop(clock).tobytes())
    def test_mix(self):
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            speech=np.zeros(24000)
            speech[7200:21000]=20000*np.sin(np.arange(13800)*.13)
            report=mix.apply(Path(folder),speech,[{'words':[{'text':'Hello?','start':.3,'end':.8}]}])
            self.assertEqual(report['mix']['clipped_samples'],0)
            self.assertAlmostEqual(report['mix']['lead_in'],.3,places=2)
    def test_review_repair_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            data=copy.deepcopy(self.story)
            media.save(path/'storyboard.json',data['beats'])
            for name in ('cut1.mp4','cut2.mp4','narration.mp3'):
                (path/name).write_bytes(b'x')
            for n in (1,2): media.Image.new('RGB',(2520,640)).save(path/f'board{n}.png')
            report={'scores':{k:4 for k in worker.CRITERIA},'defects':[{'severity':'high'}],
                    'repair':{'shot':0,'screen':'Phone AI?','label':'On device','prop':'phone',
                              'scene':{'prop':'phone','mode':'single','poses':[0,4]}}}
            compared={'scores':{k:4 for k in worker.CRITERIA},'best_version':2}
            run=object.__new__(worker.Run)
            run.path=path
            film=type('Film',(),{'beats':data['beats']})()
            media.save(path/'speech-check.json',{'verified':True})
            with patch.object(run,'listen_selected',return_value={'approved':True}) as listener,patch.object(run,'render') as render_mock,patch.object(run,'review',side_effect=[report,compared]) as reviewer,patch.object(run,'agent',return_value={'approved':True}),patch('worker.Film') as film_type,patch('worker.state') as state:
                film_type.return_value.frame.return_value=media.Image.new('RGB',(720,1280))
                data['beats'][0].update(start_frame=0,end_frame=90)
                run.finish(film,data)
                self.assertEqual(render_mock.call_count,2)
                self.assertEqual(reviewer.call_count,2)
                listener.assert_called_once_with(2)
                self.assertEqual(state.call_args.kwargs['winner'],2)
                self.assertTrue((path/'both.zip').exists())
    @unittest.skipUnless(Path('fixture/cut1.mp4').exists(),'Full local render fixture required')
    def test_artifacts(self):
        for name in ['narration.wav','narration.mp3','voice.json','storyboard.json','timing.json','subtitles.srt','board1.png','performance.mp4','cut1.mp4','checks1.json','speech-check.json','Bit.blend']:
            self.assertGreater((Path('fixture')/name).stat().st_size,0)
        self.assertEqual(media.load(Path('fixture/speech-check.json'))['differences'],[])

class Portal(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        self.data=root
        (root/'access').write_text('test-token')
        (root/'runs').mkdir()
        for key,value in [('DATA',root),('RUNS',root/'runs')]:
            p=patch.object(studio,key,value)
            p.start()
            self.addCleanup(p.stop)
        self.client=studio.app.test_client()
        self.h={'X-Studio':'1'}

    def test_long_form_request_queues_a_short_and_exposes_scope_notice(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Give me 10 hours of video about drones.'},headers=self.h)
        self.assertEqual(result.status_code,201)
        self.assertEqual(result.json['status'],'queued')
        self.assertIn('series plan',result.json['scope_notice'])
        packet=studio.read(studio.RUNS/result.json['id']/'packet.json')
        self.assertEqual(packet['long_output_seconds'],36000)
        self.assertEqual(packet['target_seconds'],50)
        self.assertEqual(self.client.get('/api/jobs/'+result.json['id']).json['scope_notice'],result.json['scope_notice'])

    def test_silent_artist_checkpoint_retries_once_without_resetting_budget(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'A practical cache test','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        started=time.time()-60
        studio.state(path,status='running',stage='artist',production_started=started)
        studio.write(path/'story.json',{'beats':[]})
        studio.write(path/'director.json',{'shots':[]})
        self.assertTrue(worker.resume_checkpoint(path))
        self.assertFalse(worker.resume_checkpoint(path))
        state=studio.read(path/'state.json')
        self.assertEqual(state['status'],'queued')
        self.assertEqual(state['production_started'],started)

    def test_codex_usage_requires_studio_session_and_only_returns_weekly_summary(self):
        self.assertEqual(self.client.get('/api/codex-usage').status_code,401)
        self.client.set_cookie('studio','test-token')
        with patch('codex_quota.current',return_value={'status':'ready','remainingPercent':58,'resetsAt':1900,'checkedAt':1000}):
            result=self.client.get('/api/codex-usage')
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json['remainingPercent'],58)
        self.assertNotIn('accountId',result.json)

    def test_queued_episode_can_run_next_without_deleting_other_jobs(self):
        self.client.set_cookie('studio','test-token')
        older=self.client.post('/api/jobs',data={'topic':'Older queued work'},headers=self.h).json
        pilot=self.client.post('/api/jobs',data={'topic':'Pilot'},headers=self.h).json
        response=self.client.post('/api/jobs/'+pilot['id']+'/priority',json={'rank':1},headers=self.h)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['focus_rank'],1)
        self.assertLess(worker.queue_priority(response.json),worker.queue_priority(older))
        self.assertEqual(studio.read(studio.RUNS/older['id']/'state.json')['status'],'queued')
        path=studio.RUNS/pilot['id']
        with studio.locked():
            revision,code=studio.queue_visual(path,studio.read(path/'state.json'),'reel',{})
        self.assertEqual(code,201)
        self.assertEqual(revision['focus_rank'],1)
        self.assertLess(worker.queue_priority(revision),worker.queue_priority(older))
        self.assertEqual(self.client.post('/api/jobs/'+pilot['id']+'/priority',json={'rank':3},headers=self.h).status_code,400)
        cleared=self.client.post('/api/jobs/'+pilot['id']+'/priority',json={'rank':0},headers=self.h)
        self.assertNotIn('focus_rank',cleared.json)

    def test_failed_artist_run_retries_from_verified_recording(self):
        self.client.set_cookie('studio','test-token')
        job=self.client.post('/api/jobs',data={'topic':'Explain an on-device AI workflow'},headers=self.h).json
        p=studio.RUNS/job['id']
        for name in ('story.json','research.json','audio-direction.json','audio.json'):
            studio.write(p/name,{'accepted':True})
        studio.write(p/'speech-check.json',{'verified':True})
        studio.write(p/'visual-overrides.json',{})
        info=studio.read(p/'state.json')
        info.update(status='failed',stage='artist',message='The artist plan could not render')
        studio.write(p/'state.json',info)
        result=self.client.post('/api/jobs/'+job['id']+'/retry',json={},headers=self.h)
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json['status'],'queued')
        self.assertEqual(result.json['production_retry'],1)
        self.assertTrue((p/'production-retry.json').exists())
        self.assertTrue((p/'audio.json').exists())

    def test_terminal_run_freezes_active_time_when_downloaded_later(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Budget example'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='running',production_started=time.time()-2)
        studio.state(path,status='needs_visual_review')
        used=studio.processing_used(studio.read(path/'state.json'))
        studio.state(path,expires=time.time()+86400)
        self.assertAlmostEqual(studio.processing_used(studio.read(path/'state.json')),used,delta=.01)
    def test_episode_view_groups_revisions_and_preserves_independent_briefs(self):
        self.client.set_cookie('studio','test-token')
        def create():
            result=self.client.post('/api/jobs',data={'topic':'Same prompt','visual':'reel'},headers=self.h)
            return studio.RUNS/result.json['id']
        first,other,archived=create(),create(),create()
        studio.write(self.data/'library.json',{'order':[first.name,other.name],'hidden':[archived.name]})
        studio.state(first,status='needs_visual_review')
        child=studio.RUNS/self.client.post('/api/jobs/'+first.name+'/remake',headers=self.h).json['id']
        url='/api/jobs?view=episodes'
        rows=self.client.get(url).json
        self.assertEqual([j['id'] for j in rows],[first.name,other.name])
        self.assertEqual(rows[0]['active_revision'],child.name)
        studio.state(child,status='failed')
        self.assertEqual([j['id'] for j in self.client.get(url).json],[first.name,other.name])
        future=create()
        self.assertIn(future.name,[j['id'] for j in self.client.get(url).json])
        self.assertEqual(len(self.client.get('/api/jobs').json),5)
        self.assertEqual(self.client.get('/api/jobs/'+archived.name).status_code,200)

    def test_shared_episode_link_reaches_latest_version_beyond_three_repairs(self):
        self.client.set_cookie('studio','test-token')
        created=self.client.post('/api/jobs',data={'topic':'One episode','visual':'reel'},headers=self.h)
        root=studio.RUNS/created.json['id']
        parent=root
        for number in range(5):
            child=studio.RUNS/(format(number+1,'032x'))
            child.mkdir()
            previous=studio.read(parent/'state.json')
            studio.write(child/'state.json',dict(previous,id=child.name,source=parent.name,
                status='quality_blocked',message='Draft ready',revision=None))
            studio.state(parent,revision=child.name)
            parent=child
        self.assertEqual(self.client.get('/api/jobs/'+root.name).json['latest_revision'],parent.name)

    def test_visual_repair_preserves_good_scenes_and_reverts_a_new_regression(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Drone example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        original=json.loads(Path('visual/presets/drone-plan.json').read_text())
        repaired=copy.deepcopy(original)
        original['scenes'][1]['title']='Held dip'
        repaired['scenes'][1]['title']='Premature recovery'
        repaired['scenes'][2]['title']='Better equal-lift view'
        studio.write(path/'plan.json',original)
        studio.write(path/'plan-repaired.json',repaired)
        studio.write(path/'review.json',{'approved':False,'findings':[],'spoken_defects':[]})
        studio.write(path/'comparison.json',{'approved':False,
            'findings':[{'timestamp':'8s','evidence':'Recovery starts before the sentence ends.'}],
            'spoken_defects':[{'beat':1,'quote':'stays low','evidence':'Visual changed early',
                'repair':'Fix the visual sequence'}],
            'soundtrack':{'silences':[],'clipped_samples':0}})
        studio.write(path/'speech-check.json',{'verified':True})
        (path/'mix.wav').write_bytes(b'audio')
        studio.state(path,status='quality_blocked',production_started=time.time()-20)
        with studio.locked():
            child,_=studio.queue_visual(path,studio.read(path/'state.json'),'reel',{},repair=True)
        child_path=studio.RUNS/child['id']
        plan=studio.read(child_path/'plan.json')
        self.assertEqual(plan['scenes'][1]['title'],'Held dip')
        self.assertEqual(plan['scenes'][2]['title'],'Better equal-lift view')
        self.assertEqual(child['auto_repair_count'],1)
        self.assertGreater(child['episode_processing_used'],0)
        self.assertEqual(studio.read(child_path/'visual-feedback.json')['visual_regressions'],[1])

    def test_store_defaults_and_episode_override(self):
        self.client.set_cookie('studio','test-token')
        url='https://play.google.com/store/apps/details?id=example.lesson'
        def submit(**fields):
            return self.client.post('/api/jobs',data=dict(topic='Demo',**fields),headers=self.h)
        self.assertEqual(submit(store_url=url.replace('play.google.com','example.net')).status_code,400)
        job=submit(app='Learn',store_url=url,remember_store='on')
        self.assertEqual(job.status_code,201)
        self.assertEqual(self.client.get('/api/store-settings').json,dict(app='Learn',store_url=url,app_rename_confirmed=False))
        blank=submit(store_url='')
        self.assertEqual(studio.read(studio.RUNS/blank.json['id']/'packet.json')['store_url'],'')
        self.assertEqual(studio.read(studio.RUNS/submit().json['id']/'packet.json')['store_url'],url)

    def test_confirmed_rename_survives_save_and_is_scoped(self):
        self.client.set_cookie('studio','test-token')
        url='https://play.google.com/store/apps/details?id=example.lesson'
        studio.write(self.data/'store-settings.json',dict(app='New Name',store_url=url,app_rename_confirmed=True))
        result=self.client.post('/api/jobs',data=dict(topic='Demo',remember_store='on'),headers=self.h)
        self.assertEqual(result.status_code,201)
        self.assertTrue(studio.read(self.data/'store-settings.json')['app_rename_confirmed'])
        result=self.client.post('/api/jobs',data=dict(topic='Demo',app='Different App',remember_store='on'),headers=self.h)
        self.assertFalse(studio.read(self.data/'store-settings.json')['app_rename_confirmed'])

    def test_voice_selection(self):
        self.client.set_cookie('studio','test-token')
        data={'topic':'voice test','language':'hinglish','voice':'male'}
        result=self.client.post('/api/jobs',data=data,headers=self.h)
        self.assertEqual(result.status_code,201)
        packet=studio.read(studio.RUNS/result.json['id']/'packet.json')
        self.assertEqual((packet['language'],packet['voice']),('hinglish','male'))
        for voice in ('eric','../male','unknown'):
            result=self.client.post('/api/jobs',data=dict(data,voice=voice),headers=self.h)
            self.assertEqual(result.status_code,400)
    def test_new_hinglish_project_uses_viewer_narration(self):
        self.client.set_cookie('studio','test-token')
        studio.write(self.data/'parler-status.json',{'status':'ready'})
        result=self.client.post('/api/jobs',data={'topic':'demo','language':'hinglish'},headers=self.h)
        self.assertEqual(result.status_code,201)
        self.assertEqual(result.json['voice'],'your voice')
        packet=studio.read(studio.RUNS/result.json['id']/'packet.json')
        self.assertTrue(packet['silent'])
        self.assertEqual(packet['language'],'hinglish')
    def test_silent_draft_can_request_visual_improvement_without_audio(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Offline demo','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.write(path/'plan.json',json.loads(Path('visual/presets/drone-plan.json').read_text()))
        studio.write(path/'visual-review3.json',{'approved':False,
            'findings':[{'timestamp':'00:12','evidence':'The result appears too late.',
                         'repair':'Move the visible result to its spoken cue.'}]})
        studio.write(path/'checks3.json',{'duration':54})
        (path/'cut3.mp4').write_bytes(b'silent video')
        studio.state(path,status='quality_blocked',stage='review',winner=3,
                     auto_repair_count=2,episode_processing_used=3000)
        detail=self.client.get('/api/jobs/'+path.name,headers=self.h)
        self.assertEqual(detail.status_code,200)
        self.assertEqual(detail.json['visual_review']['findings'][0]['timestamp'],'00:12')
        self.assertIn('cut3.mp4',detail.json['files'])
        url='/api/jobs/'+path.name+'/improve'
        response=self.client.post(url,headers=self.h)
        self.assertEqual(response.status_code,201)
        child=studio.RUNS/response.json['id']
        self.assertTrue(studio.read(child/'packet.json')['silent'])
        self.assertEqual(response.json['episode_processing_used'],0)
        self.assertEqual(response.json['auto_repair_count'],0)
        self.assertEqual(studio.read(child/'visual-feedback.json')['findings'][0]['timestamp'],'00:12')
        self.assertFalse((child/'mix.wav').exists())
        studio.state(child,episode_processing_used=3000,auto_repair_count=3)
        self.assertEqual(self.client.post(url,headers=self.h).json['id'],child.name)
        self.assertEqual(studio.read(child/'state.json')['episode_processing_used'],0)
    def test_silent_improvement_restores_required_reel_presentation(self):
        self.client.set_cookie('studio','test-token')
        studio.write(self.data/'visual-policy.json',{'reelStyle':'editorial','depthStyle':True,
            'productionVersion':2,'openingPlate':True,'mascot':'blender'})
        result=self.client.post('/api/jobs',data={'topic':'Offline phone demo','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.write(path/'plan.json',json.loads(Path('visual/presets/drone-plan.json').read_text()))
        studio.write(path/'visual-review1.json',{'approved':False,
            'findings':[{'timestamp':'00:03','evidence':'Flat opening','repair':'Restore the cover.'}]})
        studio.state(path,status='quality_blocked',stage='review',winner=1)
        response=self.client.post('/api/jobs/'+path.name+'/improve',headers=self.h)
        self.assertEqual(response.status_code,201)
        child=studio.RUNS/response.json['id']
        packet=studio.read(child/'packet.json')
        self.assertEqual(packet['production_version'],2)
        self.assertTrue(packet['opening_plate'])
        self.assertEqual(packet['refresh_mascot'],child.name)
        self.assertEqual(packet['refresh_theme'],child.name)
    def test_silent_third_cut_can_start_one_bounded_story_remake(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'An offline summary test','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='quality_blocked',stage='review',winner=3)
        review={'approved':False,'findings':[{'evidence':'The sample is too small on a phone.',
            'repair':'Show the result as a readable close-up.'}]}
        self.assertTrue(worker.recover_silent_after_review(path,review))
        info=studio.read(path/'state.json')
        child=studio.RUNS/info['remake']
        self.assertEqual(studio.read(child/'packet.json')['topic'],'An offline summary test')
        self.assertIn('readable close-up',studio.read(child/'packet.json')['review_notes'])
        self.assertEqual(studio.read(child/'state.json')['auto_repair_count'],1)
        self.assertFalse(worker.recover_silent_after_review(path,review))
    def test_silent_third_cut_prefers_a_visual_continuation_with_the_same_script(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Trace an offline result','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        review={'approved':False,'findings':[{'evidence':'The sample is still hidden at its cue.',
            'repair':'Show the illustrative sample at the measured word.'}]}
        for name,data in (('story.json',{'beats':[{'text':'Keep the example'}]}),
                          ('storyboard.json',[{'text':'Keep the example'}]),
                          ('plan.json',{'scenes':[{'title':'Keep the example'}]}),
                          ('visual-review3.json',review)):
            studio.write(path/name,data)
        studio.state(path,status='quality_blocked',stage='review',winner=3)
        self.assertTrue(worker.recover_silent_after_review(path,review))
        parent=studio.read(path/'state.json')
        self.assertNotIn('remake',parent)
        child=studio.RUNS/parent['revision']
        self.assertEqual(studio.read(child/'story.json')['beats'][0]['text'],'Keep the example')
        self.assertEqual(studio.read(child/'visual-feedback.json'),review)
        self.assertEqual(studio.read(child/'state.json')['repair_depth'],1)
        self.assertFalse(worker.recover_silent_after_review(path,review))
    def test_second_visual_continuation_keeps_the_approved_script(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Trace an offline result','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        review={'approved':False,'findings':[{'evidence':'The branch is still unclear.',
            'repair':'Show the selected route at the send cue.'}]}
        for name,data in (('story.json',{'beats':[{'text':'Keep the example'}]}),
                          ('storyboard.json',[{'text':'Keep the example'}]),
                          ('plan.json',{'scenes':[{'title':'Keep the example'}]}),
                          ('visual-review3.json',review)):
            studio.write(path/name,data)
        studio.state(path,status='quality_blocked',stage='review',winner=3,repair_depth=1,
                     auto_repair_count=1)
        self.assertTrue(worker.recover_silent_after_review(path,review))
        parent=studio.read(path/'state.json')
        self.assertNotIn('remake',parent)
        child=studio.RUNS/parent['revision']
        self.assertEqual(studio.read(child/'state.json')['repair_depth'],2)
        self.assertEqual(studio.read(child/'story.json')['beats'][0]['text'],'Keep the example')
    def test_unrepairable_first_silent_cut_recovers_without_spending_two_more_cuts(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Trace an offline request','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='quality_blocked',stage='review',winner=1)
        review={'approved':False,'findings':[{'evidence':'The action has no visible evidence.',
            'repair':'Show a source, action and result with a supported scene.'}]}
        self.assertFalse(worker.recover_silent_after_review(path,review))
        self.assertTrue(worker.recover_silent_after_review(path,review,
            repair_error='file:///opt/edge-studio/visual/repair.mjs:203\nError: Only a two-label flow without timed steps can become a comparison'))
        parent=studio.read(path/'state.json')
        child=studio.read(studio.RUNS/parent['remake']/'state.json')
        self.assertEqual(child['auto_repair_count'],1)
        notes=studio.read(studio.RUNS/child['id']/'packet.json')['review_notes']
        self.assertIn('Only a two-label flow',notes)
        self.assertNotIn('file://',notes)
        self.assertFalse(worker.recover_silent_after_review(path,review,repair_error='same error'))
    def test_silent_render_hands_unrepairable_first_cut_to_story_recovery(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Trace an offline request','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.write(path/'story.json',{'claims':[],'beats':[{'text':'Why did this request stall?'}]})
        studio.write(path/'storyboard.json',[{'text':'Why did this request stall?'}])
        studio.write(path/'plan.json',{'scenes':[{'title':'Why did this request stall?'}]})
        studio.write(path/'visual-ready.json',{'approved':'automatic'})
        studio.write(path/'checks1.json',{'duration':5})
        (path/'cut1.mp4').write_bytes(b'checked cut')
        studio.state(path,status='running',stage='review')
        review={'approved':False,'findings':[{'evidence':'The action has no visible result.',
            'repair':'Use a supported scene with a timed result.'}]}
        with patch('silent_video.recording_guide',return_value='Read the captions.'), \
             patch.object(worker.Run,'agent',return_value=review), \
             patch.object(worker.Run,'revise_visual_plan',side_effect=worker.Block(
                 'Only a two-label flow without timed steps can become a comparison')):
            worker.Run(path).render_silent()
        info=studio.read(path/'state.json')
        self.assertFalse((path/'visual-review1-error.json').exists(),
                         (path/'visual-review1-error.json').read_text() if (path/'visual-review1-error.json').exists() else '')
        self.assertEqual(info['winner'],1)
        self.assertIn('remake',info)
        self.assertEqual(studio.read(studio.RUNS/info['remake']/'state.json')['status'],'queued')
    def test_silent_story_remake_does_not_start_without_render_budget(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'An offline summary test','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='quality_blocked',stage='review',winner=3,episode_processing_used=2300)
        review={'approved':False,'findings':[{'evidence':'The result was not visible.',
            'repair':'Rebuild the demonstration.'}]}
        self.assertFalse(worker.recover_silent_after_review(path,review))
        info=studio.read(path/'state.json')
        self.assertNotIn('remake',info)
        self.assertIn('budget',info['message'])
    def test_silent_recovery_stops_when_a_sibling_cut_already_passed(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'An offline summary test','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='quality_blocked',stage='review',winner=3)
        sibling=studio.RUNS/('a'*32)
        studio.create_run_dir(sibling)
        studio.write(sibling/'state.json',{'id':sibling.name,'source':path.name,
            'status':'needs_visual_review','language':'english'})
        review={'approved':False,'findings':[{'evidence':'The proof is unclear.',
            'repair':'Show the result.'}]}
        self.assertFalse(worker.recover_silent_after_review(path,review))
        info=studio.read(path/'state.json')
        self.assertNotIn('remake',info)
        self.assertIn('reviewed cut',info['message'])
    def test_failed_remake_does_not_hide_the_checked_draft(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'An offline summary test','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='quality_blocked',stage='review',winner=1)
        child,_=studio.queue_remake(path,studio.read(path/'state.json'),'Visual review failed.',automatic=True)
        studio.state(studio.RUNS/child['id'],status='failed',stage='writer',message='The production limit was reached.')
        detail=self.client.get('/api/jobs/'+path.name).json
        self.assertNotIn('remake',detail)
        self.assertIn('checked draft',detail['message'])
        self.assertIn('production limit',detail['message'])
    def test_english_is_default_even_when_rohit_is_installed(self):
        self.client.set_cookie('studio','test-token')
        studio.write(self.data/'parler-status.json',{'status':'ready'})
        for data,expected in [({},('english','eric')),({'voice':'rohit'},('hinglish','rohit'))]:
            result=self.client.post('/api/jobs',data=dict(topic='Demo',**data),headers=self.h)
            self.assertEqual(result.status_code,201)
            packet=studio.read(studio.RUNS/result.json['id']/'packet.json')
            self.assertEqual((packet['language'],packet['voice']),expected)
        prompt=worker.role_prompt('writer',dict(language='english',voice='eric'),{})
        self.assertIn('American English',prompt)
        self.assertIn('unless the brief specifies',prompt)
    def test_new_projects_ignore_retired_voice_production_settings(self):
        self.client.set_cookie('studio','test-token')
        studio.write(self.data/'parler-status.json',{'status':'ready'})
        data={'topic':'Demo','language':'hinglish','voice':'rohit','voice_production':'master',
              'pronunciation':'Android = ऐंड्रॉइड','voice_profile':'gentle'}
        result=self.client.post('/api/jobs',data=data,headers=self.h)
        self.assertEqual(result.status_code,201)
        settings=studio.read(studio.RUNS/result.json['id']/'packet.json')
        self.assertTrue(settings['silent'])
        self.assertNotIn('voice_production',settings)
        other=self.client.post('/api/jobs',data=dict(data,pronunciation='Android=unspoken'),headers=self.h)
        self.assertEqual(other.status_code,201)
    def test_reel_remake_starts_from_original_brief(self):
        self.client.set_cookie('studio','test-token')
        studio.write(self.data/'parler-status.json',{'status':'ready'})
        result=self.client.post('/api/jobs',data={'topic':'A new brief','visual':'reel','language':'hinglish'},headers=self.h)
        path=studio.RUNS/result.json['id']
        old_packet=studio.read(path/'packet.json')
        old_packet['_existing_closing']='Download the app from Play Store.'
        studio.write(path/'packet.json',old_packet)
        studio.state(path,status='quality_blocked')
        url='/api/jobs/'+path.name+'/remake'
        response=self.client.post(url,json={'notes':'Keep the focus on the skill'},headers=self.h)
        self.assertEqual(response.status_code,201)
        child=studio.RUNS/response.json['id']
        packet=studio.read(child/'packet.json')
        self.assertEqual((packet['topic'],packet['language'],packet['visual']),('A new brief','hinglish','reel'))
        self.assertTrue(packet['silent'])
        self.assertTrue(studio.read(child/'state.json')['silent'])
        self.assertEqual(packet['review_notes'],'Keep the focus on the skill')
        self.assertNotIn('_existing_closing',packet)
        studio.write(child/'packet.json',dict(packet,_existing_closing='Download the app from Play Store.'))
        self.assertNotIn('_existing_closing',worker.Run(child).packet)
        self.assertFalse((child/'draft.json').exists())
        self.assertEqual(self.client.post(url,json={},headers=self.h).json['id'],child.name)
    def test_english_remake_keeps_original_brief_and_replaces_pending_job(self):
        self.client.set_cookie('studio','test-token')
        studio.write(self.data/'parler-status.json',{'status':'ready'})
        source=self.client.post('/api/jobs',data={'topic':'Test','visual':'reel','voice':'rohit','voice_production':'master'},headers=self.h).json
        url='/api/jobs/'+source['id']+'/remake'
        result=self.client.post(url,json={'language':'english'},headers=self.h)
        self.assertEqual(result.status_code,201)
        packet=studio.read(studio.RUNS/result.json['id']/'packet.json')
        self.assertEqual((packet['language'],packet['voice'],packet['topic']),('english','eric','Test'))
        self.assertNotIn('voice_production',packet)
        self.assertEqual(studio.read(studio.RUNS/source['id']/'state.json')['status'],'superseded')
        self.assertEqual(self.client.get('/api/jobs?view=episodes').json[0]['id'],result.json['id'])
    def test_visual_feedback_preserves_selected_audio_and_links_one_revision(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='needs_visual_review',winner=1)
        studio.write(path/'storyboard.json',[])
        studio.write(path/'plan.json',{'scenes':[]})
        studio.write(path/'speech-check.json',{'verified':True})
        (path/'mix.wav').write_bytes(b'mix')
        (path/'cut1.mp4').write_bytes(b'original')
        url='/api/jobs/'+path.name
        notes={'notes':'Keep the unit visible beside both numbers.'}
        revision=self.client.post(url+'/visual',json=notes,headers=self.h)
        self.assertEqual(revision.status_code,201)
        child=studio.RUNS/revision.json['id']
        self.assertEqual(studio.read(child/'visual-feedback.json')['findings'][0]['evidence'],notes['notes'])
        self.assertEqual((child/'mix.wav').read_bytes(),b'mix')
        self.assertEqual(self.client.get(url).json['latest_revision'],child.name)
        self.assertEqual(self.client.post(url+'/visual',json=notes,headers=self.h).json['id'],child.name)
        self.assertEqual(len(studio.jobs()),2)
        self.assertEqual(self.client.post(url+'/visual',json={'notes':[]},headers=self.h).status_code,400)

    def test_plain_visual_revision_remains_linked_to_its_episode(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'A physical demonstration','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='needs_visual_review',winner=1)
        studio.write(path/'storyboard.json',[])
        (path/'mix.wav').write_bytes(b'mix')
        child=self.client.post('/api/jobs/'+path.name+'/visual',json={'format':'reel'},headers=self.h)
        self.assertEqual(child.status_code,201)
        self.assertEqual(studio.read(path/'state.json')['revision'],child.json['id'])
        self.assertEqual(self.client.get('/api/jobs/'+path.name).json['latest_revision'],child.json['id'])

    def test_v2_upgrade_is_explicit_linked_and_idempotent(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'A saved lesson','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='needs_visual_review',winner=1)
        studio.write(path/'storyboard.json',[])
        studio.write(path/'plan.json',{'scenes':[]})
        (path/'mix.wav').write_bytes(b'original audio')
        url='/api/jobs/'+path.name+'/visual'
        self.assertEqual(self.client.post(url,json={'production_version':2},headers=self.h).status_code,409)
        studio.write(path/'speech-check.json',{'verified':True})
        for invalid in (True,3,'2'):
            self.assertEqual(self.client.post(url,json={'production_version':invalid},headers=self.h).status_code,400)
        first=self.client.post(url,json={'production_version':2},headers=self.h)
        self.assertEqual(first.status_code,201)
        child=studio.RUNS/first.json['id']
        self.assertEqual(studio.read(child/'packet.json')['production_version'],2)
        self.assertEqual((child/'mix.wav').read_bytes(),b'original audio')
        self.assertNotIn('production_version',studio.read(path/'packet.json'))
        self.assertEqual(self.client.post(url,json={'production_version':2},headers=self.h).json['id'],child.name)

    def test_title_plate_revision_does_not_ask_the_visual_agent_to_erase_rows(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='needs_visual_review',winner=1)
        studio.write(path/'storyboard.json',[])
        studio.write(path/'plan.json',{'scenes':[]})
        studio.write(path/'speech-check.json',{'verified':True})
        (path/'mix.wav').write_bytes(b'mix')
        url='/api/jobs/'+path.name+'/visual'
        self.assertEqual(self.client.post(url,json={'opening_plate':True,'notes':'Erase the board'},headers=self.h).status_code,400)
        first=self.client.post(url,json={'opening_plate':True},headers=self.h)
        self.assertEqual(first.status_code,201)
        child=studio.RUNS/first.json['id']
        self.assertTrue(studio.read(child/'packet.json')['opening_plate'])
        self.assertFalse((child/'visual-feedback.json').exists())
        self.assertEqual((child/'mix.wav').read_bytes(),b'mix')
        self.assertEqual(self.client.post(url,json={'opening_plate':True},headers=self.h).json['id'],child.name)
        studio.state(child,status='failed')
        retry=self.client.post(url,json={'opening_plate':True},headers=self.h)
        self.assertEqual(retry.status_code,201)
        self.assertNotEqual(retry.json['id'],child.name)

    def test_reel_refresh_pins_the_new_theme_to_one_revision(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='needs_visual_review',winner=1)
        studio.write(path/'storyboard.json',[])
        studio.write(path/'plan.json',{'scenes':[]})
        studio.write(path/'speech-check.json',{'verified':True})
        (path/'mix.wav').write_bytes(b'mix')
        url='/api/jobs/'+path.name+'/visual'
        self.assertEqual(self.client.post(url,json={'refresh_theme':True,'format':'editorial'},headers=self.h).status_code,409)
        child=studio.RUNS/self.client.post(url,json={'refresh_theme':True},headers=self.h).json['id']
        self.assertEqual(studio.read(child/'packet.json')['refresh_theme'],child.name)
        self.assertEqual(studio.read(path/'state.json')['revision'],child.name)
        self.assertEqual(studio.read(path/'state.json')['status'],'needs_visual_review')
        self.assertEqual(self.client.post(url,json={'refresh_theme':True},headers=self.h).json['id'],child.name)

    def test_reel_can_refresh_the_mascot_without_recreating_narration(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='needs_visual_review',winner=1)
        studio.write(path/'storyboard.json',[])
        studio.write(path/'plan.json',{'scenes':[]})
        studio.write(path/'speech-check.json',{'verified':True})
        (path/'mix.wav').write_bytes(b'existing narration')
        url='/api/jobs/'+path.name+'/visual'
        self.assertEqual(self.client.post(url,json={'refresh_mascot':True,'format':'editorial'},headers=self.h).status_code,409)
        response=self.client.post(url,json={'refresh_mascot':True,'refresh_theme':True},headers=self.h)
        self.assertEqual(response.status_code,201)
        child=studio.RUNS/response.json['id']
        packet=studio.read(child/'packet.json')
        self.assertEqual(packet['refresh_mascot'],child.name)
        self.assertEqual(packet['refresh_theme'],child.name)
        self.assertEqual((child/'mix.wav').read_bytes(),b'existing narration')
        self.assertEqual(self.client.post(url,json={'refresh_mascot':True},headers=self.h).json['id'],child.name)

    def test_review_repairs_reuse_soundtrack_and_leave_the_draft_playable(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='quality_blocked',winner=2)
        for name,content in [('storyboard',[]),('story',{}),('plan',{}),('plan-repaired',{'revised':True}),
                             ('speech-check',{'verified':True}),('review',{}),
                             ('comparison',{'findings':[{'evidence':'Early reveal'}],'soundtrack':{'silences':[],'clipped_samples':0}})]:
            studio.write(path/(name+'.json'),content)
        (path/'mix.wav').write_bytes(b'mix')
        (path/'cut2.mp4').write_bytes(b'original')
        run=worker.Run(path)
        run.queue_visual_repair()
        run.queue_visual_repair()
        url='/api/jobs/'+path.name
        parent=self.client.get(url).json
        child=studio.RUNS/parent['revision']
        self.assertEqual(parent['revision_status'],'queued')
        self.assertIn('cut2.mp4',parent['files'])
        self.assertEqual(parent['visual_plan'],{'revised':True})
        self.assertEqual((child/'mix.wav').read_bytes(),b'mix')
        self.assertEqual(studio.read(child/'visual-feedback.json'),studio.read(path/'comparison.json'))
        studio.state(child,status='running',stage='render')
        studio.write(child/'render-progress.json',dict(mode='final',renderedFrames=318,total=900))
        self.assertEqual(self.client.get(url).json['revision_message'],'Automatic repair · Final · 318 of 900 frames')
        self.assertEqual(self.client.post(url+'/improve',headers=self.h).json['id'],child.name)
        self.assertEqual(len(studio.jobs()),2)
        studio.state(child,repair_depth=3)
        worker.Run(child).queue_visual_repair()
        self.assertEqual(len(studio.jobs()),2)

    def test_exhausted_visual_repair_budget_returns_without_blocking_worker(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Wind and balance','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='quality_blocked',auto_repair_count=3)
        studio.write(path/'review.json',{'findings':[{'evidence':'Incorrect timing'}],
                                          'soundtrack':{'silences':[],'clipped_samples':0}})
        studio.write(path/'speech-check.json',{'verified':True})
        worker.Run(path).queue_visual_repair()
        self.assertIn('budget reached',studio.read(path/'state.json')['message'])
        self.assertEqual(len(studio.jobs()),1)

    def test_verified_render_checkpoint_retries_once(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'A practical test','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='running',stage='director',production_started=time.time()-2701,silent=False)
        for name in ('story.json','storyboard.json','speech-pass.json'):
            studio.write(path/name,{})
        (path/'mix.wav').write_bytes(b'preserve')
        studio.write(path/'speech-check.json',{'verified':False})
        self.assertFalse(worker.resume_checkpoint(path))
        studio.write(path/'speech-check.json',{'verified':True})
        self.assertTrue(worker.resume_checkpoint(path))
        self.assertFalse(worker.resume_checkpoint(path))
        state=studio.read(path/'state.json')
        self.assertEqual(state['status'],'queued')
        self.assertNotIn('production_started',state)
        self.assertEqual((path/'mix.wav').read_bytes(),b'preserve')

    def test_pre_render_recovery_links_one_new_job_without_reusing_failed_dialogue(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'An example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='quality_blocked',stage='editor',message='Review failed')
        worker.recover_before_render(path,'Keep the opening about the intended topic.')
        worker.recover_before_render(path,'Duplicate')
        new=studio.RUNS/studio.read(path/'state.json')['remake']
        packet=studio.read(new/'packet.json')
        self.assertEqual(packet['topic'],'An example')
        self.assertEqual(packet['review_notes'],'Keep the opening about the intended topic.')
        self.assertFalse((new/'story.json').exists())
        worker.recover_before_render(new,'No recursion')
        self.assertEqual(len(studio.jobs()),2)

    def test_limit_is_distinct_from_a_failed_script(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'Example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,production_started=time.time()-2701)
        with self.assertRaises(worker.ProductionLimit):
            worker.Run(path).stage('audio','Recording')
        studio.state(path,status='failed',message='ValueError: Episode exceeded 45 minutes')
        job=self.client.get('/api/jobs/'+path.name).json
        self.assertTrue(job['timed_out'])
        self.assertNotIn('ValueError',job['message'])

    def test_improve_keeps_evidence_and_reuses_job(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'example'},headers=self.h)
        path=studio.RUNS/result.json['id']
        studio.state(path,status='quality_blocked')
        story=media.load(Path('pilot.json'))
        story.update(voice='eric')
        studio.write(path/'story.json',story)
        studio.write(path/'review.json',{'defects':[{'evidence':'Unclear action'}]})
        studio.write(path/'speech-check.json',{'verified':True})
        studio.write(path/'research.json',{'claims':story['claims']})
        (path/'beat0.wav').write_bytes(b'sample')
        url='/api/jobs/'+path.name+'/improve'
        revision=self.client.post(url,headers=self.h)
        self.assertEqual(revision.status_code,201)
        self.assertEqual(self.client.post(url,headers=self.h).json['id'],revision.json['id'])
        new_path=studio.RUNS/revision.json['id']
        self.assertEqual(studio.read(new_path/'draft.json')['review']['defects'][0]['evidence'],'Unclear action')
        self.assertEqual((new_path/'beat0.wav').read_bytes(),b'sample')
        self.assertEqual(studio.read(path/'state.json')['status'],'quality_blocked')
        self.assertFalse((new_path/'review.json').exists())
    def test_rewrite_opening_keeps_source_and_invalidates_timing_review(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'example'},headers=self.h)
        path=studio.RUNS/result.json['id']
        story=media.load(Path('pilot.json'))
        story.update(voice='eric')
        studio.write(path/'story.json',story)
        studio.write(path/'review.json',{'defects':[]})
        studio.write(path/'speech-check.json',{'verified':True})
        studio.write(path/'research.json',{'claims':story['claims']})
        studio.state(path,status='needs_visual_review')
        studio.write(path/'critic-measured.json',{'approved':True})
        packet=studio.read(path/'packet.json')
        packet['review_notes']='Use the old broad title'
        studio.write(path/'packet.json',packet)
        opening=self.client.post('/api/jobs/'+path.name+'/opening',headers=self.h,json={'notes':'Show the problem first'})
        self.assertEqual(opening.status_code,201)
        revised=studio.RUNS/opening.json['id']
        self.assertEqual(studio.read(revised/'draft.json')['opening'],'Show the problem first')
        self.assertEqual(studio.read(revised/'packet.json')['review_notes'],'Show the problem first')
        self.assertEqual(studio.read(path/'packet.json')['review_notes'],'Use the old broad title')
        self.assertFalse((revised/'critic-measured.json').exists())
        self.assertEqual(studio.read(path/'state.json')['status'],'needs_visual_review')
        studio.state(revised,status='quality_blocked',stage='critic')
        with patch.object(worker,'RUNS',studio.RUNS):
            self.assertTrue(worker.recover_blocked_opening(revised))
        successor=studio.RUNS/studio.read(path/'state.json')['revision']
        self.assertNotEqual(successor,revised)
        self.assertEqual(studio.read(successor/'packet.json')['review_notes'],'Show the problem first')
        self.assertEqual(studio.read(successor/'state.json')['status'],'queued')
        with patch.object(worker,'RUNS',studio.RUNS):
            self.assertFalse(worker.recover_blocked_opening(revised))
    def test_remake_is_idempotent_and_keeps_original(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'example'},headers=self.h)
        path=studio.RUNS/result.json['id']
        story=media.load(Path('pilot.json'))
        story.update(voice='eric')
        studio.write(path/'story.json',story)
        studio.write(path/'review.json',{'defects':[]})
        studio.write(path/'speech-check.json',{'verified':True})
        studio.write(path/'research.json',{'claims':story['claims']})
        studio.state(path,status='needs_visual_review')
        (path/'cut1.mp4').write_bytes(b'original')
        url='/api/jobs/'+path.name+'/remake'
        remake=self.client.post(url,headers=self.h)
        self.assertEqual(remake.status_code,201)
        self.assertEqual(self.client.post(url,headers=self.h).json['id'],remake.json['id'])
        self.assertEqual(studio.read(path/'state.json')['remake'],remake.json['id'])
        self.assertEqual((path/'cut1.mp4').read_bytes(),b'original')
        self.assertTrue(studio.read(studio.RUNS/remake.json['id']/'draft.json')['remake'])
        new_id=remake.json['id']
        self.assertEqual(studio.detail(new_id)['source'],path.name)
        self.assertEqual(self.client.post('/api/jobs/'+path.name+'/delete',headers=self.h).status_code,200)
        self.assertNotIn('source',studio.detail(new_id))
        self.assertNotIn('source',self.client.get('/api/jobs').json[0])
    def test_visual_pickup_queues_the_disputed_line_only(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        story=media.load(Path('pilot.json'))
        story.update(voice='eric',language='english')
        studio.write(path/'story.json',story)
        studio.write(path/'research.json',{'claims':story['claims']})
        studio.write(path/'speech-check.json',{'verified':True})
        studio.write(path/'review.json',{'approved':True})
        previous=studio.RUNS/('f'*32)
        previous.mkdir()
        studio.write(previous/'state.json',{'id':previous.name,'status':'needs_visual_review'})
        (previous/'beat0.wav').write_bytes(b'cached take')
        studio.state(path,source=previous.name)
        studio.state(path,status='needs_visual_review')
        url='/api/jobs/'+path.name+'/pickup'
        bad=self.client.post(url,json={'beat':-1,'notes':'Review'},headers=self.h)
        self.assertEqual(bad.status_code,400)
        response=self.client.post(url,json={'beat':1,'notes':'Unclear phrase'},headers=self.h)
        self.assertEqual(response.status_code,201)
        self.assertEqual(studio.read(path/'state.json')['status'],'needs_visual_review')
        self.assertEqual(response.json['visual'],'reel')
        child=studio.RUNS/response.json['id']
        draft=studio.read(child/'draft.json')
        self.assertTrue(draft['audio_retry'])
        self.assertEqual([d['beat'] for d in draft['review']['defects']],[1])
        self.assertEqual((child/'beat0.wav').read_bytes(),b'cached take')
        self.assertEqual(studio.read(path/'story.json'),story)
        studio.state(child,status='quality_blocked')
        repeated=self.client.post(url,json={'beat':1,'notes':'Still unclear'},headers=self.h)
        self.assertEqual(repeated.status_code,201)
        self.assertNotEqual(repeated.json['id'],child.name)
        self.assertEqual(self.client.post(url,json={'beat':1,'notes':'Still unclear'},headers=self.h).json['id'],repeated.json['id'])
        studio.write(child/'story.json',story)
        studio.write(child/'speech-check.json',{'verified':False})
        retry='/api/jobs/'+child.name+'/pickup'
        payload={'beat':0,'notes':'Clarify the first word'}
        self.assertEqual(self.client.post(retry,json=payload,headers=self.h).status_code,409)
        studio.write(child/'narration-review.json',{'approved':True})
        response=self.client.post(retry,json=payload,headers=self.h)
        self.assertEqual(response.status_code,201)
        again=studio.RUNS/response.json['id']
        self.assertEqual(studio.read(again/'draft.json')['pickup_scenes'],story['beats'])
        self.assertEqual((again/'beat0.wav').read_bytes(),b'cached take')

    def test_failed_visual_repair_can_pick_up_a_spoken_error_from_ancestor_recording(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'example','visual':'reel'},headers=self.h)
        path=studio.RUNS/result.json['id']
        story=media.load(Path('pilot.json'))
        story.update(voice='eric',language='english')
        for name,value in [('story.json',story),('research.json',{'claims':story['claims']}),
                           ('speech-check.json',{'verified':True}),
                           ('narration-review.json',{'approved':True})]:
            studio.write(path/name,value)
        previous=studio.RUNS/('e'*32)
        previous.mkdir()
        studio.write(previous/'state.json',{'id':previous.name,'status':'needs_visual_review'})
        (previous/'beat0.wav').write_bytes(b'first take')
        (previous/'beat1.wav').write_bytes(b'second take')
        studio.state(path,source=previous.name,status='failed')
        response=self.client.post('/api/jobs/'+path.name+'/pickup',
            json={'beat':1,'notes':'The word again implies an unseen prior event.'},headers=self.h)
        self.assertEqual(response.status_code,201)
        child=studio.RUNS/response.json['id']
        self.assertEqual((child/'beat1.wav').read_bytes(),b'second take')
        self.assertEqual(studio.read(child/'draft.json')['review']['defects'][0]['beat'],1)

    def test_material_audio_defect_queues_one_targeted_retry(self):
        self.client.set_cookie('studio','test-token')
        result=self.client.post('/api/jobs',data={'topic':'example'},headers=self.h)
        path=studio.RUNS/result.json['id']
        story=media.load(Path('pilot.json'))
        story.update(voice='eric')
        studio.write(path/'story.json',story)
        studio.write(path/'speech-check.json',{'verified':True})
        studio.write(path/'research.json',{'claims':story['claims']})
        report={'scores':{k:4 for k in worker.CRITERIA},'defects':[]}
        studio.write(path/'review.json',report)
        studio.write(path/'critic-measured.json',{'approved':True})
        (path/'cut1.mp4').write_bytes(b'original')
        (path/'beat0.wav').write_bytes(b'unchanged')
        (path/'beat0.source').write_text('voice cache key')
        run=worker.Run(path)
        verdict={'approved':False,'defects':[{'beat':1,'evidence':'Missing negation','repair':'Repeat the condition'}]}
        with patch.object(run,'listen_selected',return_value=verdict):
            run.select(report,1,[])
            run.select(report,1,[])
        state=studio.read(path/'state.json')
        self.assertEqual(state['status'],'quality_blocked')
        self.assertEqual(len(studio.jobs()),2)
        child=studio.RUNS/state['revision']
        self.assertTrue(studio.read(child/'draft.json')['audio_retry'])
        self.assertEqual(studio.read(child/'draft.json')['review'],verdict)
        self.assertEqual((child/'beat0.source').read_text(),'voice cache key')
        self.assertFalse((child/'critic-measured.json').exists())
        self.assertEqual((path/'cut1.mp4').read_bytes(),b'original')
    def test_parler_setup(self):
        self.assertEqual(self.client.get('/api/parler').status_code,401)
        self.client.set_cookie('studio','test-token')
        self.assertEqual(self.client.post('/api/parler',data={'token':'bad'},headers=self.h).status_code,410)
        result=self.client.post('/api/jobs',data={'topic':'demo','voice':'rohit','language':'hinglish'},headers=self.h)
        self.assertEqual(result.status_code,201)
        self.assertTrue(studio.read(studio.RUNS/result.json['id']/'packet.json')['silent'])
        self.assertEqual(self.client.get('/api/parler/sample').status_code,404)
    def test_phone_link_is_single_use_and_never_returns_master_key(self):
        self.assertEqual(self.client.post('/api/device-link',headers=self.h).status_code,401)
        self.client.set_cookie('studio','test-token')
        response=self.client.post('/api/device-link',headers=self.h)
        self.assertEqual(response.status_code,200)
        token=response.json['token']
        self.assertNotEqual(token,'test-token')
        self.assertNotIn(token,(self.data/'device-links.json').read_text())
        self.assertEqual(self.client.post('/session',data=token).status_code,200)
        self.assertEqual(self.client.post('/session',data=token).status_code,403)
        self.assertEqual(self.client.post('/session',data='test-token').status_code,200)

    def test_expired_phone_link_is_rejected(self):
        self.client.set_cookie('studio','test-token')
        token=self.client.post('/api/device-link',headers=self.h).json['token']
        invitations=self.data/'device-links.json'
        saved=studio.read(invitations)
        for digest in saved: saved[digest]=time.time()-1
        studio.write(invitations,saved)
        self.assertEqual(self.client.post('/session',data=token).status_code,403)

    def test_private(self):
        self.assertEqual(self.client.get('/api/jobs').status_code,401)
        self.assertEqual(self.client.post('/session',data='invalid').status_code,403)
        self.client.set_cookie('studio','test-token')
        self.assertEqual(self.client.post('/api/jobs',data={'topic':'test'}).status_code,403)
        r=self.client.post('/api/jobs',data={'topic':'test'},headers=self.h)
        self.assertEqual(r.status_code,201)
        p=studio.RUNS/r.json['id']
        (p/'cut1.mp4').write_bytes(b'video')
        studio.state(p,status='quality_blocked')
        url='/'+self.client.get('/api/jobs/'+p.name).json['files']['cut1.mp4']
        self.client.get(url).close()
        self.assertNotIn('expires',studio.read(p/'state.json'))
        self.client.get(url+'?download=1').close()
        self.assertAlmostEqual(studio.read(p/'state.json')['expires']-time.time(),86400,delta=2)
        studio.state(p,expires=0)
        studio.cleanup()
        self.assertFalse(p.exists())

    def test_title_plate_needs_a_clue_by_second_five(self):
        from visual.quality import opening_clue_finding
        plan={'fps':30,'scenes':[
            {'frames':92,'openingPlate':True},
            {'frames':146,'diagram':{'type':'comparison',
                'labels':['Checkout total?','Missing total?'],
                'after':['0 → $0 expected','Missing → $10 expected'],'cue':116}}]}
        self.assertIn('6.93s',opening_clue_finding(plan)['evidence'])
        plan['scenes'][1]['diagram']['cue']=48
        self.assertIsNone(opening_clue_finding(plan))
        plan['scenes'][1]['diagram']['cue']=116
        plan['scenes'][1]['diagram']['labels'][0]='0 → $0 expected'
        self.assertIsNone(opening_clue_finding(plan))
        plan['scenes'][1]['diagram']['labels'][0]='Checkout total?'
        plan['scenes'][1]['diagram']['type']='rotors'
        self.assertIsNone(opening_clue_finding(plan))
        plan['scenes'][0]['posterClue']={'before':'Policy · 14 days','after':'Policy 14d\nBot 30d','cue':74}
        self.assertIn('single small hero tag',opening_clue_finding(plan)['evidence'])
        plan['scenes'][0]['posterClue']['after']='Bot · 30 days'
        self.assertIsNone(opening_clue_finding(plan))

    def test_visual_review_enlarges_the_exact_process_state_change(self):
        from visual.quality import process_focus_frames
        plan={'scenes':[{'frames':92,'diagram':{}},{'frames':160,'diagram':{
            'steps':[{'frame':30},{'frame':70},{'frame':110,'replacePrevious':True}]}}]}
        self.assertEqual(process_focus_frames(plan),[121,122,201,202])
        plan['scenes'][1]['diagram']['steps'][2].pop('replacePrevious')
        self.assertEqual(process_focus_frames(plan),[])

if __name__=='__main__': unittest.main()
