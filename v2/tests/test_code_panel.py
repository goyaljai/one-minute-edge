from copy import deepcopy
import unittest
from code_panel import prepare_code
from contracts import validate,SCRIPT,MOVIE
from fixtures import pilot,read,ROOT
from timeline import compile_movie

PANEL=dict(language='pseudocode',lines=['task = "route"','family = choose(task)','...'],
           resultLabel='Selected family',result=['Shortest path'],cue='same',
           claimIds=['source'],illustrative=True)

class CodePanel(unittest.TestCase):
    def test_unsupported_or_unproven_snippets_keep_normal_visuals(self):
        beat=dict(line='The same result is visible')
        claims=[dict(id='source')]
        self.assertEqual(prepare_code(PANEL,beat,claims),PANEL)
        for mutation in [dict(language='kotlin'),dict(cue='not in the line'),dict(claimIds=['missing']),
                         dict(lines=['x'*33,'...']),dict(lines=['one']),dict(illustrative=False),
                         dict(lines=['a\nb','...'])]:
            self.assertIsNone(prepare_code(dict(PANEL,**mutation),beat,claims))
        self.assertIsNone(prepare_code(PANEL,beat,claims,[dict(words=['The'],start=0),dict(words=['same','result','is','visible'],start=120)],150))
        for invalid in [None,{},[],42]:
            self.assertIsNone(prepare_code(invalid,beat,claims))

    def test_optional_panels_preserve_old_scenes_and_compiler_roundtrip(self):
        topic,script=pilot(); script.update(read(ROOT/'fixtures/sample-direction.json'))
        original=compile_movie(topic,script,0,2.3,'App')
        self.assertTrue(all('code' not in s for s in original['scenes']))
        sample=deepcopy(PANEL); sample['cue']=script['beats'][1]['line'].split()[0]
        script['shots'][1]['code']=sample
        validate(SCRIPT,script)
        compiled=compile_movie(topic,script,0,2.3,'App')
        validate(MOVIE,compiled)
        self.assertEqual(compiled['scenes'][1]['code'],sample)
        self.assertEqual(compiled['frames'],original['frames'])
        self.assertEqual([s['line'] for s in compiled['scenes']],[s['line'] for s in original['scenes']])
