import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from silent_video import estimate_timing, export, pace_factor, probe


class SilentVideoTests(unittest.TestCase):
    def test_estimated_timing_is_readable_and_not_claimed_as_aligned(self):
        story = {'beats': [
            {'text': 'Why does this drone turn backward?'},
            {'text': 'The controller changes the speed of opposite motors to correct its tilt.'},
            {'text': 'Want more content like this? Download the app from the Play Store.'},
        ]}
        beats = estimate_timing(story)
        self.assertLessEqual(beats[0]['end_frame'], 150)
        self.assertGreater(beats[-1]['end_frame'], 30 * 12)
        self.assertTrue(all(b['timing_quality'] == 'estimated' for b in beats))
        self.assertEqual([w['text'] for b in beats for w in b['words']],
                         ' '.join(b['text'] for b in story['beats']).split())
        self.assertEqual(beats[1]['start_frame'], beats[0]['end_frame'])
        self.assertEqual(pace_factor(48), 1.18)

    def test_export_slows_picture_and_removes_audio_track(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source, output = folder/'source.mp4', folder/'silent.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'testsrc2=size=160x284:rate=30:duration=2', '-f', 'lavfi', '-i',
                            'sine=frequency=440:duration=2', '-c:v', 'libx264', '-c:a', 'aac',
                            str(source)], check=True)
            report = export(source, output, factor=1.2)
            self.assertEqual(report['audio'], 'none')
            self.assertAlmostEqual(report['duration'], 2.4, delta=.15)
            self.assertEqual([s['codec_type'] for s in probe(output)['streams']], ['video'])


if __name__ == '__main__':
    unittest.main()
