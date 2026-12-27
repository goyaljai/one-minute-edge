"""Render and share the same transparent Remotion strip across all film outputs."""
from bisect import bisect_right
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from PIL import Image
from media import ROOT, W, H, FPS, load, require


def render_key(cues, count):
    settings = load(ROOT/'subtitles/settings.json') if (ROOT/'subtitles/settings.json').exists() else {}
    props = dict(cues=cues, width=W, height=H, fps=FPS, frames=count, band=True, settings=settings)
    bundle = ROOT/'subtitle-bundle'
    stamp = (bundle/'index.html').stat().st_mtime_ns
    return json.dumps(props, ensure_ascii=False, sort_keys=True), stamp


class SubtitleLayer:
    def __init__(self, props):
        self.directory = TemporaryDirectory(prefix='studio-captions-')
        path = Path(self.directory.name)
        started = time.monotonic()
        for attempt in range(2):
            try:
                subprocess.run(['node', 'subtitles/render.mjs', path], cwd=ROOT, input=props.encode(),
                               capture_output=True, timeout=65, check=True)
                break
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                if attempt:
                    diagnostic=(error.stderr or b'').decode(errors='replace').strip()
                    raise RuntimeError('Subtitle renderer failed twice. '+(diagnostic[:320] or str(error))) from error
        bounds = load(path/'bounds.json')
        self.top = bounds['top']
        self.frames = bounds['frames']
        self.paths = [path/f'{n}.png' for n in self.frames]
        require(self.frames[0]==0 and all(p.is_file() for p in self.paths), 'Missing subtitle frame')
        self.report = dict(engine='Remotion', frames=len(self.frames), seconds=round(time.monotonic()-started,2),
                           timeline_sha256=hashlib.sha256(props.encode()).hexdigest())
        self.last = None
        self.image = None

    def paste(self, canvas, frame):
        index = bisect_right(self.frames, frame)-1
        if self.last != index:
            with Image.open(self.paths[index]) as source:
                self.image = source.convert('RGBA')
            self.last = index
        canvas.paste(self.image, (0,self.top), self.image)


@lru_cache(maxsize=1)
def cached_layer(props, version):
    return SubtitleLayer(props)


def layer(timing, count):
    if os.getenv('STUDIO_SUBTITLES') == 'legacy':
        return None
    return cached_layer(*render_key(timing.get('subtitle_cues',timing['captions']), count))
