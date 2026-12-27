"""Bind sentence recordings into one beat without touching the original takes."""
from pathlib import Path
import hashlib
import os
import re
import tempfile
import wave
import numpy as np

RATE=24000


def sentences(speech):
    parts=[part for part in re.split(r'(?<=[।?!])\s+',speech.strip()) if part]
    # Preserve natural rhythm for short lines and dependent clauses.
    if len(parts)<2 or len(speech.split())<15 or any(len(p.split())<4 for p in parts):
        return [speech]
    return parts


def key(revision,prompt,speech):
    return hashlib.sha256(f'{revision}\0{prompt}\0{speech}'.encode()).hexdigest()


def join(paths,output):
    clips=[]
    for path in paths:
        with wave.open(str(path),'rb') as reader:
            if (reader.getnchannels(),reader.getframerate(),reader.getsampwidth())!=(1,RATE,2):
                raise ValueError('Unsupported pickup audio')
            sound=np.frombuffer(reader.readframes(reader.getnframes()),dtype='<i2').astype(float)
        active=np.flatnonzero(abs(sound)>200)
        if not len(active): raise ValueError('Empty pickup')
        start=max(0,active[0]-round(.06*RATE))
        stop=min(len(sound),active[-1]+round(.10*RATE))
        clip=sound[start:stop].copy()
        duration=min(120,len(clip)//2)
        fade=np.linspace(0,1,duration)
        clip[:duration]*=fade
        clip[-duration:]*=fade[::-1]
        clips.append(clip)
    pause=np.zeros(round(.09*RATE))
    joined=np.concatenate([part for clip in clips for part in (clip,pause)])
    with tempfile.NamedTemporaryFile(dir=output.parent,delete=False) as temp:
        with wave.open(temp,'wb') as writer:
            writer.setparams((1,2,RATE,0,'NONE','NONE'))
            writer.writeframes(joined.astype('<i2').tobytes())
        name=temp.name
    os.replace(name,output)
