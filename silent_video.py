"""Video timing for narration recorded by the viewer after export."""

import json
import math
import subprocess
from pathlib import Path

FPS = 30


def estimate_timing(story):
    """Build honest, approximate reading slots without pretending to align speech."""
    beats = story['beats']
    cursor = 0
    timed = []
    for index, original in enumerate(beats):
        beat = dict(original)
        tokens = beat['text'].split()
        if not tokens:
            raise ValueError('A scene has no narration text')
        # About 135 spoken words per minute, with a small pause at each cut.
        seconds = len(tokens) / 2.25 + .65
        if index == 0:
            seconds = min(4.9, max(3.5, seconds))
        elif index == len(beats) - 1:
            seconds = max(5.0, seconds)
        frames = max(45, math.ceil(seconds * FPS))
        start, end = cursor, cursor + frames
        lead = .22
        speech_end = end / FPS - (.4 if index == len(beats) - 1 else .25)
        available = speech_end - start / FPS - lead
        words = []
        for word_index, token in enumerate(tokens):
            begin = start / FPS + lead + available * word_index / len(tokens)
            finish = start / FPS + lead + available * (word_index + 1) / len(tokens)
            words.append({'text': token, 'start': round(begin, 4), 'end': round(finish, 4)})
        beat.update(fps=FPS, start_frame=start, end_frame=end, words=words,
                    visemes=[], timing_quality='estimated', speed=1)
        timed.append(beat)
        cursor = end
    return timed


def pace_factor(duration):
    """Give existing cuts room to breathe while keeping a short Reel compact."""
    if duration <= 0:
        raise ValueError('Invalid source duration')
    return round(min(1.18, max(1.0, 59.5 / duration)), 4)


def probe(path):
    return json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)
    ]))


def export(source, output, factor=None):
    """Slow a finished picture and its burned-in captions together; omit audio."""
    source, output = Path(source), Path(output)
    source_info = probe(source)
    video = next(stream for stream in source_info['streams'] if stream['codec_type'] == 'video')
    original = float(source_info['format']['duration'])
    factor = pace_factor(original) if factor is None else factor
    pending = output.with_suffix('.pending.mp4')
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(source),
                    '-map', '0:v:0', '-an', '-vf', f'setpts={factor}*(PTS-STARTPTS),fps=30,format=yuv420p',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-movflags', '+faststart',
                    str(pending)], check=True, timeout=1200)
    pending.replace(output)
    result = probe(output)
    streams = result['streams']
    final_video = next(stream for stream in streams if stream['codec_type'] == 'video')
    if any(stream['codec_type'] == 'audio' for stream in streams):
        raise ValueError('Silent export has an audio track')
    if (final_video['width'], final_video['height']) != (video['width'], video['height']):
        raise ValueError('Silent export changed the frame size')
    actual = float(result['format']['duration'])
    if abs(actual - original * factor) > .15:
        raise ValueError('Silent export duration mismatch')
    subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-i', str(output), '-f', 'null', '-'],
                   check=True, timeout=300)
    return {'duration': actual, 'source_duration': original, 'pace_factor': factor,
            'width': video['width'], 'height': video['height'], 'audio': 'none',
            'frames': int(final_video.get('nb_frames', 0))}


def recording_guide(story, storyboard, factor=1):
    lines = ['Record your narration to the displayed captions. Times are approximate; follow the picture and pause naturally.']
    for beat in storyboard:
        lines.append(f"{beat['start_frame'] / beat.get('fps', FPS) * factor:.2f}s  {beat['text']}")
    return '\n\n'.join(lines) + '\n'
