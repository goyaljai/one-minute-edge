"""Local Indic Parler TTS with a pinned, gated checkpoint."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import wave

DATA = Path(os.environ['STUDIO_DATA'])
MODEL = 'ai4bharat/indic-parler-tts'
REVISION = '660bc53c64ae83150613264111708a0465211237'
DIGEST = 'c68daecb60f80c8f1faf0a6d2e6ddd6de8e224fb19750f3e9a33bca43c552c90'
CACHE = DATA / 'parler-cache'
os.environ.update(HF_HOME=str(CACHE), HF_HUB_DISABLE_IMPLICIT_TOKEN='1',
                  HF_HUB_DISABLE_TELEMETRY='1', HF_HUB_DISABLE_XET='1')


def report(status, message):
    with tempfile.NamedTemporaryFile(dir=DATA, mode='w', delete=False) as tmp:
        json.dump(dict(status=status, message=message), tmp)
    os.replace(tmp.name, DATA / 'parler-status.json')


def download():
    from huggingface_hub import snapshot_download
    token = sys.stdin.read().strip()
    path = Path(snapshot_download(MODEL, revision=REVISION, token=token, max_workers=2,
                                  allow_patterns=['*.json', '*.model', 'model.safetensors', 'README.md']))
    del token
    with (path / 'model.safetensors').open('rb') as weights:
        if hashlib.file_digest(weights, 'sha256').hexdigest() != DIGEST:
            raise ValueError('Weights failed checksum')
    (CACHE / 'snapshot').write_text(str(path))


def load_renderer():
    import torch
    import numpy as np
    from transformers import AutoTokenizer
    from scipy.signal import resample_poly
    from parler_tts import ParlerTTSForConditionalGeneration
    torch.set_num_threads(3)
    torch.manual_seed(471)
    path = (CACHE / 'snapshot').read_text()
    model = ParlerTTSForConditionalGeneration.from_pretrained(path, local_files_only=True).eval()
    tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
    encoder = model.config.text_encoder._name_or_path
    if encoder not in ('google/flan-t5-large', 'google/flan-t5-base', 'google/flan-t5-xl', 'google/flan-t5-small', 't5-large', 't5-base'):
        raise ValueError('Unexpected speaker description tokenizer')
    description = AutoTokenizer.from_pretrained(encoder, token=False, local_files_only=True)
    def render_take(speech,prompt,seed,wav):
        torch.manual_seed(seed)
        style=description(prompt,return_tensors='pt')
        text=tokenizer(speech,return_tensors='pt')
        with torch.inference_mode():
            output=model.generate(input_ids=style.input_ids,attention_mask=style.attention_mask,
                prompt_input_ids=text.input_ids,prompt_attention_mask=text.attention_mask,max_new_tokens=1100)
        samples=resample_poly(output[0].cpu().float().numpy(),24000,model.config.sampling_rate)
        peak=np.abs(samples).max()
        if not np.isfinite(peak) or peak<.01 or len(samples)<12000: raise ValueError('Invalid voice sample')
        with tempfile.NamedTemporaryFile(dir=wav.parent,delete=False) as temp:
            with wave.open(temp,'wb') as out:
                out.setparams((1,2,24000,0,'NONE','NONE'))
                audio=(samples/peak*25500).astype('<i2')
                out.writeframes(np.pad(audio,(0,3840)).tobytes())
            name=temp.name
        os.replace(name,wav)
    return render_take


def produce(folder, beats):
    folder.mkdir(exist_ok=True)
    renderer=None
    def render_take(speech,prompt,seed,wav):
        nonlocal renderer
        if renderer is None:
            renderer=load_renderer()
        renderer(speech,prompt,seed,wav)

    for index, beat in enumerate(beats):
        speed=beat['speed']
        pace = 'slightly slow' if speed<.97 else 'slightly fast' if speed>=1.03 else 'moderate'
        delivery=beat.get('delivery','conversational')
        if delivery not in ('question','surprise','explanation','conversational','invitation'):
            raise ValueError('Unsupported delivery')
        style_text={'question':'curious and slightly animated, with a gently rising pitch',
                    'surprise':'lively and surprised, with expressive pitch changes',
                    'explanation':'clear and deliberate, with a measured tone',
                    'conversational':'expressive and conversational, with a moderate pitch',
                    'invitation':'friendly and confident, with a warm tone'}[delivery]
        alternate=beat.get('alternate_take',False)
        if alternate:
            style_text='conversational and expressive, with crisp consonants, a slight pause around technical words and a distinct change in pitch on the main point'
            pace='moderate'
        prompt = f"Rohit's voice is {style_text}. He speaks conversational Hindi with an Indian accent at a {pace} speaking rate, close to the microphone, with very clear audio and no background noise."
        cache=folder/f'beat{index}.parler'
        wav=folder/f'beat{index}.wav'
        key=hashlib.sha256(json.dumps([REVISION,beat['speech'],prompt]).encode()).hexdigest()
        if beat.get('sentence_cache'):
            from narration.pickups import sentences,join,key as sentence_key
            parts=sentences(beat['speech'])
            if len(parts)>1:
                library=folder/'spoken-sections'
                library.mkdir(exist_ok=True)
                keys=[sentence_key(REVISION,prompt,part) for part in parts]
                files=[library/(digest+'.wav') for digest in keys]
                for part,path,digest in zip(parts,files,keys):
                    if path.exists():continue
                    render_take(part,prompt,int(digest[:8],16),path)
                join(files,wav)
                cache.write_text(key)
                continue
        if cache.exists() and wav.exists() and cache.read_text()==key:
            continue
        render_take(beat['speech'],prompt,(947 if alternate else 471)+index,wav)
        cache.write_text(key)
    (folder / 'voice.json').write_text(json.dumps(dict(provider=MODEL, voice='Rohit', revision=REVISION,
                                                       model_sha256=DIGEST, language='hi-en', device='cpu')))


def setup():
    try:
        download()
        report('loading', 'Model downloaded. Generating the Rohit sample on CPU.')
        produce(DATA / 'parler-sample', [{'speech':'फ़ोन में मॉडल फिट हो गया। फिर रिप्लाई में इतनी देर क्यों?', 'speed':1.07}])
        report('ready', 'Rohit is ready. Play the sample in Studio.')
    except Exception as error:
        code = getattr(getattr(error, 'response', None), 'status_code', None)
        message = 'Check access to Indic Parler-TTS and the token permissions.' if code in (401,403) else 'Setup failed during download or synthesis. Retry setup.'
        report('error', message)
        (DATA / 'parler-error.txt').write_text(type(error).__name__)


if __name__ == '__main__':
    if sys.argv[1] == 'setup':
        setup()
    else:
        path = Path(sys.argv[1])
        produce(path, json.loads((path / 'lines.json').read_text()))
