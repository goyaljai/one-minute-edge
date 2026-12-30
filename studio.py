import os, json, re, time, secrets, shutil, fcntl, hmac, hashlib, tempfile, zipfile
import subprocess
from pathlib import Path
from contextlib import contextmanager
from urllib.parse import urlsplit, parse_qs
from flask import Flask, request, send_file, abort, jsonify
from itsdangerous import URLSafeTimedSerializer, BadSignature
import codex_quota

ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv('STUDIO_DATA',ROOT/'data')).resolve()
RUNS = DATA/'runs'
RUNS.mkdir(parents=True,exist_ok=True)
app = Flask(__name__,static_folder=None)
app.config.update(MAX_CONTENT_LENGTH=12*1024*1024,MAX_FORM_MEMORY_SIZE=256*1024)
ROLES = ['intake','research','audience','writer','critic','audio','director','artist','editor','render','review','comparison']
TERMINAL = {'failed','quality_blocked','needs_visual_review','approved'}
QUEUE_LIMIT = 16
AUTO_REPAIR_LIMIT = 3
EPISODE_ACTIVE_SECONDS = 2700

def processing_used(info):
    """Cumulative active production time; queue wait does not consume budget."""
    started=info.get('production_started')
    if isinstance(started,(int,float)):
        ended=time.time() if info.get('status')=='running' else info.get('production_finished',info.get('updated',started))
        current=max(0,ended-started)
    else:
        current=0
    return info.get('episode_processing_used',0)+current

def remaining_episode_seconds(info):
    return EPISODE_ACTIVE_SECONDS-processing_used(info)

def automatic_budget_available(info):
    return (info.get('auto_repair_count',0)<AUTO_REPAIR_LIMIT and
            remaining_episode_seconds(info)>0)
def read(path):
    return json.loads(path.read_text())
def write(path,data):
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as tmp:
        json.dump(data,tmp,ensure_ascii=False,indent=2)
        if os.geteuid()==0:
            owner=path.parent.stat()
            os.fchown(tmp.fileno(),owner.st_uid,owner.st_gid)
    os.replace(tmp.name,path)

def create_run_dir(path):
    path.mkdir(mode=0o700)
    if os.geteuid()==0:
        owner=path.parent.stat()
        os.chown(path,owner.st_uid,owner.st_gid)

def finalize_run_owner(path):
    """Make copied run inputs readable by the service after an admin repair."""
    if os.geteuid()==0:
        owner=path.stat()
        for item in path.iterdir():
            if item.is_file(): os.chown(item,owner.st_uid,owner.st_gid)

