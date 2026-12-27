"""Opt-in speech preparation and mastering. Original model adapters own the raw takes."""
from pathlib import Path
import json
import re
import hashlib
import os
import subprocess
import wave
import tempfile
import shutil
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
RATE=24000
REGISTRY=json.loads((ROOT/'narration/registry.json').read_text())
GLOBAL=json.loads((ROOT/'narration/technical.json').read_text())
NUMBERS=('शून्य','एक','दो','तीन','चार','पाँच','छह','सात','आठ','नौ','दस')
DIRECTIONS={'hook','introduction','explanation','technical detail','storytelling','emphasis','question','transition','conclusion'}

def pronounce_ids(text,spoken,pronunciation=GLOBAL['IDs']):
    """Respect the display spelling and keep the singular ID separate."""
    if not re.search(r'(?<!\w)IDs(?!\w)',text): return spoken
    pattern=r'(?<!\w)(?:आ[ईइ][,\s]*डी(?:[,\s]*एस|[जज़]़?|\s*स)|I[. -]*D[. -]*s)(?!\w)'
    return re.sub(pattern,lambda _:pronunciation,spoken,flags=re.I)


def prepare(text,spoken=None,overrides=None):
    """Use the approved phonetic spelling as the authority for mixed-language dialogue."""
    dictionary={**GLOBAL,**(overrides or {})}
    if not text.strip(): raise ValueError('Empty narration')
    if not all(isinstance(k,str) and k.strip() and isinstance(v,str) and v.strip() for k,v in dictionary.items()):
        raise ValueError('Invalid pronunciation dictionary')
    speech=spoken or text
    if not spoken:
        for term in sorted(dictionary,key=len,reverse=True):
            speech=re.sub(r'(?<!\w)'+re.escape(term)+r'(?!\w)',lambda _:dictionary[term],speech,flags=re.I)
    else:
        # Only replace a matching spoken form of a term present in the display line.
        voice_terms={'LLM':'लार्ज लैंग्वेज मॉडल','SLM':'स्मॉल लैंग्वेज मॉडल',
                     'ID':GLOBAL['ID'],**(overrides or {})}
        speech=pronounce_ids(text,speech,dictionary['IDs'])
        for term,value in sorted(voice_terms.items(),key=lambda pair:-len(pair[0])):
            if term=='IDs': continue
            if not re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',text,flags=re.I): continue
            pronunciation=GLOBAL.get(term,term)
            pattern=r'(?<!\w)'+r'\s*'.join(map(re.escape,pronunciation.split()))+r'(?!\w)'
            speech=re.sub(pattern,lambda _:value,speech,flags=re.I)
    speech=re.sub(r'(?<=\d)\s*([+×=÷])\s*(?=\d)',lambda m:' '+{'+':'जोड़','×':'गुणा','=':'बराबर','÷':'भाग'}[m[1]]+' ',speech)
    speech=re.sub(r'\b\d+\b',lambda m:NUMBERS[int(m[0])] if int(m[0])<=10 else m[0],speech)
    speech=re.sub(r'\s+',' ',speech).strip()
    return {'display_text':text,'spoken_text':speech,'pronunciation':overrides or {}}


def sections(beats,voice,overrides=None):
    if voice not in REGISTRY: raise ValueError('Unknown narrator')
    out=[]
    for i,b in enumerate(beats):
        direction=b.get('direction_type','hook' if i==0 else 'conclusion' if i==len(beats)-1 else 'question' if '?' in b['text'] else 'explanation')
        if direction not in DIRECTIONS: raise ValueError('Unsupported narration direction')
        item=prepare(b['text'],b.get('speech'),overrides)
        item.update(index=i,voice=voice,direction=direction,delivery=b.get('delivery','conversational'),speed=b.get('speed',1))
        item['sentences']=re.split(r'(?<=[.!?।])\s+|\n+',item['display_text'])
        item['digest']=hashlib.sha256(json.dumps([REGISTRY[voice],item],sort_keys=True).encode()).hexdigest()
        out.append(item)
    return out


