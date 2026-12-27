"""Live test harness for a prewritten mixed-language fixture.
Requires a dedicated test run and the speech to be synthesized in the staging directory.
"""
from worker import Run,Block,score
from render import *
from studio import *
import sys

def execute(path,stage):
    run=Run(path)
    if stage.is_dir():
        for name in ('story','critic','critic-speech','editor','speech-check','timing','storyboard','motion'):
            source=path/(name+'.json')
            if source.exists() and not (path/(name+'-pass2.json')).exists():
                source.rename(path/(name+'-pass2.json'))
        shutil.copy(stage/'story.json',path/'story.json')
        state(path,status='running',message='Retesting the revised story and timing')
    story=read(path/'story.json')
    run.context={'research':read(path/'research.json'),'writer':story}
    validate(story)
    run.stage('critic','Checking the rewrite against the original sources')
    verdict=run.agent('critic',{'review':'Review this prewritten script for factual claims, title, hook, Hinglish phrasing, CTA, audience, and exact correspondence between the two scripts. The only supported claims are the provided ledger. Audio synthesis and subsequent timing checks are in progress.'})
    if verdict['approved'] is not True: raise Block(str(verdict['findings'])[:500])
    for asset in (ROOT/'rig').iterdir():
        if asset.is_file(): shutil.copy(asset,path/asset.name)
    run.stage('audio','Synthesizing the Hinglish rewrite')
    last=0
    for _ in range(120):
        import hashlib
        count=sum((path/f'beat{i}.indic').read_text()==hashlib.sha256(json.dumps([b['speech'],b['speed'],'fb652a96e508091045890dae5bb99fe511facbcf']).encode()).hexdigest() for i,b in enumerate(story['beats']))
        if count!=last:
            run.stage('audio',f'Voice · {count} of {len(story["beats"])} beats')
            last=count
        if stage.is_dir() and (stage/'voice.json').exists():
            for source in list(stage.glob('beat*.indic'))+list(stage.glob('beat*.wav'))+[stage/'voice.json']:
                shutil.copy(source,path/source.name)
        if count==len(story['beats']): break
        time.sleep(10)
    else: raise Block('Synthesis timed out')
    narrate(path,story)
    write(path/'story.json',story)
    report=read(path/'speech-check.json')
    review=run.agent('critic-speech',{'review':'Compare both independent language decodings of each clip. Check English terms against the English decode and Hindi against Hindi. Flag meaningful discrepancies, including negations. Ignore harmless differences in script and spelling. Return approved and findings.','transcript':report['segments'],'duration':read(path/'audio.json')['duration']})
    report.update(verified=review['approved'],findings=review.get('findings',[]))
    write(path/'speech-check.json',report)
    film=Film(path)
    run.stage('editor','Reviewing the phone-size storyboard and motion')
    film.board()
    board=run.agent('editor',{'shots':story['beats'],'motion':read(path/'motion.json')},[path/'board1.png',path/'motion.png'])
    if board['approved'] is not True or review['approved'] is not True:
        raise Block('Review flagged issues. Inspect the speech and board reports.')
    run.finish(film,story)

if __name__=='__main__':
    path=RUNS/sys.argv[1]
    try: execute(path,path/'pass3')
    except Exception as e:
        state(path,status='quality_blocked',message=str(e)[:500])
        raise
