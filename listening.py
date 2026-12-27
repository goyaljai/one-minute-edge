"""Direct listening checks on decoded audio from the selected movie."""
import hashlib, json, re, tempfile, subprocess
from pathlib import Path
from media import ROOT, command, load, require, save

MODEL=ROOT/'models'/'listener'
CLI=MODEL/'llama-b13721'/'llama-mtmd-cli'

def windows(beats, speech):
    """Prioritize disputed pronunciations, with an opening and a closing sample."""
    disputed=[]
    for finding in speech.get('findings',[]):
        match=re.match(r'(?:beat\s*)?(\d+)\b',str(finding.get('line','')),re.I)
        if not match: continue
        index=int(match[1])-1
        if 0<index<len(beats)-1:
            priority=0 if 'pronunciation' in finding.get('severity','').lower() else 1
            disputed.append((priority,index))
    targets=[0]
    for _,i in sorted(disputed):
        if i not in targets: targets.append(i)
        if len(targets)==3: break
    if len(targets)==1: targets.append(len(beats)//2)
    targets.append(len(beats)-1)
    for index in targets:
        beat=beats[index]
        fps=beat.get('fps',24)
        start=beat['start_frame']/fps
        end=beat['end_frame']/fps
        yield dict(beat=index,start=round(start,3),end=round(min(end,start+8),3))

def listen(movie,window,timeout=150):
    """The audio model gets only a sound excerpt, without the expected words."""
    with tempfile.TemporaryDirectory() as tmp:
        clip=Path(tmp)/'listen.wav'
        command('ffmpeg','-v','error','-xerror','-ss',str(window['start']),'-i',movie,
                '-t',str(window['end']-window['start']),'-map','0:a:0','-ac','1','-ar','16000',clip)
        prompt='Listen to the recording. Quote what the speaker says in Roman script, then describe the clarity, pace and intonation. Name any unclear word. If unsure say unsure. Keep it brief.'
        args=[CLI,'-m',MODEL/'Qwen2.5-Omni-3B-Q4_K_M.gguf','--mmproj',MODEL/'mmproj-Qwen2.5-Omni-3B-Q8_0.gguf',
              '--no-warmup','-t','3','-c','2048','-n','88','--temp','0','--audio',clip,'-p',prompt]
        result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,check=True)
        heard=result.stdout.decode().strip()
        require(heard and 'mtmd batch encoding done' in result.stderr.decode(errors='replace'),'Audio listener did not process the clip')
        return dict(window,heard=heard)

def performance(path, index):
    """Listen to a whole take, including its ending, independently of the script."""
    import wave
    with wave.open(str(path),'rb') as audio:
        duration=audio.getnframes()/audio.getframerate()
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    cache=path.parent/f'heard-{digest[:16]}.json'
    if not cache.is_file():
        save(cache,listen(path,dict(beat=index,start=0,end=duration)))
    return load(cache)['heard']

def inspect(folder,cut,progress):
    movie=folder/f'cut{cut}.mp4'
    board=folder/'storyboard-cut1.json' if cut==1 and (folder/'storyboard-cut1.json').exists() else folder/'storyboard.json'
    beats=load(board)
    speech=load(folder/'speech-check.json')
    digest=hashlib.sha256(movie.read_bytes()).hexdigest()
    path=folder/f'listening{cut}.json'
    report=load(path) if path.exists() else {}
    if report.get('movie_sha256')!=digest:
        report=dict(movie_sha256=digest,model='Qwen2.5-Omni-3B',samples=[])
    clips=list(windows(beats,speech))
    if len(report['samples'])>len(clips):
        report['samples']=report['samples'][:len(clips)]
        save(path,report)
    for i,clip in enumerate(clips):
        if i<len(report['samples']) and all(report['samples'][i].get(k)==v for k,v in clip.items()): continue
        progress(i,len(clips))
        report['samples'][i:]=[listen(movie,clip)]
        save(path,report)
    return report
