"""Build comparable one-minute auditions without mutating provider output."""
from pathlib import Path
import json
import sys
import wave
import numpy as np

from .production import RATE, analyze, master, sections


def assemble(folder,voice,output):
    lines=json.loads((Path(__file__).parent/'sample.json').read_text())
    metadata=sections(lines,voice)
    clips=[]
    for i,item in enumerate(metadata):
        file=folder/f'beat{i}.wav'
        item['metrics']=analyze(file)
        with wave.open(str(file)) as reader:
            audio=np.frombuffer(reader.readframes(reader.getnframes()),dtype='<i2')
        active=np.flatnonzero(abs(audio.astype(float))>200)
        if not active.size: raise ValueError('Empty speech')
        a=max(0,active[0]-int(.06*RATE))
        b=min(len(audio),active[-1]+int(.10*RATE))
        clip=audio[a:b].astype(float)
        fade=np.linspace(0,1,min(160,len(clip)//2))
        clip[:len(fade)]*=fade
        clip[-len(fade):]*=fade[::-1]
        clips.append(clip)
    length=sum(map(len,clips))
    # Distribute the available breathing room between sections, not after the last word.
    tail=round(.16*RATE)
    pause=min(round(.8*RATE),max(0,(60*RATE-length-tail)//max(1,len(clips)-1)))
    samples=np.concatenate([np.concatenate((clip,np.zeros(pause))) for clip in clips[:-1]]+[clips[-1],np.zeros(tail)])
    if 0<60*RATE-len(samples)<len(clips): samples=np.pad(samples,(0,60*RATE-len(samples)))
    raw=output/(voice+'-raw.wav')
    with wave.open(str(raw),'wb') as wav:
        wav.setparams((1,2,RATE,0,'NONE','NONE'))
        wav.writeframes(samples.astype('<i2').tobytes())
    processed=output/(voice+'-master.wav')
    report={'raw':analyze(raw),'master':master(raw,processed),'lines':metadata,'spoken_seconds':round(length/RATE,2)}
    (output/(voice+'-report.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report

if __name__=='__main__':
    root=Path(sys.argv[1])
    output=Path(sys.argv[2])
    output.mkdir(parents=True,exist_ok=True)
    for voice in ('indic','rohit'):
        result=assemble(root/voice,voice,output)
        print(voice,result['spoken_seconds'],result['raw']['duration'],result['master']['metrics']['flags'])