def provider(folder,voice,lines):
    """Never switch narrator on errors. Local providers retain their own line caches."""
    if voice not in REGISTRY: raise ValueError('Unknown narrator')
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    if voice=='indic-speak':
        endpoint=os.environ.get('STUDIO_INDIC_SPEAK_SERVICE')
        if not endpoint: raise ValueError('Indic-Speak is not configured')
        import requests
        for i,line in enumerate(lines):
            output=folder/f'beat{i}.wav'
            cache=folder/f'beat{i}.service'
            if output.exists() and cache.exists() and cache.read_text()==line['digest']: continue
            response=requests.post(endpoint,json={'model':REGISTRY[voice]['provider'],'text':line['spoken_text'],'language':'hi-en'},timeout=120)
            response.raise_for_status()
            with tempfile.NamedTemporaryFile(dir=folder,suffix='.wav') as temp:
                temp.write(response.content)
                temp.flush()
                with wave.open(temp.name) as wav:
                    if wav.getframerate()!=RATE or wav.getnchannels()!=1 or wav.getnframes()==0: raise ValueError('Unsupported audio response')
                shutil.copyfile(temp.name,output)
            cache.write_text(line['digest'])
        return
    script,env=('indic.py','indic-venv') if voice=='indic' else ('parler.py','parler-venv')
    payload=[dict(speech=line['spoken_text'],speed=line['speed'],delivery=line['delivery']) for line in lines]
    (folder/'lines.json').write_text(json.dumps(payload,ensure_ascii=False))
    subprocess.run([ROOT/env/'bin/python',ROOT/script,folder],check=True,timeout=1800,cwd=ROOT)


def analyze(file):
    with wave.open(str(file),'rb') as audio:
        if audio.getframerate()!=RATE or audio.getnchannels()!=1 or audio.getsampwidth()!=2: raise ValueError('Expected 24 kHz mono PCM')
        samples=np.frombuffer(audio.readframes(audio.getnframes()),dtype='<i2').astype(float)/32768
        if len(samples)!=audio.getnframes() or not samples.size: raise ValueError('Missing audio samples')
    peak=float(abs(samples).max())
    windows=samples[:len(samples)//960*960].reshape(-1,960)
    rms=np.sqrt(np.mean(windows**2,axis=1))
    audible=np.flatnonzero(rms>.008)
    if not len(audible): raise ValueError('Silent speech')
    gaps=np.diff(np.r_[-1,audible,len(windows)])
    flags=[]
    if peak>=.999: flags.append('clipped')
    if gaps.max()*.04>1.4: flags.append('long silence')
    if max(abs(samples[0]),abs(samples[-1]))>.04: flags.append('abrupt boundary')
    if np.percentile(rms[audible],90)/np.percentile(rms[audible],10)>25: flags.append('uneven levels')
    return {'duration':round(len(samples)/RATE,4),'peak_db':round(20*np.log10(peak),2),
            'rms_db':round(10*np.log10(np.mean(samples**2)),2),'pause':round(gaps.max()*.04,2),
            'waveform':[round(float(abs(piece).max()),3) for piece in np.array_split(samples,min(96,len(samples)))],
            'flags':flags}


def master(source,output,profile=None):
    """Preserve the sample clock. No tempo or pitch processing."""
    profile={'highpass':65,'loudness':-17,'peak':-2,'compress':True,'deess':False,**(profile or {})}
    if not 40<=profile['highpass']<=100 or not -22<=profile['loudness']<=-15 or not -4<=profile['peak']<=-1:
        raise ValueError('Mastering setting outside supported range')
    filters=[f"highpass=f={profile['highpass']}",'equalizer=f=2600:t=q:w=1.1:g=0.8']
    if profile['compress']: filters.append('acompressor=threshold=0.14:ratio=1.6:attack=12:release=130')
    if profile['deess']: filters.append('deesser=i=0.18:m=0.22:f=0.55')
    filters.append(f"loudnorm=I={profile['loudness']}:TP={profile['peak']}:LRA=9")
    args=['ffmpeg','-v','error','-y','-i',str(source),'-af',','.join(filters),'-ar',str(RATE),'-ac','1','-c:a','pcm_s16le',str(output)]
    subprocess.run(args,check=True,timeout=90)
    report=analyze(output)
    if abs(report['duration']-analyze(source)['duration'])>.002: raise ValueError('Master changed the timeline')
    return {'settings':profile,'metrics':report}


def finish(folder,story,options):
    """Record section provenance and master a copy of the timed mix."""
    folder=Path(folder)
    items=sections(story['beats'],story['voice'],options.get('dictionary'))
    for index,(item,beat) in enumerate(zip(items,story['beats'],strict=True)):
        path=folder/f'beat{index}.wav'
        item.update(start=beat['start_frame']/30,end=beat['end_frame']/30,
                    raw=path.name,metrics=analyze(path),
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    profile=options.get('profile',{})
    dry=folder/'mix.wav'
    digest=hashlib.sha256(dry.read_bytes()+json.dumps(profile,sort_keys=True).encode()).hexdigest()
    manifest=folder/'voice-production.json'
    if manifest.exists() and (folder/'master.wav').exists() and json.loads(manifest.read_text()).get('digest')==digest:
        return
    report=master(dry,folder/'master.wav',profile)
    report.update(narrator=REGISTRY[story['voice']],sections=items,digest=digest)
    manifest.write_text(json.dumps(report,ensure_ascii=False,indent=2))
