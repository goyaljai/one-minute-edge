"""Pinned Hinglish TTS bridge. The setup subprocess alone receives the access token."""
from pathlib import Path
import hashlib
import json
import os
import sys
import wave

ROOT=Path(__file__).resolve().parent
HOME=Path(os.environ.get('STUDIO_DATA',ROOT/'data'))
CACHE=HOME/'indic-cache'
MODEL='ai4bharat/IndicF5'
REVISION='fb652a96e508091045890dae5bb99fe511facbcf'
CHECKSUM='ba7f3671180fb7784e24bd1dafc96e729a38ce02e7f6d3877cdef32525a1865c'
UPSTREAM='1bce934b26f25edf2cf8a6af0488923b00a07067'
os.environ['HF_HOME']=str(CACHE)
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
os.environ['HF_HUB_DISABLE_IMPLICIT_TOKEN']='1'
os.environ['HF_HUB_DISABLE_XET']='1'
os.environ['HF_HUB_OFFLINE']='1' if sys.argv[1]!='setup' else '0'
sys.path.insert(0,str(ROOT/'hinglish'))

def fetch():
    from huggingface_hub import snapshot_download,hf_hub_download
    token=sys.stdin.read().strip()
    path=Path(snapshot_download(MODEL,token=token,revision=REVISION,allow_patterns=['model.py','config.json','checkpoints/vocab.txt','model.safetensors','README.md'],max_workers=2))
    del token
    with (path/'model.safetensors').open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=CHECKSUM:
            raise ValueError('IndicF5 weights checksum failed')
    for file in ('config.yaml','pytorch_model.bin'):
        hf_hub_download('charactr/vocos-mel-24khz',file,token=False,revision='0feb3fdd929bcd6649e0e7c5a688cf7dd012ef21')
    (CACHE/'snapshot').write_text(str(path))
    for folder,revision in [('models--ai4bharat--IndicF5',REVISION),('models--charactr--vocos-mel-24khz','0feb3fdd929bcd6649e0e7c5a688cf7dd012ef21')]:
        refs=CACHE/'hub'/folder/'refs'
        refs.mkdir(exist_ok=True)
        (refs/'main').write_text(revision)

def model():
    import inference
    import torch
    from transformers import AutoModel
    torch.set_num_threads(3)
    inference._check_patch_active()
    # The published model downloads its vocabulary by repository ID in __init__.
    # Resolve it from the pinned local cache and avoid slow CPU code generation.
    compile_model=torch.compile
    torch.compile=lambda module: compile_model(module,backend='eager')
    try:
        engine=AutoModel.from_pretrained(MODEL,revision=REVISION,trust_remote_code=True,local_files_only=True).to('cpu').eval()
    finally:
        torch.compile=compile_model
    # Limit CPU sampling steps for the VPS renderer. Preserve the original network and vocoder.
    import functools
    module=sys.modules[type(engine).__module__]
    module.infer_process=functools.partial(module.infer_process,nfe_step=12)
    def synthesize(text,ref_audio_path,ref_text,speed):
        engine.config.speed=speed
        return engine(text=text,ref_audio_path=ref_audio_path,ref_text=ref_text)
    return synthesize

def produce(folder,lines):
    import inference
    import numpy as np
    import re
    engine=model()
    reference=ROOT/'hinglish/reference.wav'
    transcript=(ROOT/'hinglish/reference.txt').read_text().strip()
    folder.mkdir(exist_ok=True)
    for idx,beat in enumerate(lines):
        text=beat['speech']
        if re.search('[a-zA-Z]',text) or not re.search('[\u0900-\u097f]',text):
            raise ValueError('Use Devanagari for the spoken track')
        seed=hashlib.sha256(json.dumps([text,beat['speed'],REVISION]).encode()).hexdigest()
        source=folder/f'beat{idx}.indic'
        wav=folder/f'beat{idx}.wav'
        if source.exists() and wav.exists() and source.read_text()==seed:
            continue
        # The writer supplies a complete Devanagari pronunciation, avoiding ambiguous Roman names.
        audio=inference.synthesize(engine,text,str(reference),transcript,preprocess=True,speed=beat['speed'])
        if not np.isfinite(audio).all() or len(audio)<12000 or len(audio)>24_000*20 or abs(audio).max()<.01:
            raise ValueError('Invalid speech waveform')
        with wave.open(str(wav),'wb') as output:
            output.setparams((1,2,24000,0,'NONE','NONE'))
            output.writeframes((audio/abs(audio).max()*25500).astype('<i2').tobytes())
        source.write_text(seed)
    (folder/'voice.json').write_text(json.dumps({'provider':'harrrshall/hinglish-tts','revision':UPSTREAM,'model':MODEL,'model_revision':REVISION,'model_sha256':CHECKSUM,'device':'cpu','voice':'upstream Hindi reference','language':'hi-en','license':'Research/demo. Commercial use requires separate verification.','reference':'data/reference_audio/hindi_ref.wav','sync':'Waveform envelope, not phoneme timestamps'}))

if __name__=='__main__':
    if sys.argv[1]=='setup':
        fetch()
        produce(HOME/'audition',[{'speech':'फ़ोन में मॉडल फिट हो गया। फिर रिप्लाई में इतनी देर क्यों?','speed':1.04}])
    else:
        folder=Path(sys.argv[1])
        produce(folder,json.loads((folder/'lines.json').read_text()))
