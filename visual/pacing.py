"""Insert a short visual result pause without changing the recorded words."""

import json
import shutil
import wave
from pathlib import Path


def pause_events(plan):
    original_end = 0
    events = []
    for scene in plan['scenes']:
        added = scene.get('pauseAfterFrames', 0)
        original_end += scene['frames'] - added
        if added:
            if not 12 <= added <= 24:
                raise ValueError('Unsupported post-line pause length')
            events.append((original_end, added))
    return events


def _shift(value, events, frames=False, end=False):
    # A word that ends exactly at the inserted pause keeps its original end.
    def crosses(point):
        threshold = point if frames else point / 30
        tolerance = 0 if frames else 0.000001
        return value > threshold + tolerance if end else value >= threshold - tolerance
    amount = sum(added for point, added in events if crosses(point))
    return value + amount if frames else round(value + amount / 30, 6)


def shift_timing(timing, events):
    shifted = json.loads(json.dumps(timing))
    for collection in ('captions', 'subtitle_cues'):
        for cue in shifted.get(collection, []):
            cue['start'] = _shift(cue['start'], events)
            cue['end'] = _shift(cue['end'], events, end=True)
            for word in cue.get('words', []):
                word['start'] = _shift(word['start'], events)
                word['end'] = _shift(word['end'], events, end=True)
    for beat in shifted.get('speech', []):
        beat['start_frame'] = _shift(beat['start_frame'], events, frames=True)
        beat['end_frame'] = _shift(beat['end_frame'], events, frames=True, end=True)
        for word in beat.get('words', []):
            word['start'] = _shift(word['start'], events)
            word['end'] = _shift(word['end'], events, end=True)
    return shifted


def _srt(captions):
    def stamp(seconds):
        n = round(seconds * 1000)
        return f'{n // 3600000:02}:{n // 60000 % 60:02}:{n // 1000 % 60:02},{n % 1000:03}'
    return ''.join(f"{i + 1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}\n\n"
                   for i, c in enumerate(captions))


def prepare_pause(folder, plan, story):
    """Make the render audio, captions and scene timeline agree on each pause."""
    from media import write_captions
    folder = Path(folder)
    events = pause_events(plan)
    if not events:
        return False
    source = folder / ('master.wav' if (folder / 'master.wav').is_file() else 'mix.wav')
    if not source.is_file():
        raise ValueError('Missing recorded audio for visual pause')
    with wave.open(str(source), 'rb') as source_wave:
        params = source_wave.getparams()
        if params.comptype != 'NONE':
            raise ValueError('Visual pause requires PCM audio')
        raw = source_wave.readframes(params.nframes)
    width = params.sampwidth * params.nchannels
    output = bytearray()
    cursor = 0
    for point, added in events:
        boundary = round(point * params.framerate / 30) * width
        if boundary < cursor or boundary > len(raw):
            raise ValueError('Visual pause falls outside narration')
        output.extend(raw[cursor:boundary])
        output.extend(bytes(round(added * params.framerate / 30) * width))
        cursor = boundary
    output.extend(raw[cursor:])
    temporary = folder / 'dialogue.pause.tmp.wav'
    with wave.open(str(temporary), 'wb') as result:
        result.setparams(params)
        result.writeframes(output)
    temporary.replace(folder / 'dialogue.wav')
    write_captions(folder, story)
    timing = shift_timing(json.loads((folder / 'timing.json').read_text()), events)
    (folder / 'timing.json').write_text(json.dumps(timing, ensure_ascii=False, indent=2))
    (folder / 'subtitles.srt').write_text(_srt(timing['captions']))
    return True


def prepare_revision_audio(folder, revised, plan, story):
    """Build a second cut from the unshifted mix when its plan has pauses."""
    folder, revised = Path(folder), Path(revised)
    if not pause_events(plan):
        shutil.copyfile(folder / 'dialogue.wav', revised / 'dialogue.wav')
        return False
    source = folder / ('master.wav' if (folder / 'master.wav').is_file() else 'mix.wav')
    if not source.is_file():
        raise ValueError('Missing original audio for revised visual pause')
    shutil.copyfile(source, revised / source.name)
    return prepare_pause(revised, plan, story)
