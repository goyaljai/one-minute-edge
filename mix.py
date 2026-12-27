"""Speech-first mix. Keep narration separate from effects and optional licensed score."""
from pathlib import Path
import subprocess,json,wave,math
import numpy as np

RATE=24000
def speech_shape(track,beats):
    """Give a quiet lift to key syllables, leaving their timing unchanged."""
    track=track.astype(float)
    for beat in beats:
        words=beat['words']
        cues=beat.get('emphasis_words',[])
        if not isinstance(cues,list) or len(cues)>3 or any(type(i)!=int or not 0<=i<len(words) for i in cues):
            raise ValueError('Invalid emphasis cue')
        important=[words[i] for i in cues]
        for word in important:
            a=round(word['start']*RATE)
            z=min(len(track),round(word['end']*RATE))
            if z>a: track[a:z]*=1+.13*np.sin(np.linspace(0,math.pi,z-a))**2
    # Match the average level of different voices and smooth the loud peaks.
    rms=np.sqrt(np.mean(track**2))
    if not np.isfinite(rms) or rms<1:
        raise ValueError('Invalid narration level')
    gain=min(1.9,32768*10**(-16.5/20)/rms)
    return 30000*np.tanh(track*gain/30000)

def measure(track):
    track=track.astype(float)/32768
    windows=track[:len(track)//960*960].reshape(-1,960)
    rms=np.sqrt(np.mean(windows**2,axis=1))
    active=np.flatnonzero(abs(track)>.006)
    gaps=np.diff(np.flatnonzero(rms>.01))
    return {'duration':len(track)/RATE,'peak_db':round(20*math.log10(abs(track).max()),2),
        'rms_db':round(20*math.log10(np.mean(track**2)**.5),2),'lead_in':round(active[0]/RATE,3),
        'tail':round((len(track)-1-active[-1])/RATE,3),'longest_pause':round(max(gaps,default=0)*.04,2),
        'clipped_samples':int(np.sum(abs(track)>=.999))}

def apply(folder,track,beats,leveled=False):
    voice=track.astype(float) if leveled else speech_shape(track,beats)
    mix=voice.copy()
    effects=[]
    for beat in beats:
        events=beat.get('effects',[])
        if not isinstance(events,list) or len(events)>3:
            raise ValueError('Too many sound cues')
        for event in events:
            if event.get('type')!='tap':
                raise ValueError('Unsupported sound cue')
            if 'word' in event:
                index=event['word']
                if type(index)!=int or not 0<=index<len(beat['words']):
                    raise ValueError('Unknown sound cue word')
                at=beat['words'][index]['start']
            else:
                at=beat['start_frame']/beat['fps']+event['at']
            start=round(at*RATE)
            end=start+round(.045*RATE)
            if start<round(beat['start_frame']*RATE/beat['fps']) or end>round(beat['end_frame']*RATE/beat['fps']):
                raise ValueError('Tap outside shot')
            # A short damped click with a soft attack, separate from the voice export.
            t=np.arange(end-start)/RATE
            tap=np.sin(2*np.pi*(790*t-3100*t*t))*np.exp(-t*110)*np.minimum(1,t/.003)
            mix[start:end]+=tap*2100
            effects.append({'type':'tap','at':round(at,3)})
    score=Path(__file__).resolve().parent/'rig/score.wav'
    if score.is_file():
        pcm=subprocess.run(['ffmpeg','-v','error','-i',str(score),'-f','f32le','-ar','24000','-ac','1','-'],check=True,stdout=subprocess.PIPE).stdout
        bed=np.frombuffer(pcm,dtype='<f4').astype(float)
        if len(bed)<len(voice): raise ValueError('Score shorter than episode')
        bed=bed[:len(voice)]
        bed*=np.minimum(1,np.arange(len(bed))/(.25*RATE))
        bed*=np.minimum(1,np.arange(len(bed),0,-1)/(.85*RATE))
        # Keep the bed at least 22 dB below average speech and duck during louder syllables.
        level=np.mean(voice**2)**.5/np.mean(bed**2)**.5
        env=np.sqrt(np.mean(voice.reshape(-1,800)**2,axis=1))
        duck=np.interp(np.arange(len(voice)),np.arange(len(env))*800,1/(1+env/13000))
        mix+=bed*level*.079*duck
    mix*=min(1,29500/abs(mix).max())
    for name,audio in (('narration.wav',voice),('mix.wav',mix)):
        with wave.open(str(folder/name),'wb') as f:
            f.setparams((1,2,RATE,0,'NONE','NONE'))
            f.writeframes(audio.astype('<i2').tobytes())
    report={'narration':measure(voice),'mix':measure(mix),'music':score.name if score.exists() else None,'effects':effects}
    (folder/'mix-check.json').write_text(json.dumps(report,indent=2))
    return report
