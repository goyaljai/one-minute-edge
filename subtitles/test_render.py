"""Offline headless regression of the built composition, using its production renderer."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest

from PIL import Image
import numpy as np


ROOT = Path(__file__).resolve().parents[1]


def render(path, width, height):
    props = dict(width=width, height=height, fps=30, frames=60, band=False, cues=[
        dict(start=0, end=1, text='So her dark room'),
        dict(start=1, end=2, text='A longer caption that needs two balanced rows.'),
    ])
    subprocess.run(['node', 'subtitles/render.mjs', path], cwd=ROOT, check=True,
                   input=json.dumps(props).encode(), timeout=60)
    return json.loads((path/'bounds.json').read_text())['frames']


class RenderTest(unittest.TestCase):
    def test_formats_and_determinism(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for w,h in [(720,1280),(1080,1920),(1080,1080),(1920,1080)]:
                path=root/f'{w}x{h}'
                path.mkdir()
                frames=render(path,w,h)
                for n in frames:
                    with Image.open(path/f'{n}.png') as img:
                        self.assertEqual(img.size,(w,h))
                        x,y,right,bottom=img.getbbox()
                        self.assertGreaterEqual(x,w*.05)
                        self.assertLessEqual(right,w*.95)
                        self.assertGreater(y,h*.55)
                        self.assertLessEqual(bottom,h*.94)
                positions=[]
                for n in (3,11,18,28):
                    with Image.open(path/f'{max(f for f in frames if f<=n)}.png') as img:
                        pixels=np.asarray(img.convert('RGB'))
                        mask=(pixels==[245,167,126]).all(axis=2)
                        positions.append(int(np.where(mask)[1].min()))
                self.assertEqual(positions,sorted(set(positions)))
            mirror=root/'repeat'
            mirror.mkdir()
            frames=render(mirror,720,1280)
            for n in frames:
                self.assertEqual((root/'720x1280'/f'{n}.png').read_bytes(),(mirror/f'{n}.png').read_bytes())


if __name__=='__main__':
    unittest.main()