@contextmanager
def locked():
    with (DATA/'state.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        yield

def state(path,**fields):
    with locked():
        data = read(path/'state.json')
        now=time.time()
        if data.get('status')=='running' and fields.get('status',data['status'])!='running':
            data['production_finished']=now
        data.update(fields,updated=now)
        write(path/'state.json',data)
        return data

def jobs():
    return sorted((p.parent for p in RUNS.glob('*/state.json')),key=lambda p:p.stat().st_mtime,reverse=True)

def runpath(id):
    if not re.fullmatch('[a-f0-9]{32}',id) or not (RUNS/id/'state.json').is_file():
        abort(404)
    return RUNS/id

def cleanup():
    with locked():
        for path in jobs():
            info=read(path/'state.json')
            if info.get('expires',float('inf'))<=time.time() and info['status'] in TERMINAL:
                shutil.rmtree(path)

def key():
    return (DATA/'access').read_text().strip()
def signer():
    return URLSafeTimedSerializer(key(),salt='studio-media-v1')

@app.before_request
def auth():
    if request.path in ('/','/session','/health') or request.path.startswith('/static/'):
        return
    if not hmac.compare_digest(request.cookies.get('studio',''),key()):
        abort(401)
    if request.method!='GET' and request.headers.get('X-Studio')!='1':
        abort(403)

@app.after_request
def headers(response):
    response.headers['Cache-Control']='private, no-store'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Content-Security-Policy']="default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response

@app.get('/health')
def health():
    return {'ready':(DATA/'ready').exists() and time.time()-(DATA/'ready').stat().st_mtime<120}

@app.get('/api/codex-usage')
def codex_usage():
    return codex_quota.current()

@app.get('/api/parler')
def parler_status():
    return voice_status('parler')

@app.get('/api/voice')
def voice_status(provider='voice'):
    return {'status':'retired','message':'Studio now exports silent videos for your own narration.'}

@app.post('/api/parler')
def setup_parler():
    return setup_voice('parler')

@app.post('/api/voice')
def setup_voice(provider='voice'):
    abort(410,description='Generated speech setup has been retired. Studio exports silent videos for your narration.')

@app.get('/api/parler/sample')
def parler_sample():
    if parler_status()['status']!='ready': abort(404)
    return send_file(DATA/'parler-sample/beat0.wav')

@app.get('/api/voice/sample')
def voice_sample():
    if voice_status()['status']!='ready': abort(404)
    return send_file(DATA/'audition/beat0.wav')

@app.get('/api/voice/compare/<voice>')
def comparable_voice_sample(voice):
    if voice not in ('indic','rohit'): abort(404)
    path=DATA/'voice-study'/voice/'beat0.wav'
    if not path.is_file(): abort(404)
    return send_file(path)

@app.get('/')
def index():
    return send_file(ROOT/'static/index.html')

@app.get('/static/<name>')
def static(name):
    if name not in ('app.js','style.css','workshop.webp','icons.svg','inter.woff2','Roboto.ttf'):
        abort(404)
    return send_file(ROOT/'static'/name)

@app.post('/session')
def session():
    supplied=request.get_data()
    if len(supplied)>128: abort(403)
    if not hmac.compare_digest(supplied,key().encode()):
        digest=hashlib.sha256(supplied).hexdigest()
        with locked():
            invitations=DATA/'device-links.json'
            links=read(invitations) if invitations.is_file() else {}
            expiry=links.pop(digest,None)
            if expiry is not None: write(invitations,links)
        if not isinstance(expiry,(int,float)) or expiry<=time.time():
            abort(403)
    response=jsonify(ok=True)
    response.set_cookie('studio',key(),secure=True,httponly=True,samesite='Strict',path='/studio/',max_age=86400*30)
    return response

@app.post('/api/device-link')
def device_link():
    """Let an authenticated browser pair one other browser without exposing the master key."""
    token=secrets.token_urlsafe(32)
    expires=time.time()+86400
    with locked():
        invitations=DATA/'device-links.json'
        links=read(invitations) if invitations.is_file() else {}
        links={digest:until for digest,until in links.items() if until>time.time()}
        links[hashlib.sha256(token.encode()).hexdigest()]=expires
        write(invitations,links)
    return {'token':token,'expires':expires}

def visible_job(path):
    info=read(path/'state.json')
    for key in ('source','remake','revision'):
        if info.get(key) and not (RUNS/info[key]/'state.json').is_file():
            info.pop(key)
    if info.get('status')=='quality_blocked' and not info.get('winner') and info.get('message','').startswith(('[{','{')):
        info['message']='The script review found a problem before recording. The original brief is saved.'
    if info.get('message')=='ValueError: Episode exceeded 45 minutes':
        info.update(message='Narration checks reached the 45-minute production limit before rendering. Your original brief is saved.',timed_out=True)
    return info

@app.get('/api/jobs')
def list_jobs():
    results=[]
    for p in jobs():
        item=visible_job(p)
        if (p/'story.json').exists() and not item.get('timed_out'):
            item['title']=read(p/'story.json').get('title')
        results.append(item)
    if request.args.get('view')=='episodes':
        return episode_list(results)
    return results

def episode_list(results):
    """Collapse related cuts for browsing while keeping direct links to every run."""
    by_id={item['id']:item for item in results}
    groups={}
    for item in results:
        root=item
        seen=set()
        while root.get('source') in by_id and root['id'] not in seen:
            seen.add(root['id'])
            root=by_id[root['source']]
        groups.setdefault(root['id'],[]).append(item)
    config=DATA/'library.json'
    library=read(config) if config.is_file() else {}
    order=library.get('order',[])
    hidden=set(library.get('hidden',[]))
    episodes=[]
    for root in dict.fromkeys([*order,*groups]):
        if root in hidden or root not in groups: continue
        runs=sorted(groups[root],key=lambda item:item['created'],reverse=True)
        # Keep the playable cut available during a new revision.
        live=next((item for item in runs if item['status'] in ('running','queued','needs_user_input')),None)
        ready=next((item for item in runs if item['status'] in ('approved','needs_visual_review')),None)
        if ready and live:
            episodes.append(dict(ready,active_revision=live['id'],active_status=live['status'],active_language=live.get('language')))
        else:
            episodes.append(ready or live or runs[0])
    return episodes

def store_defaults():
    path=DATA/'store-settings.json'
    return read(path) if path.is_file() else {'app':'the Play Store app','store_url':''}

def store_url(value):
    if not value: return ''
    try:
        parts=urlsplit(value)
        ids=parse_qs(parts.query).get('id',[])
        if (len(value)<=512 and parts.scheme=='https' and parts.netloc=='play.google.com'
                and parts.path=='/store/apps/details' and len(ids)==1
                and re.fullmatch(r'[a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)+',ids[0])
                and not any(c.isspace() for c in value)):
            return value
    except ValueError:
        pass
    abort(400,description='Use a Google Play app listing URL with a package ID.')

@app.get('/api/store-settings')
def store_settings():
    return store_defaults()

@app.post('/api/jobs')
def create():
    def clean(name,limit,default=''):
        value=request.form.get(name,'').strip() or default
        if len(value)>limit or any(ord(c)<32 and c not in '\r\n\t' for c in value):
            abort(400)
        return value
    topic=clean('topic',4000).replace('\r\n','\n').replace('\r','\n')
    if not topic: abort(400)
    requested=long_output_request_seconds(topic)
    # New productions are voice-over ready. Keep old voice metadata only to
    # interpret earlier runs; new requests never invoke a TTS provider.
    silent=True
    requested_voice=clean('voice',20)
    language=clean('language',20,'hinglish' if requested_voice in ('rohit','indic','male','omega') else 'english')
    if language not in ('english','hinglish'): abort(400)
    default_voice='eric'
    if language=='hinglish':
        default_voice='rohit' if parler_status()['status']=='ready' else 'indic'
    voice=requested_voice or default_voice
    if (language,voice) not in (('english','eric'),('hinglish','indic'),('hinglish','male'),('hinglish','omega'),('hinglish','rohit')): abort(400)
    if not silent and voice=='indic' and voice_status()['status']!='ready': abort(409)
    if not silent and voice=='rohit' and parler_status()['status']!='ready': abort(409)
    if not silent and voice in ('male','omega'):
        name='hm_psi.bin' if voice=='male' else 'hm_omega.bin'
        if not (ROOT/'models/mixed'/name).is_file(): abort(409)
    packet=dict(topic=topic,language=language,voice=voice,audience=clean('audience',140,'Infer from topic'),goal=clean('goal',500),
        series=clean('series',32),
        lane=clean('lane',30,'Auto'),app=clean('app',40,store_defaults()['app']),
        offer=clean('offer',180,'curated learning, practical AI projects and interview preparation'),
        sources=clean('sources',12000),references=clean('references',2000),target_seconds=50,
        answers={},documents=[],assumptions=[],version=1,silent=silent)
    if requested and requested>=60:
        packet['long_output_seconds']=requested
        packet['scope_notice']='This brief asks for a longer video. Studio will make one complete short episode and show a series plan.'
    if packet['lane'] not in ['Auto','Build','Get Hired','Level Up']: abort(400)
    packet.update(app_rename_confirmed=bool(store_defaults().get('app_rename_confirmed') and packet['app']==store_defaults()['app'] and request.form.get('store_url',store_defaults()['store_url']).strip()==store_defaults()['store_url']),store_url=store_url(request.form.get('store_url',store_defaults()['store_url']).strip()),discovery=True)
    visual=clean('visual',16)
    if visual not in ('','editorial','reel'): abort(400)
    if visual:
        packet['visual']=visual
        packet['presenter']='mixed'
    production=clean('voice_production',16)
    if production and not silent:
        if production!='master' or voice not in ('rohit','indic'): abort(400)
        dictionary={}
        for line in clean('pronunciation',1200).splitlines():
            if not line.strip(): continue
            term,sep,spoken=line.partition('=')
            term,spoken=term.strip(),spoken.strip()
            if not sep or not term or not spoken or len(term)>60 or len(spoken)>90 or not re.fullmatch(r'[\u0900-\u097f .,!?"\-]+',spoken): abort(400)
            dictionary[term]=spoken
        profile=clean('voice_profile',20,'balanced')
        if profile not in ('balanced','gentle','deess'): abort(400)
        packet['voice_production']={'profile':{'compress':profile!='gentle','deess':profile=='deess'},'dictionary':dictionary}
    for file in request.files.getlist('files'):
        if not file.filename: continue
        if len(packet['documents'])>=4 or Path(file.filename).suffix.lower() not in ('.txt','.md'): abort(400)
        raw=file.read(48001)
        if len(raw)>48000 or b'\0' in raw: abort(400)
        try: body=raw.decode('utf-8')
        except UnicodeDecodeError: abort(400)
        packet['documents'].append({'id':str(len(packet['documents'])+1),'name':Path(file.filename).name,'text':body})
    with locked():
        if sum(read(p/'state.json')['status'] in ('queued','running') for p in jobs())>=QUEUE_LIMIT: abort(429)
        id=secrets.token_hex(16)
        path=RUNS/id
        create_run_dir(path)
        packet['run_id']=id
        write(path/'packet.json',packet)
        info=dict(id=id,topic=topic,language=language,voice='your voice',created=time.time(),updated=time.time(),status='queued',stage='intake',message='Waiting for the studio',history=[],questions=[],assumptions=[],silent=silent)
        if packet.get('scope_notice'):info['scope_notice']=packet['scope_notice']
        if visual: info['visual']=visual
        write(path/'state.json',info)
        if request.form.get('remember_store')=='on':
            write(DATA/'store-settings.json',{k:packet[k] for k in ('app','store_url','app_rename_confirmed')})
    return info,201

def recording_source(p,info):
    """Older visual-only revisions may have retained the mix but no raw takes."""
    seen=set()
    while p.name not in seen:
        seen.add(p.name)
        if (p/'beat0.wav').is_file(): return p
        parent=info.get('source','')
        if not re.fullmatch('[a-f0-9]{32}',parent) or not (RUNS/parent/'state.json').is_file(): break
        p=RUNS/parent
        info=read(p/'state.json')
    return None

def queue_revision(p,info,opening=False,notes='',audio_review=None,remake=False,recheck=False,automatic=False):
    """Create a revision while the caller holds the job lock."""
    id=p.name
    link='remake' if remake else 'revision'
    if info.get(link) and (RUNS/info[link]/'state.json').is_file():
        previous=read(RUNS/info[link]/'state.json')
        retry_blocked_voice=(audio_review is not None and previous['status']=='quality_blocked' and
            (RUNS/info[link]/'draft.json').is_file() and read(RUNS/info[link]/'draft.json').get('audio_retry'))
        retry_blocked_opening=(opening and previous['status']=='quality_blocked' and
            (RUNS/info[link]/'draft.json').is_file() and
            'opening' in read(RUNS/info[link]/'draft.json') and
            not (RUNS/info[link]/'cut1.mp4').is_file())
        if previous['status']!='failed' and not retry_blocked_voice and not retry_blocked_opening: return previous
    if automatic and not automatic_budget_available(info):
        info.update(status='quality_blocked',stage='review',
                    message='Automatic repair budget reached. The last checked cut remains a draft.')
        write(p/'state.json',info)
        return info,200
    if audio_review is None and sum(read(job/'state.json')['status'] in ('queued','running') for job in jobs())>=QUEUE_LIMIT: abort(429)
    packet=read(p/'packet.json')
    story=read(p/'story.json')
    if remake and story['voice'] in ('male','omega'):
        story['voice']='rohit'
    report={} if recheck or audio_review is not None else read(p/'comparison.json' if (p/'comparison.json').exists() else p/'review.json')
    visual_retry=audio_review is None and not opening and (p/'review-verification.json').is_file()
    if audio_review is not None:
        report=audio_review
    if visual_retry:
        report=read(p/'review-verification.json')
    new_id=secrets.token_hex(16)
    path=RUNS/new_id
    create_run_dir(path)
    try:
        packet.update(run_id=new_id,voice=story['voice'],assumptions=[],asked={})
        if opening:
            # The newest opening direction supersedes editorial notes inherited
            # from an earlier cut. Keeping both can make the agents reject the
            # exact new title in favor of a previously approved broad title.
            packet['review_notes']=notes
        write(path/'packet.json',packet)
        draft={'story':story,'review':report,'speech':read(p/'speech-check.json')}
        if recheck:draft['recheck']=True
        if opening:
            draft['opening']=notes
        if remake:
            draft['remake']=True
            if (p/'board1.png').is_file():
                shutil.copy(p/'board1.png',path/'previous-board.png')
        if audio_review is not None:
            draft['audio_retry']=True
            if not (p/'plan.json').exists() and (p/'draft.json').exists():
                prior=read(p/'draft.json')
                if prior.get('audio_retry'):
                    draft['pickup_scenes']=prior.get('pickup_scenes',prior['story']['beats'])
        if visual_retry:
            draft['visual_retry']=True
            for name in ('speech-pass.json','speech-check.json','audio.json','narration.wav','narration.mp3','mix.wav','mix-check.json','timing.json','subtitles.srt','storyboard.json','story.json','voice.json'):
                if (p/name).is_file(): shutil.copy(p/name,path/name)
        write(path/'draft.json',draft)
        for name in ('research.json','audio-direction.json','critic-measured.json'):
            if (opening or audio_review is not None) and name=='critic-measured.json': continue
            if (p/name).is_file(): shutil.copy(p/name,path/name)
        segments=draft['speech'].get('segments',[])
        recording=recording_source(p,info) if audio_review is not None else p
        for n in range(len(story['beats'])):
            for ext in ('wav','parler','indic','recognition','json','source'):
                if recording is None: break
                file=recording/f'beat{n}.{ext}'
                if file.is_file(): shutil.copy(file,path/file.name)
            # Older jobs have a complete recognition report but no per-line cache.
            cache=path/f'beat{n}.recognition'
            wav=path/f'beat{n}.wav'
            if not cache.exists() and wav.exists() and n<len(segments) and draft['speech'].get('verified'):
                write(cache,dict(audio=hashlib.sha256(wav.read_bytes()).hexdigest(),segment=segments[n]))
        now=time.time()
        result=dict(id=new_id,topic=packet['topic'],title=story['title'],voice=packet['voice'],
                    language=packet['language'],created=now,updated=now,status='queued',stage='writer' if opening else 'audio',
                    message='Queued to rewrite the opening' if opening else 'Queued to improve the draft',history=[],questions=[],assumptions=[],source=id)
        if automatic:
            result.update(auto_repair_count=info.get('auto_repair_count',0)+1,
                          episode_processing_used=processing_used(info))
        if info.get('visual'):result['visual']=info['visual']
        if info.get('focus_rank') in (1,2): result['focus_rank']=info['focus_rank']
        write(path/'state.json',result)
        finalize_run_owner(path)
        info[link]=new_id
        if audio_review is not None:
            if info['status'] in ('approved','needs_visual_review'):
                info['message']='A new recording is queued. This reviewed cut remains available.'
            else:
                info.update(status='quality_blocked',message='A new recording is queued for the disputed line.')
        write(p/'state.json',info)
        return result,201
    except Exception:
        shutil.rmtree(path)
        raise

def can_resume_narration(p,info):
    """A rejected spoken payoff can be repaired without discarding accepted work."""
    if info.get('payoff_retry',0)>=2 or info.get('stage') not in ('narration','critic'):
        return False
    required=('story.json','research.json','audio-direction.json','narration-review.json')
    return (all((p/name).is_file() for name in required) and
            not (p/'draft.json').exists() and not (p/'cut1.mp4').exists() and
            read(p/'narration-review.json').get('approved') is False)

def can_resume_duration(p,info):
    """A measured duration miss can reuse the researched, accepted story."""
    required=('story.json','research.json','audio-direction.json','audio.json','speech-check.json')
    return (info.get('duration_retry',0)<2 and info.get('stage')=='critic' and
            all((p/name).is_file() for name in required) and
            read(p/'speech-check.json').get('verified') is True and
            not (p/'draft.json').exists() and not (p/'cut1.mp4').exists() and
            duration_repair_context(p,info) is not None)

def can_resume_production(p,info):
    """Keep checked speech when a later scene-planning agent needs a retry."""
    required=('story.json','research.json','audio-direction.json','audio.json','speech-check.json')
    return (info.get('production_retry',0)<2 and info.get('stage') in ('director','artist','editor','render') and
            all((p/name).is_file() for name in required) and
            read(p/'speech-check.json').get('verified') is True and
            not (p/'draft.json').exists() and not (p/'cut1.mp4').exists())

def requested_duration_window(brief):
    """Read an explicit seconds range without treating topic numbers as timing."""
    for match in re.finditer(r'(?<!\d)(\d{1,2})\s*(?:[-–—]|to)\s*(\d{1,2})\s*(?:seconds?|secs?)\b',brief,re.I):
        low,high=map(int,match.groups())
        if 10<=low<=high<=75:return low,high
    return None

def long_output_request_seconds(brief):
    """Catch explicit long output requests, not time spans inside source material."""
    amount=r'(\d+(?:\.\d+)?)\s*[- ]?\s*(hours?|hrs?|minutes?|mins?)'
    action=r'\b(?:make|create|generate|produce|render|give me|want|need|build)\b[^\n.!?]{0,55}?'
    patterns=(action+amount+r'\s*(?:of\s+)?(?:long\s+)?(?:video|film|episode)\b',
              action+r'(?:video|film|episode)\b(?:\s+(?:of|lasting|for))?\s+'+amount+r'\s*(?:long)?\b')
    for pattern in patterns:
        found=re.search(pattern,brief,re.I)
        if found:
            number,unit=found.groups()
            return float(number)*(3600 if unit.lower().startswith(('hour','hr')) else 60)
    return None

def duration_repair_context(p,info):
    """Resume an older duration-blocked run from its verified recording."""
    if (p/'critic-measured.json').exists():return None
    if not all((p/name).is_file() for name in ('packet.json','story.json','audio.json','storyboard.json')):return None
    packet=read(p/'packet.json')
    window=requested_duration_window(packet.get('topic',''))
    if not window:return None
    board=read(p/'storyboard.json')
    if not board:return None
    measured=read(p/'audio.json').get('duration')
    if not isinstance(measured,(int,float)) or measured<=0:return None
    closing=board[-1]['end_frame']-board[-1]['start_frame']
    estimate=measured+(max(0,150-closing)/30 if packet.get('visual')=='reel' and packet.get('discovery') else 0)
    if window[0]-.1<=estimate<=window[1]+.1:return None
    return {'mode':'review_measured','measured':estimate,'preferred_window':list(window)}

def restart_script(p,info,error):
    """Return a rejected pre-render script to the writer with the actual feedback."""
    if can_resume_production(p,info):
        info.update(production_retry=info.get('production_retry',0)+1,stage='director',status='queued',
                    message='Resuming scene direction from the verified recording',updated=time.time())
        write(p/'production-retry.json',{'feedback':error[:800]})
        write(p/'state.json',info)
        return
    if can_resume_duration(p,info):
        repair=duration_repair_context(p,info)
        info.pop('duration_repair',None)
        info.update(duration_retry=info.get('duration_retry',0)+1,stage='critic',status='queued',
                    message='Reviewing the complete story at its measured pace',updated=time.time())
        write(p/'duration-retry.json',repair)
        write(p/'state.json',info)
        return
    if can_resume_narration(p,info):
        info.update(payoff_retry=info.get('payoff_retry',0)+1,stage='narration',status='queued',
                    message='Repairing the spoken payoff from review feedback',updated=time.time())
        write(p/'narration-retry.json',{'feedback':error[:800]})
        write(p/'state.json',info)
        return
    info.update(script_retry=info.get('script_retry',0)+1,script_error=error[:800],
                stage='writer',status='queued',message='Revising the script from review feedback',updated=time.time())
    info.pop('working_title',None)
    info.pop('title',None)
    for name in ('speech-pass.json','story.json','narration-review.json','audio.json','speech-check.json'):
        (p/name).unlink(missing_ok=True)
    if info.get('silent') and not any((p/f'cut{number}.mp4').exists() for number in (1,2,3)):
        for name in ('storyboard.json','visual-overrides.json','plan.json','plan-repaired.json',
                     'visual-ready.json','silent-feedback-applied.json','visual-adapter-error.json'):
            (p/name).unlink(missing_ok=True)
    write(p/'state.json',info)

def queue_remake(p,info,notes,automatic=False,language=None):
    id=p.name
    if info.get('remake') and (RUNS/info['remake']/'state.json').is_file():
        previous=read(RUNS/info['remake']/'state.json')
        if previous['status']!='failed': return previous
    if automatic and not automatic_budget_available(info):
        info.update(status='quality_blocked',message='Automatic repair budget reached. The original brief and last checked cut remain available.')
        write(p/'state.json',info)
        return info,200
    # A story-level remake starts from the original brief and preserves the prior cut.
    replacing=info['status']=='queued'
    if not replacing and sum(read(job/'state.json')['status'] in ('queued','running') for job in jobs())>=QUEUE_LIMIT: abort(429)
    packet=read(p/'packet.json')
    # A new story must use the current configured invitation. The inherited
    # field is only meaningful for pickups of an already recorded story.
    packet.pop('_existing_closing',None)
    if not packet.get('discovery'):
        packet.update(store_defaults(),discovery=True)
    if language=='english':
        packet.update(language='english',voice='eric')
        packet.pop('voice_production',None)
    new_id=secrets.token_hex(16)
    target=RUNS/new_id
    create_run_dir(target)
    try:
        packet.update(run_id=new_id,asked={},assumptions=[],review_notes=notes)
        write(target/'packet.json',packet)
        result=dict(id=new_id,topic=info['topic'],language=packet['language'],voice='your voice' if packet.get('silent') else packet['voice'],
                    created=time.time(),updated=time.time(),status='queued',stage='intake',
                    message='Reworking the original brief',history=[],questions=[],assumptions=[],
                    source=id,visual=info['visual'],silent=packet.get('silent',False))
        if automatic:
            result.update(automatic_remake=True,message='Reworking the opening from the review',
                          auto_repair_count=info.get('auto_repair_count',0)+1,
                          episode_processing_used=processing_used(info))
        if info.get('focus_rank') in (1,2): result['focus_rank']=info['focus_rank']
        write(target/'state.json',result)
        finalize_run_owner(target)
        info['remake']=new_id
        if replacing:
            info.update(status='superseded',message='Replaced by a new version of this brief.')
        if automatic:
            info['message']='Studio is reworking the original brief after review.'
        write(p/'state.json',info)
        return result,201
    except Exception:
        shutil.rmtree(target)
        raise

def queue_visual(p,info,mode,overrides,repair=False,presenter=None,restage=False,notes='',refresh_theme=False,refresh_mascot=False,opening_plate=False,production_version=None,operator_requested=False):
    # The caller holds the job lock. A repair retains the original cut and soundtrack.
    id=p.name
    if (repair or notes or refresh_theme or refresh_mascot or opening_plate or production_version) and info.get('revision') and (RUNS/info['revision']/'state.json').is_file():
        previous=read(RUNS/info['revision']/'state.json')
        if previous['status']!='failed' and (not production_version or previous.get('production_version')==production_version):
            if operator_requested and previous['status']=='queued' and previous.get('episode_processing_used',0)>0:
                previous.update(episode_processing_used=0,auto_repair_count=0,updated=time.time())
                write(RUNS/previous['id']/'state.json',previous)
            return previous
    if repair:
        if not (p/'plan.json').is_file(): abort(409)
        silent_repair=bool(info.get('silent') and not (p/'mix.wav').is_file())
        if silent_repair:
            review_file=next((p/f'visual-review{version}.json' for version in (3,2,1)
                              if (p/f'visual-review{version}.json').is_file()),None)
            if review_file is None: abort(409)
            report=read(review_file)
        else:
            if not (p/'mix.wav').is_file() or not (p/'review.json').is_file(): abort(409)
            report=read(p/('comparison.json' if (p/'comparison.json').is_file() else 'review.json'))
        if not silent_repair and (p/'comparison.json').is_file() and not report.get('visual_regressions'):
            before=read(p/'review.json')
            prior={(d.get('beat'),d.get('quote')) for d in before.get('spoken_defects',[])
                   if isinstance(d,dict)}
            regressed=sorted({d['beat'] for d in report.get('spoken_defects',[])
                if isinstance(d,dict) and type(d.get('beat')) is int and
                   (d['beat'],d.get('quote')) not in prior})
            if regressed:report=dict(report,visual_regressions=regressed)
        if not (report.get('findings') or report.get('soundtrack',{}).get('silences')): abort(409)
        if not silent_repair and (not (p/'speech-check.json').is_file() or
                                  not read(p/'speech-check.json').get('verified')): abort(409)
        if silent_repair and mode=='reel' and (DATA/'visual-policy.json').is_file():
            policy=read(DATA/'visual-policy.json')
            current=read(p/'plan.json')
            if policy.get('productionVersion')==2 and current.get('productionVersion')!=2:
                production_version=2
            if policy.get('openingPlate') is True and not (current.get('scenes') or [{}])[0].get('openingPlate'):
                opening_plate=True
            if policy.get('mascot') in ('rive','blender') and current.get('mascot')!=policy['mascot']:
                refresh_mascot=True
            if (policy.get('reelStyle')=='editorial' and current.get('reelStyle')!='editorial' or
                    policy.get('depthStyle') is True and current.get('depthStyle') is not True):
                refresh_theme=True
    if sum(read(job/'state.json')['status'] in ('queued','running') for job in jobs())>=QUEUE_LIMIT: abort(429)
    new_id=secrets.token_hex(16)
    target=RUNS/new_id
    create_run_dir(target)
    try:
        for name in ('story.json','storyboard.json','mix.wav','master.wav','speech-check.json','timing.json','narration-review.json','research.json','plan.json','narration.mp3','voice-production.json','voice.json'):
            if (p/name).is_file(): shutil.copyfile(p/name,target/name)
        if (p/'voice-production.json').is_file():
            for item in read(p/'voice-production.json')['sections']:
                name=f"beat{item['index']}.wav"
                shutil.copyfile(p/name,target/name)
        if info['status']=='quality_blocked' and (p/'comparison.json').is_file() and (p/'plan-repaired.json').is_file():
            shutil.copyfile(p/'plan-repaired.json',target/'plan.json')
            shutil.copyfile(p/'comparison.json',target/'visual-feedback.json')
            if repair and report.get('visual_regressions'):
                current=read(target/'plan.json')
                original=read(p/'plan.json')
                for index in report['visual_regressions']:
                    if len(current['scenes'])==len(original['scenes']) and 0<=index<len(current['scenes']):
                        current['scenes'][index]=original['scenes'][index]
                write(target/'plan.json',current)
        if repair:
            write(target/'visual-feedback.json',report)
            if report.get('soundtrack',{}).get('silences'):
                for name in ('narration.wav','audio.json'):
                    if (p/name).is_file(): shutil.copyfile(p/name,target/name)
        if notes:
            write(target/'visual-feedback.json',{'findings':[{'evidence':notes}]})
            if (p/'contact.jpg').is_file(): shutil.copyfile(p/'contact.jpg',target/'contact.jpg')
        packet=dict(read(p/'packet.json'),run_id=new_id,visual=mode)
        if production_version==2: packet['production_version']=2
        if opening_plate: packet['opening_plate']=True
        if refresh_theme: packet['refresh_theme']=new_id
        if refresh_mascot: packet['refresh_mascot']=new_id
        if presenter: packet['presenter']=presenter
        write(target/'packet.json',packet)
        write(target/'visual-overrides.json',overrides)
        result=dict(id=new_id,topic=info['topic'],language=info['language'],voice=info['voice'],created=time.time(),updated=time.time(),status='queued',stage='artist',message='Preparing your visual plan',history=[],questions=[],assumptions=[],source=id,visual=mode,silent=packet.get('silent',False))
        if production_version==2:
            result.update(production_version=2,message='Preparing Studio v2 presentation')
        if presenter:
            result.update(presenter_update=True,message='Adding Bit to the demonstrations')
        if refresh_mascot:
            result.update(presenter_update=True,message='Rendering with the current Bit character')
        if restage:
            result.update(restage=True,message='Directing the demonstration from the recorded dialogue')
        if repair:
            result.update(automatic_repair=True,repair_depth=info.get('repair_depth',0)+1,
                          auto_repair_count=0 if operator_requested else info.get('auto_repair_count',0)+1,
                          episode_processing_used=0 if operator_requested else processing_used(info),
                          message='Fixing the scenes flagged in review')
        if notes:
            result.update(presenter_update=True,message='Refining the visuals from viewer feedback')
        if opening_plate:
            result.update(presenter_update=True,message='Composing the title-only opening')
        if info.get('focus_rank') in (1,2): result['focus_rank']=info['focus_rank']
        write(target/'state.json',result)
        finalize_run_owner(target)
        if repair:
            info.update(revision=new_id,message='Studio is correcting the flagged scenes. The draft is available to watch and download.')
        else:
            info.update(revision=new_id)
        write(p/'state.json',info)
        return result,201
    except Exception:
        shutil.rmtree(target)
        raise

def queue_silent(p,info):
    """Reuse an approved picture and script without starting any voice service."""
    if not (p/'story.json').is_file() or not (p/'plan.json').is_file(): abort(409)
    if sum(read(job/'state.json')['status'] in ('queued','running') for job in jobs())>=QUEUE_LIMIT: abort(429)
    cut=next((name for name in (f"cut{info.get('winner',1)}.mp4",'cut2.mp4','cut1.mp4') if (p/name).is_file()),None)
    new_id=secrets.token_hex(16)
    target=RUNS/new_id
    create_run_dir(target)
    try:
        for name in ('story.json','plan.json','storyboard.json','timing.json','subtitles.srt','contact.jpg','opening.jpg'):
            if (p/name).is_file(): shutil.copyfile(p/name,target/name)
        packet=dict(read(p/'packet.json'),run_id=new_id,silent=True)
        packet.pop('voice_production',None)
        write(target/'packet.json',packet)
        write(target/'silent-export.json',{'source':p.name,'cut':cut})
        result=dict(id=new_id,topic=info['topic'],language=info['language'],voice='your voice',
            created=time.time(),updated=time.time(),status='queued',stage='render',
            message='Preparing a slower silent video for your narration',history=[],questions=[],
            assumptions=[],source=p.name,visual=info.get('visual','reel'),silent=True)
        write(target/'state.json',result)
        finalize_run_owner(target)
        info['revision']=new_id
        write(p/'state.json',info)
        return result,201
    except Exception:
        shutil.rmtree(target)
        raise

@app.post('/api/jobs/<id>/<action>')
def action(id,action):
    p=runpath(id)
    with locked():
        info=read(p/'state.json')
        if action=='silent':
            return queue_silent(p,info)
        if action=='priority':
            if info['status']!='queued': abort(409)
            body=request.get_json(silent=True) or {}
            rank=body.get('rank',1) if isinstance(body,dict) else None
            if type(rank) is not int or rank not in (0,1,2): abort(400)
            if rank: info['focus_rank']=rank
            else: info.pop('focus_rank',None)
            write(p/'state.json',info)
            return info
        if action=='recheck' and info.get('visual') and info['status']=='quality_blocked':
            if not all((p/name).is_file() for name in ('story.json','speech-check.json','research.json','narration-review.json')):abort(409)
            if read(p/'speech-check.json').get('verified') is not False or not read(p/'narration-review.json').get('approved'):abort(409)
            return queue_revision(p,info,recheck=True)
        if action=='pickup' and info.get('visual') and info['status'] in ('approved','needs_visual_review','quality_blocked','failed'):
            body=request.get_json(silent=True)
            if not isinstance(body,dict): abort(400)
            index=body.get('beat')
            notes=body.get('notes')
            if type(index) is not int or not isinstance(notes,str) or not 0<len(notes.strip())<=600:abort(400)
            if not all((p/name).is_file() for name in ('story.json','speech-check.json','research.json')):abort(409)
            if not 0<=index<len(read(p/'story.json')['beats']):abort(400)
            speech=read(p/'speech-check.json')
            if info['status'] in ('quality_blocked','failed'):
                rejected=speech.get('verified') is False or (
                    (p/'critic-measured.json').is_file() and read(p/'critic-measured.json').get('approved') is False)
                recording=recording_source(p,info)
                if ((not rejected and speech.get('verified') is not True)
                        or not (p/'narration-review.json').is_file()
                        or not read(p/'narration-review.json').get('approved')
                        or recording is None or not (recording/f'beat{index}.wav').is_file()):
                    abort(409)
            elif not speech.get('verified') or not (p/'review.json').is_file():abort(409)
            if sum(read(job/'state.json')['status'] in ('queued','running') for job in jobs())>=QUEUE_LIMIT:abort(429)
            return queue_revision(p,info,audio_review={'approved':False,'defects':[dict(beat=index,evidence=notes.strip(),
                repair='Correct the documented error in this line and record it again. Preserve the supported lesson, voice and all other lines.')]})
        if action=='improve' and info.get('visual') and info['status']=='quality_blocked':
            return queue_visual(p,info,info['visual'],{},repair=True,operator_requested=True)
        if action=='visual':
            if info['status'] not in TERMINAL or not (p/'storyboard.json').is_file() or not (p/'mix.wav').is_file(): abort(409)
            body=request.get_json(silent=True) or {}
            overrides=body.get('environments',{}) if isinstance(body,dict) else None
            mode=body.get('format',info.get('visual','editorial')) if isinstance(body,dict) else None
            if mode not in ('editorial','reel'): abort(400)
            if not isinstance(overrides,dict) or any(not index.isdigit() or int(index)>=len(read(p/'storyboard.json')) or value not in ('studio','stage','lab','workspace') for index,value in overrides.items()): abort(400)
            presenter=body.get('presenter')
            if presenter not in (None,'mixed'): abort(400)
            restage=body.get('restage',False)
            if type(restage)!=bool or restage and (overrides or not (p/'plan.json').is_file()): abort(400)
            notes=body.get('notes','')
            if not isinstance(notes,str) or len(notes)>1200: abort(400)
            refresh_theme=body.get('refresh_theme',False)
            refresh_mascot=body.get('refresh_mascot',False)
            production_version=body.get('production_version')
            if production_version is not None and (type(production_version)!=int or production_version!=2 or mode!='reel'): abort(400)
            if production_version is not None and (info['status'] not in ('approved','needs_visual_review','quality_blocked') or
                    not (p/'plan.json').is_file() or not (p/'speech-check.json').is_file() or
                    not read(p/'speech-check.json').get('verified')): abort(409)
            opening_plate=body.get('opening_plate',False)
            if type(opening_plate)!=bool or opening_plate and (mode!='reel' or notes.strip() or restage or presenter or overrides or refresh_theme or refresh_mascot): abort(400)
            if opening_plate and (info['status'] not in ('approved','needs_visual_review') or
                    not (p/'plan.json').is_file() or not (p/'speech-check.json').is_file() or
                    not read(p/'speech-check.json').get('verified')): abort(409)
            if type(refresh_theme) is not bool or refresh_theme and (
                mode!='reel' or mode!=info.get('visual') or info['status'] not in ('approved','needs_visual_review')
                or overrides or restage or presenter or not (p/'plan.json').is_file()
                or not (p/'speech-check.json').is_file() or not read(p/'speech-check.json').get('verified')):
                abort(409)
            if type(refresh_mascot) is not bool or refresh_mascot and (
                mode!='reel' or mode!=info.get('visual') or info['status'] not in ('approved','needs_visual_review')
                or overrides or restage or presenter or not (p/'plan.json').is_file()
                or not (p/'speech-check.json').is_file() or not read(p/'speech-check.json').get('verified')):
                abort(409)
            if notes.strip() and (info['status'] not in ('approved','needs_visual_review') or mode!=info.get('visual') or
                    restage or presenter or overrides or not (p/'plan.json').is_file() or
                    not (p/'speech-check.json').is_file() or not read(p/'speech-check.json').get('verified')): abort(409)
            return queue_visual(p,info,mode,overrides,presenter=presenter,restage=restage,notes=notes.strip(),refresh_theme=refresh_theme,refresh_mascot=refresh_mascot,opening_plate=opening_plate,production_version=production_version)
        if action=='delete' and info['status']!='running':
            shutil.rmtree(p)
            return {'deleted':True}
        if action=='polish' and info['status']=='needs_visual_review' and info.get('winner')==1 and not (p/'cut2.mp4').exists():
            notes=request.get_json(silent=True)
            if not isinstance(notes,dict) or not isinstance(notes.get('notes'),str) or not 0<len(notes['notes'])<=2000: abort(400)
            write(p/'polish.json',notes)
            info.update(status='queued',stage='editor',message='Preparing a second cut from the review',updated=time.time())
            write(p/'state.json',info)
            return info
        if action=='remake' and info.get('visual') and info['status'] in TERMINAL|{'queued'}:
            body=request.get_json(silent=True) or {}
            notes=body.get('notes','') if isinstance(body,dict) else None
            if not isinstance(notes,str) or len(notes)>1200: abort(400)
            language=body.get('language')
            if language not in (None,'english') or (info['status']=='queued' and not language): abort(400)
            return queue_remake(p,info,notes,language=language)
        if action=='remake' and info['status'] in ('needs_visual_review','approved') and (p/'review.json').is_file():
            return queue_revision(p,info,True,'Open on the surprising result. Keep effective scenes and preserve any explicitly requested title.',remake=True)
        opening=action=='opening' and info['status'] in ('needs_visual_review','approved')
        if (opening or action=='improve' and info['status']=='quality_blocked') and (p/'review.json').is_file():
            if not opening and (p/'visual-overrides.json').is_file() and not (p/'cut2.mp4').exists():
                info.pop('production_started',None)
                info.update(status='queued',stage='editor',message='Repairing the visual plan',updated=time.time())
                write(p/'state.json',info)
                return info
            notes=''
            if opening:
                body=request.get_json(silent=True)
                if not isinstance(body,dict) or not isinstance(body.get('notes',''),str) or len(body.get('notes',''))>500: abort(400)
                notes=body.get('notes','').strip()
            return queue_revision(p,info,opening,notes)
        if action=='answer' and info['status']=='needs_user_input':
            packet=read(p/'packet.json')
            answers=request.get_json()
            if not isinstance(answers,dict): abort(400)
            for q in info['questions']:
                raw=answers.get(q['question'],'')
                if not isinstance(raw,str): abort(400)
                value=raw.strip()
                if not value or len(value)>1000: abort(400)
                packet['answers'][q['question']]=value
            write(p/'packet.json',packet)
        elif action=='verify' and info['status']=='quality_blocked' and info.get('winner') in (1,2) and (p/'comparison.json').is_file():
            info.update(verify_selected=True,stage='review')
        elif action=='retry' and (info['status']=='failed' or
                                 info['status']=='quality_blocked' and (not (p/'review.json').exists() or (p/'polish.json').exists())):
            info.pop('production_started',None)
            if (p/'visual-feedback.json').is_file() and not (p/'visual-ready.json').is_file():
                info['visual_retry_id']=info.get('visual_retry_id',0)+1
            if ((info['status']=='quality_blocked' and info['stage'] in ('writer','feed','critic','narration','audio')) or
                    can_resume_production(p,info)) and not (p/'draft.json').exists() and not (p/'cut1.mp4').exists():
                restart_script(p,info,info['message'])
                return info
        elif action=='approve' and info['status']=='needs_visual_review':
            info.update(status='approved',message='Approved by operator after playback')
            write(p/'state.json',info)
            return info
        else: abort(409)
        info.update(status='queued',questions=[],message='Queued to resume',updated=time.time())
        write(p/'state.json',info)
        return info

def render_message(path,info):
    if info.get('status')!='running' or info.get('stage')!='render' or not info.get('visual'):
        return info['message']
    revision=path/'visual-revision'
    progress=(revision if revision.is_dir() else path)/'render-progress.json'
    if not progress.is_file(): return info['message']
    frame=read(progress)
    label='Cut 2' if revision.is_dir() else frame['mode'].title()
    return f"{label} · {frame['renderedFrames']} of {frame['total']} frames"

@app.get('/api/jobs/<id>')
def detail(id):
    p=runpath(id)
    info=visible_job(p)
    if info.get('revision'):
        # Follow the complete linked version chain for a stable episode URL.
        child=info
        seen={id}
        for _ in range(32):
            if not child.get('revision'): break
            if child['revision'] in seen: break
            path=RUNS/child['revision']/'state.json'
            if not path.is_file(): break
            seen.add(child['revision'])
            child=read(path)
            info['latest_revision']=child['id']
            info['revision_status']=child['status']
        if child is not info and child['status'] in ('queued','running'):
            info['revision_message']='Automatic repair · '+render_message(path.parent,child)
    revision=p/'revision-3'
    if (revision/'state.json').is_file():
        latest_revision=read(revision/'state.json')
        if latest_revision['status']=='running':
            info['revision_message']='Cut 3 · '+latest_revision['message']
    info['message']=render_message(p,info)
    if info.get('remake'):
        successor=RUNS/info['remake']/'state.json'
        if successor.is_file():
            remake_state=read(successor)
            if remake_state.get('status')=='failed':
                # Do not direct viewers to a failed successor while hiding the
                # working draft's remake action.
                info.pop('remake',None)
                info['message']='The automatic remake could not finish. The checked draft remains available. '+remake_state.get('message','')
    if info['status']=='running' and info['stage']=='audio' and info.get('voice') in ('rohit','indic') and (p/'lines.json').exists():
        lines=read(p/'lines.json')
        name,suffix=('Rohit','parler') if info['voice']=='rohit' else ('IndicF5','indic')
        completed=sum((p/f'beat{i}.{suffix}').is_file() and (p/f'beat{i}.wav').is_file() for i in range(len(lines)))
        info['message']=f'{name} · {completed} of {len(lines)} lines recorded' if completed<len(lines) else 'Checking speech and timing'
    for label,name in [('story','story.json'),('research','research-repair.json' if (p/'research-repair.json').exists() else 'research.json'),('plan','audience.json'),('review','review.json'),('comparison','comparison.json'),('checks','checks1.json'),('speech','speech-check.json'),('editor','editor.json')]:
        if (p/name).exists(): info[label]=read(p/name)
    if info.get('silent'):
        for version in (3,2,1):
            review=p/f'visual-review{version}.json'
            if review.is_file():
                info['visual_review']=read(review)
                break
    if info.get('winner')==2 and (p/'checks2.json').is_file():
        info['checks']=read(p/'checks2.json')
    for label,name in [('spoken_answer','narration-review.json'),('listening','listening-review.json')]:
        if (p/name).is_file(): info[label]=read(p/name)
    if (p/'review-verification.json').is_file():
        info['verification']=read(p/'review-verification.json')
    if (p/'rejected-repair.json').is_file():
        info['rejected_repair']=read(p/'rejected-repair.json')
    if (p/'plan.json').is_file():
        selected=p/'plan-repaired.json' if info.get('winner')==2 and (p/'plan-repaired.json').is_file() else p/'plan.json'
        info['visual_plan']=read(selected)
    if (p/'voice-production.json').is_file():
        info['voice_production']=read(p/'voice-production.json')
    revisions=[p/(name+'.json') for name in ('editor-board','editor-repair','editor-final','editor-recheck')]
    latest=max((path for path in revisions if path.is_file()),key=lambda path:path.stat().st_mtime_ns,default=None)
    if latest:
        info['latest_editor']=read(latest)
    names=['cut1.mp4','cut2.mp4','narration.mp3','board1.png','board2.png','performance.mp4','character.png','subtitles.srt','storyboard.json','speech-check.json','checks1.json','checks2.json','review.json','comparison.json','research.json','story.json','voice.json','job.log','timing.json','audio.json','audio-direction.json','both.zip','frame-manifest1.json','frame-manifest2.json']
    names.extend(('narration-review.json','listening-review.json','listening1.json','listening2.json'))
    names.append('recording-guide.txt')
    names.extend(('plan.json','preview.mp4','contact.jpg','boundaries.jpg','opening.jpg'))
    if info.get('voice_production'):
        names.extend(['master.wav','voice-production.json'])
        names.extend(item['raw'] for item in info['voice_production']['sections'])
    if (p/'checks3.json').exists():
        names.extend(('cut3.mp4','checks3.json','board3.png','review3.json','narration3.mp3','cuts.zip'))
        info['checks']=read(p/'checks3.json')
        if (p/'review3.json').exists():
            info['comparison']=read(p/'review3.json')
        if info.get('winner')==3:
            if (p/'story3.json').is_file(): info['story']=read(p/'story3.json')
            if (p/'speech-check3.json').is_file(): info['speech']=read(p/'speech-check3.json')
            if (revision/'editor-repair.json').is_file(): info['editor']=read(revision/'editor-repair.json')
            info.pop('latest_editor',None)
    if info['status'] in ('running','queued'):
        # Only expose a cut once the encoder has closed it and QA has decoded it.
        for cut in (1,2):
            if not (p/f'checks{cut}.json').exists():
                names.remove(f'cut{cut}.mp4')
        if not (p/'motion.json').exists() or info['stage']=='artist':
            names.remove('performance.mp4')
    info['files']={name: 'media/'+signer().dumps([id,name]) for name in names if (p/name).is_file()}
    return info

@app.get('/media/<token>')
def download(token):
    try: id,name=signer().loads(token,max_age=1800)
    except BadSignature: abort(403)
    p=runpath(id)
    if not (p/name).is_file(): abort(404)
    attachment=request.args.get('download')=='1'
    result=send_file(p/name,conditional=True,as_attachment=attachment,download_name=name)
    if attachment and name in ('cut1.mp4','cut2.mp4','cut3.mp4','both.zip','cuts.zip','narration.mp3','narration3.mp3') and result.status_code in (200,206):
        with locked():
            data=read(p/'state.json')
            if data['status'] in TERMINAL and 'expires' not in data:
                data['expires']=time.time()+86400
                write(p/'state.json',data)
    return result
