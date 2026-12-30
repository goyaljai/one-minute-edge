from copy import deepcopy
from pathlib import Path
import unittest
from types import SimpleNamespace
from config import ROOT
from contracts import CATALOG, DIAGRAM, validate
from jobs import read
from storyboard import cue_offsets, stage_notes,eligible
from timeline import validate_diagram
from writer import scorecard


class Phase2(unittest.TestCase):
    def setUp(self):
        self.detector=read(ROOT/'fixtures/classification.json')['diagram']
        self.language=read(ROOT/'fixtures/language-model.json')['diagram']

    def test_denominators_and_cases(self):
        a=scorecard(self.detector['baseline'])
        b=scorecard(self.detector['trial'])
        self.assertEqual((a['accuracy'],a['precision'],a['recall']),(95,None,0))
        self.assertEqual((b['accuracy'],b['precision'],b['recall']),(98,80,80))
        validate_diagram(validate(DIAGRAM,self.detector))
        for row in [dict(tp=3,fp=0,fn=2,tn=94),dict(tp=4,fp=2,fn=0,tn=94)]:
            with self.assertRaises(ValueError):
                validate_diagram(dict(self.detector,trial=row))

    def test_one_model_matrix_uses_exact_counts_and_no_second_detector(self):
        chart=dict(kind="classifier_single",positive="Spam",negative="Legitimate",item="emails",
                   counts=dict(tp=20,fp=20,fn=30,tn=930),illustrative=True)
        self.assertEqual(validate_diagram(validate(DIAGRAM,chart)),"classifier_single")
        self.assertEqual(scorecard(chart["counts"]),dict(total=1000,missed=30,alerts=40,
                          accuracy=95.0,precision=50.0,recall=40.0))
        tour=eligible("classifier_single")
        self.assertIn("matrix",tour)
        self.assertIn("ratios",tour)
        self.assertNotIn("triage",tour)
        self.assertNotIn("verdict",tour)
        outage=dict(chart,positive="Failure",negative="Normal",item="deploys",
                    counts=dict(tp=4,fp=1,fn=1,tn=94))
        self.assertEqual(validate_diagram(validate(DIAGRAM,outage)),"classifier_single")
        self.assertEqual((scorecard(outage["counts"])["accuracy"],scorecard(outage["counts"])["recall"]),
                         (98.0,80.0))
        for edit in [dict(positive="legitimate"),dict(counts=dict(tp=0,fp=0,fn=0,tn=1000)),
                     dict(counts=dict(tp=20,fp=20,fn=30,tn=10001))]:
            with self.assertRaises(ValueError):
                validate_diagram(validate(DIAGRAM,dict(chart,**edit)))

    def test_decoder_weights_and_candidates(self):
        validate_diagram(validate(DIAGRAM,self.language))
        for edit in [dict(prefixes=['x','x']),dict(weights=[[43,40,48],[12,20,68]]),
                     dict(weights=[[23,12,65],[0,0,100]]),
                     dict(continuations=[[' x','x'],['y','x']]),
                     dict(continuations=[['x','x'],['y','x']])]:
            with self.assertRaises(ValueError):
                validate_diagram(dict(self.language,**edit))

    def test_presentation_is_a_separate_observation(self):
        data=read(ROOT/'fixtures/android.json')['diagram']
        self.assertEqual(validate_diagram(data),'trace')
        data['presentation']['after']=2
        with self.assertRaisesRegex(ValueError,'late presentation'):
            validate_diagram(data)

    def test_story_and_cue_contracts(self):
        for kind in ("decoder","classifier","story"):
            tour=eligible(kind)
            self.assertEqual({CATALOG[k]['preview'] for k in tour if 'preview' in CATALOG[k]},
                             {'hook','diagnosis','result'})
            for layout in tour:
                schema=CATALOG[layout]
                self.assertIn(schema['family'],[kind,'all','explainer'])
                for duration in range(120,241):
                    if layout=='teaser':break
                    gaps=cue_offsets([{'start':20},{'start':100}],len(schema['sequence']),duration)+[duration]
                    self.assertEqual(gaps[0],0)
                    self.assertTrue(all(0<b-a<=90 for a,b in zip(gaps,gaps[1:])))

    def test_presenter_spacing_applies_to_fresh_topics(self):
        scenes=[dict(layout=x,title='Signal',copy={'result':''},characters=[])
                for x in ('teaser','sample','matrix','metrics','triage','verdict')]
        stage_notes(scenes)
        self.assertEqual([s['characters'][0]['action'] if s['characters'] else None for s in scenes],
                         [None,'point',None,'idle','point','idle'])
        scenes[3].update(title='Detected 9',copy={'result':'9 changes'})
        self.assertEqual(stage_notes(scenes)[3]['title'],'Detected 9 changes')
        scenes[3]['title']='Detected 4'
        with self.assertRaisesRegex(ValueError,'unit'):
            stage_notes(scenes)
