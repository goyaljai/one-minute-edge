"""Render Devanagari Hinglish with the local Kokoro male voice."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import wave

import numpy as np
import onnxruntime as ort


STORE = Path(__file__).resolve().parent / 'models/mixed'
REVISION = '1939ad2a8e416c0acfeecc08a694d14ef25f2231'
HASHES = {
    'model_quantized.onnx': 'fbae9257e1e05ffc727e951ef9b9c98418e6d79f1c9b6b13bd59f5c9028a1478',
    'hm_omega.bin': 'b02d9222d9ed00ce26b302173a862c2c93f96cc40b5c422b8d14910b9ff34137',
    'hm_psi.bin': '644daf88ba8aeb7bd08950bbdcd4453bb280864e49dc4df93fabc6be32e03f37',
}


def phonemes(text):
    output = []
    for piece in re.split(r'([।,.!?])', text):
        if not piece.strip():
            continue
        if piece in '।,.!?':
            output.append('.' if piece == '।' else piece)
            continue
        result = subprocess.run(
            ['espeak-ng', '-q', '--ipa', '-v', 'hi', '--stdin'],
            input=piece, text=True, capture_output=True, check=True, timeout=8,
        )
        output.append(result.stdout.strip().replace('ʌ', 'ɐ'))
    return ' '.join(output)


def produce(path, beats, voice='hm_psi'):
    if voice not in ('hm_psi','hm_omega'):
        raise ValueError('Unknown voice')
    required=('model_quantized.onnx',voice+'.bin')
    for name in required:
        expected=HASHES[name]
        with (STORE / name).open('rb') as handle:
            if hashlib.file_digest(handle, 'sha256').hexdigest() != expected:
                raise ValueError('Voice checksum mismatch')
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    model = ort.InferenceSession(
        str(STORE / 'model_quantized.onnx'), sess_options=options, providers=['CPUExecutionProvider']
    )
    vocab = json.loads((STORE / 'tokenizer.json').read_text())['model']['vocab']
    style = np.fromfile(STORE / (voice+'.bin'), dtype=np.float32).reshape(-1, 256)
    for index, beat in enumerate(beats):
        ipa = phonemes(beat['speech'])
        ids = [vocab[c] for c in '$' + ipa + '$' if c in vocab]
        if not 3 <= len(ids) <= 510:
            raise ValueError('Invalid phonetic input')
        inputs = {
            'input_ids': np.array([ids], dtype=np.int64),
            'style': style[len(ids)-2:len(ids)-1],
            'speed': np.array([beat['speed']], dtype=np.float32),
        }
        samples = model.run(None, inputs)[0].ravel()
        peak = np.max(abs(samples))
        if not np.isfinite(peak) or peak < .01:
            raise ValueError('Invalid voice waveform')
        with wave.open(str(path / f'beat{index}.wav'), 'wb') as out:
            out.setparams((1, 2, 24000, 0, 'NONE', 'NONE'))
            out.writeframes((samples / peak * 25500).astype('<i2').tobytes())
    metadata = dict(provider='Kokoro ONNX', voice=voice, revision=REVISION,
                    language='hi-en', device='cpu', phonemizer='espeak-ng hi', hashes={name:HASHES[name] for name in required})
    (path / 'voice.json').write_text(json.dumps(metadata))
