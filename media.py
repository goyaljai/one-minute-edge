from pathlib import Path
import hashlib, json, math, re, shutil, subprocess, unicodedata, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent
FONT = str(ROOT / 'static/Roboto-ExtraBold.ttf')
GLYPHS = TTFont(FONT).getBestCmap()
FPS = 30
RATE = 24000
SAMPLES = RATE//FPS
W,H = 720,1280
MINT = '#65ffdc'
GOLD = '#ffad58'
INK = '#081122'
ZONES = {'headline':[40,120,680,310], 'host':[25,324,391,906],
         'diagram':[400,324,680,906], 'captions':[40,938,680,1120]}
TOKEN = re.compile(r'\[[^\]]+\]|\{[^}]+\}|\b(?:TODO|TBD|PLACEHOLDER)\b',re.I)

def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2))

def load(path):
    return json.loads(path.read_text())

def require(condition,message):
    if not condition:
        raise ValueError(message)

def spell_example_numbers(beat):
    """Use the spoken word for a number in an illustrative display."""
    english='zero one two three four five six seven eight nine ten'.split()
    hindi='zero ek do teen chaar paanch chhe saat aath nau das'.split()
    for target,keys in ((beat,('screen','label')),(beat.get('scene',{}),('after_screen','after_label'))):
        for key in keys:
            if key not in target: continue
            for number,(en,hi) in enumerate(zip(english,hindi)):
                if not re.search(r'\b'+str(number)+r'\b',target[key]): continue
                match=re.search(r'\b(?:'+en+'|'+hi+r')\b',beat['text'],re.I)
                if match: target[key]=re.sub(r'\b'+str(number)+r'\b',match.group(),target[key])

def command(*cmd,timeout=180):
    return subprocess.run(cmd,check=True,timeout=timeout,stdout=subprocess.PIPE,stderr=subprocess.PIPE).stdout

def display_numbers(text):
    """Treat grouped thousands and lakhs as single quantities, including on screen."""
    numbers=re.findall(r'\d{1,3}(?:,\d{3})+(?!\d)|\d{1,2}(?:,\d{2})+,\d{3}(?!\d)|\d+',text)
    return {int(n.replace(',','')) for n in numbers}

def claim_numbers(text):
    """Match whole quantities, including English numbers written as words."""
    values=display_numbers(text)
    units='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
    tens='twenty thirty forty fifty sixty seventy eighty ninety'.split()
    words={word:i for i,word in enumerate(units)}
    words.update({word:10*i for i,word in enumerate(tens,2)})
    words.update({'hundred':100,'thousand':1000})
    tokens=re.findall(r'[a-z]+|[^a-z\s-]',text.lower())
    total=part=0
    previous=None
    for pos,token in enumerate(tokens+['.']):
        if token=='and' and previous in ('hundred','thousand') and pos+1<len(tokens) and tokens[pos+1] in words:
            continue
        if token not in words or (previous in units and token not in ('hundred','thousand')) or (previous in tens and token not in units[:10]):
            if previous is not None: values.add(total+part)
            total=part=0
            previous=None
        if token not in words: continue
        if token=='hundred': part=max(part,1)*100
        elif token=='thousand':
            total+=max(part,1)*1000
            part=0
        else: part+=words[token]
        previous=token
    return values

def normalized_english(text,dictionary):
    """Compare spoken forms without treating a changed quantity as a match."""
    for spoken,display in dictionary.items():
        text=re.sub(r'\b'+re.escape(spoken)+r'\b',lambda _:display,text,flags=re.I)
    # Recognition usually omits accents from English loanwords such as résumé.
    text=''.join(char for char in unicodedata.normalize('NFKD',text)
                 if not unicodedata.combining(char))
    # Preserve identifier spelling for the display. Only the spoken comparison
    # splits a lowercase-to-uppercase boundary, as in a camelCase property.
    text=re.sub(r'(?<=[a-z])(?=[A-Z][a-z])',' ',text)
    text=text.lower().replace('’',"'")
    text=re.sub(r"\b([a-z]+)'ll\b",r'\1 will',text)
    text=re.sub(r'(?<=\d)\s*%', ' percent',text)
    text=re.sub(r'\bper cent\b','percent',text)
    text=re.sub(r'\bcheck[ -]out\b','checkout',text)
    text=re.sub(r'\b(back|front)[ -]end\b',r'\1end',text)
    text=re.sub(r'\btoo\b','to',text)
    text=re.sub(r'\b\d{1,3}(?:,\d{3})+\b',lambda m:m.group().replace(',',''),text)
    text=re.sub(r'\b(?:a i|a\.i\.)\b','ai',text)
    text=re.sub(r'\b([a-z_][a-z_0-9]*)\s+dot\s+([a-z_][a-z_0-9]*)\b',r'\1.\2',text)
    text=re.sub(r'\b(?:eye dees|(?:eye|i)[ .-]+(?:d|dee)[ .-]+(?:s|ess))\b','ids',text)
    small='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
    tens='twenty thirty forty fifty sixty seventy eighty ninety'.split()
    words={word:str(i) for i,word in enumerate(small)}
    words.update({word:str(i*10) for i,word in enumerate(tens,2)})
    for i,word in enumerate(tens,2):
        for j,unit in enumerate(small[1:10],1):
            words[word+' '+unit]=str(i*10+j)
    text=re.sub(r'(?<=\w)-(?=\w)',' ',text)
    pattern=r'\b(?:'+'|'.join(sorted(words,key=len,reverse=True))+r')\b'
    text=re.sub(pattern,lambda m:words[m.group()],text)
    text=re.sub(r'\b(\d+) hundred(?: and)?(?: (\d+))?\b',lambda m:str(int(m[1])*100+int(m[2] or 0)),text)
    # Spoken status codes often arrive as individual digits. Restrict joining
    # to code contexts so separate counts, ranges and lists stay separate.
    text=re.sub(r'\b(code(?: of)?|status|returns?|expects?|http) ([1-5]) ([0-9]) ([0-9])\b',r'\1 \2\3\4',text)
    return re.findall(r"[a-z0-9]+",text)

def unsupported_numbers(claims, visual_ids, text, brief=''):
    allowed=set().union(*(claim_numbers(c['claim']) for c in claims if c['id'] in visual_ids))
    # A number the operator put in the original topic (often a year) is
    # first-party context. An agent-written title cannot authorize a new value.
    allowed.update(display_numbers(brief))
    return display_numbers(text)-allowed,allowed

def closing_invitation(app,language):
    """Configured closing copy and speech for new discovery episodes."""
    if language=='hinglish':
        return {'text':f'Aise aur content chahiye? Google Play se {app} download kijiye.',
                'speech':f'ऐसे और कंटेंट चाहिए? गूगल प्ले से {app} डाउनलोड कीजिए।'}
    return {'text':f'Want more content like this? Download {app} from Google Play.'}

def valid_closing_line(story,text):
    if not story.get('discovery') and story.get('cta_policy')!='more_content_v2':
        return story['app'].lower() in text.lower()
    current=closing_invitation(story['app'],story['language'])['text']
    legacy=(f"Want more content like this? Download {story['app']} on Google Play."
            if story['language']=='english' else current)
    if story.get('cta_policy')=='more_content_v2':
        return text in (current,legacy)
    if story.get('discovery') and story['language']=='english':
        return text in ('Download the app from Play Store.',current,legacy)
    return story['app'].lower() in text.lower()

def validate(story):
    ids = {c['id'] for c in story['claims']}
    require(ids and len(ids)==len(story['claims']),'Missing or duplicate claim IDs')
    for c in story['claims']:
        require(c['url'].startswith(('https://','kb:')) and c['support_location'] and c['claim'],'Incomplete source evidence')
    beats = story['beats']
    require(5<=len(beats)<=9,'Use five to nine beats')
    if story.get('discovery'):
        require(story.get('title','').rstrip().endswith('?'),'The published title must ask the viewer a question.')
        require('?' in beats[0]['text'],'The opening narration must ask the viewer a question about something they can see or learn.')
    for i,b in enumerate(beats):
        require(all(b[k].strip() for k in ['text','screen','prop','label']),'Incomplete beat')
        require(set(b['ids'])<=ids and (b['ids'] or i==len(beats)-1),'Missing claim link on beat '+str(i+1))
        visual_ids=set(b.get('visual_ids',b['ids']))
        require(visual_ids<=ids and set(b['ids'])<=visual_ids,'Unverified visual source on beat '+str(i+1))
        require(not TOKEN.search(' '.join([b['text'],b['screen'],b['label']])),'Unresolved placeholder')
        require(b['prop'] in ('phone','chip','slots','one','timer','book','gauge','box','stack','path','signal','folder','target','steps','chat','quad')
                or (b['prop']=='none' and b.get('camera_mode')=='presenter'),'Unsupported prop')
        scene=b.get('scene',{})
        display=' '.join([b['screen'],b['label'],scene.get('after_screen',''),scene.get('after_label',''),scene.get('layer_label','')])
        require(not TOKEN.search(display),'Unresolved scene placeholder')
        if any(ch.isdigit() for ch in display):
            missing,allowed=unsupported_numbers(story['claims'],visual_ids,display,story.get('topic',''))
            require(not missing,f'Beat {i+1} has unsupported screen numbers {sorted(missing)}. Supported values: {sorted(allowed)}')
        if b['prop'] in ('slots','one'):
            require(any('quarter' in c['claim'].lower() for c in story['claims'] if c['id'] in b['ids']),'Unverified four-to-one diagram')
    spoken=beats[-1]['text']
    valid=valid_closing_line(story,spoken)
    if story.get('cta_policy')=='more_content_v2' and story['language']=='hinglish' and not story.get('silent'):
        valid=valid and beats[-1].get('speech')==closing_invitation(story['app'],story['language'])['speech']
    require(valid and story['app'].lower() in beats[-1]['screen'].lower(),'CTA name mismatch')
    for beat in beats:
        words=' '.join((beat['text'],beat['label'],beat['screen'])).lower().replace('’',"'")
        words=re.sub(r"\b(?:not|never|doesn't|does not|can't|cannot|won't|isn't|aren't|are not|no speed|no)\s+(?:a\s+)?guarantee(?:d|s)?\b",'',words)
        words=re.sub(r"\bguarantee\s*(?:\?|nahi(?:n)?\b|nahin\b|नहीं)",'',words)
        require(not re.search(r'\bguarantee(?:d|s)?\b|promise you a job',words),'Unsupported guarantee')

def timing(beats):
    fps=beats[0].get('fps',24)
    end = 0
    for b in beats:
        require(b['start_frame']==end and b['end_frame']>end,'Scene overlap, gap or missing shot')
        end = b['end_frame']
        require(bool(b['words'] and b['visemes']),'Missing speech timing')
        for item in b['words']+b['visemes']:
            require(b['start_frame']/fps<=item['start']<item['end']<=end/fps+.0001,'Timing outside shot')
    require(end < 60*fps,'Duration must be under 60 seconds')
    require(beats[0]['end_frame']<=5*fps,'Hook exceeds five seconds')

def align_recognition(roman, speech, recognized):
    """Preserve matched ASR onsets, interpolating only the unanchored spans."""
    from difflib import SequenceMatcher
    def key(text):
        return re.sub(r'[.?!,;:…।\s]+','',text.casefold())
    expected = speech.split()
    if len(expected)!=len(roman):
        expected = roman
    heard = [key(w.word) for w in recognized]
    matches = SequenceMatcher(None, [key(w) for w in expected], heard, autojunk=False)
    anchors = {0:recognized[0].start, len(roman):recognized[-1].end}
    for left, right, count in matches.get_matching_blocks():
        for j in range(count):
            anchors[left+j]=recognized[right+j].start
    if len(anchors)==2 and len(roman)==len(recognized):
        anchors.update({i:w.start for i,w in enumerate(recognized)})
    if len(anchors)==2 and len(roman)!=len(recognized):
        boundaries=[w.start for w in recognized]+[recognized[-1].end]
        return np.interp(np.linspace(0,len(recognized),len(roman)+1),np.arange(len(boundaries)),boundaries)
    return np.interp(np.arange(len(roman)+1),sorted(anchors),[anchors[i] for i in sorted(anchors)])

def mixed_timing(folder,beats):
    stt=None
    reports=[]
    for idx,beat in enumerate(beats):
        path=folder/f'beat{idx}.wav'
        cache=folder/f'beat{idx}.recognition'
        key=hashlib.sha256(path.read_bytes()).hexdigest()
        if cache.is_file() and (folder/f'beat{idx}.json').is_file():
            previous=load(cache)
            segment=previous['segment']
            if previous['audio']==key and segment['expected']==beat['speech'] and segment['display']==beat['text']:
                beat['timing_quality']='estimated' if segment.get('timing') else 'aligned'
                reports.append(segment)
                continue
        if stt is None:
            from faster_whisper import WhisperModel
            stt=WhisperModel(str(ROOT/'models/stt-mixed'),device='cpu',compute_type='int8',cpu_threads=2,local_files_only=True)
        segments,_=stt.transcribe(str(path),language='hi',beam_size=5,word_timestamps=True,condition_on_previous_text=False)
        words=[w for segment in segments for w in segment.words]
        require(words,'Hinglish speech check could not identify words')
        transcript=' '.join(w.word.strip() for w in words)
        # The Hindi recognizer can misread English technical terms. Cross-check with
        # English decoding of the same audio without supplying the target transcript.
        alternate,_=stt.transcribe(str(path),language='en',beam_size=3,condition_on_previous_text=False)
        reports.append({'expected':beat['speech'],'heard':transcript,'english_decode':' '.join(s.text.strip() for s in alternate),'display':beat['text']})
        with wave.open(str(path)) as f:
            samples=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(float)
        # These voices have no phoneme clock. Track the actual output's energy, not invented phonemes.
        window=RATE//FPS
        envelope=np.sqrt(np.mean(np.pad(samples,(0,(-len(samples))%window)).reshape(-1,window)**2,axis=1))
        scale=max(np.percentile(envelope,90),1)
        shapes=['PP' if v<.06 else 'FF' if v<.18 else 'E' if v<.55 else 'aa' for v in envelope/scale]
        require(len(set(shapes))>=3,'Insufficient speech movement')
        # Map the Roman caption words onto the detected speech boundaries.
        roman=beat['text'].split()
        times=align_recognition(roman,beat['speech'],words)
        if len(words)!=len(roman):
            reports[-1]['timing']='Partially aligned recognition with estimated gaps'
        # A partial decode can put several words on the same timestamp. Keep
        # the intelligibility gate, but derive a usable caption clock from speech.
        if np.any(np.diff(times)<=0) or times[0]>.5*len(samples)/RATE:
            active=np.flatnonzero(envelope>scale*.08)
            require(len(active)>1,'Empty speech timeline')
            positions=np.linspace(0,len(active)-1,len(roman)+1)
            times=np.interp(positions,np.arange(len(active)),active)/FPS
            reports[-1]['timing']='Approximate speech timing from the audio envelope'
        beat['timing_quality']='estimated' if reports[-1].get('timing') else 'aligned'
        meta={'words':roman,'wtimes':(times[:-1]*1000).tolist(),'wdurations':(np.diff(times)*1000).tolist(),
              'visemes':shapes,'vtimes':[j*1000/FPS for j in range(len(shapes))],
              'vdurations':[1000/FPS]*len(shapes),'phonemes':[None]*len(shapes)}
        save(folder/f'beat{idx}.json',meta)
        save(cache,dict(audio=key,segment=reports[-1]))
    save(folder/'speech-check.json',{'language':'hi-en','segments':reports,'differences':[],'verified':False})
    return reports

def alternate_recording(folder, beat, index):
    """Generate a second performance in isolation. Never overwrite the first take."""
    target=folder/'takes'/str(index)
    target.mkdir(parents=True,exist_ok=True)
    line=dict(beat,alternate_take=True)
    save(target/'lines.json',[line])
    command(ROOT/'parler-venv/bin/python',ROOT/'parler.py',target,timeout=300)
    return target,mixed_timing(target,[line])[0]

def display_words(words, pronunciations):
    """Map each visible token to the original speech span before splitting captions."""
    aliases = {'A I': 'AI', **pronunciations}
    phrases = sorted(aliases, key=lambda phrase: -len(phrase.split()))
    result = []
    index = 0
    while index < len(words):
        token = words[index]
        text = token['text']
        count = 1
        literal = False
        for phrase in phrases:
            size = len(phrase.split())
            spoken = ' '.join(w['text'] for w in words[index:index+size])
            if spoken.startswith(phrase) and re.fullmatch(r'[.,!?;:…।”’]*', spoken[len(phrase):]):
                text = aliases[phrase] + spoken[len(phrase):]
                count = size
                literal = True
                break
        if count==1 and index+2<len(words) and words[index+1]['text'].casefold()=='dot':
            # An explicitly quoted property path is one visible code token.
            # Ordinary prose, such as a dot on a page, retains its wording.
            spoken=' '.join(w['text'] for w in words[index:index+3])
            path=re.fullmatch(r"([‘'\x60])([a-zA-Z_$][\w$]*) dot ([a-zA-Z_$][\w$]*)([.,!?;:]*)([’'\x60])([.,!?;:]*)",spoken,re.I)
            if path and (path[1],path[5]) in (('‘','’'),("'","'"),('`','`')):
                text=path[1]+path[2]+'.'+path[3]+path[5]+path[4]+path[6]
                count=3
        end = words[index+count-1]['end']
        if result and count==1 and re.fullmatch(r'[.,!?;:…।”’]+', text):
            result[-1].update(text=result[-1]['text']+text, end=end)
        else:
            visible = text.split()
            for position, part in enumerate(visible):
                # A single spoken token expanded into a phrase shares its interval.
                source = words[index+position] if len(visible)==count else token
                result.append(dict(text=part, start=source['start'],
                                   end=source['end'] if len(visible)==count else end,
                                   **({'literal':True} if literal else {})))
        index += count
    return result

def caption_groups(words, phrases, language=None):
    connectors={'and','or','with','if','for','to','in','at','on','by','from','when','because'}
    protected = set()
    tokens = [w['text'].strip('.,;:!?“”') for w in words]
    for phrase in phrases:
        if not isinstance(phrase,str): continue
        parts = phrase.casefold().split()
        if not 2 <= len(parts) <= 6: continue
        for i in range(len(tokens)-len(parts)+1):
            if [word.casefold() for word in tokens[i:i+len(parts)]] == parts:
                protected.update(range(i,i+len(parts)-1))
    start = 0
    for i, word in enumerate(words):
        following = words[i+1]['text'] if i+1<len(words) else ''
        final = not following
        sentence = word['text'].rstrip('’”"\'').endswith(('.', '?', '!', '।', '…'))
        letter = bool(re.fullmatch(r'[A-Z][.!?]?',following))
        split = i-start>=4 and len(words)-i>2 and not following.endswith(('.', '?', '!', '।', '…'))
        if language=='english' and i-start==3 and i+2<len(words) and not sentence:
            # Keep short noun phrases and conjunctions with the words that follow.
            tail=words[i+1:i+4]
            next_word=tokens[i+1].casefold()
            split=not following.endswith(('.', '?', '!')) and (
                tail[-1]['text'].endswith(('.', '?', '!')) or
                next_word in connectors)
        if language=='english' and tokens[i].casefold() in connectors|{'a','an','the'}:
            split=False
        if i in protected or letter or re.fullmatch(r'\d+|one|two|three|four|five|six|seven|eight|nine|ten',tokens[i],re.I):
            split = False
        if final or sentence or ((split or word['text'].endswith(',')) and not letter and word['end']-words[start]['start']>=.75):
            yield words[start:i+1]
            start = i+1

def write_captions(folder,story):
    beats=story['beats']
    captions=[]
    timeline=[]
    for beat in beats:
        words=beat['words']
        if story.get('language')=='hinglish':
            require([w['text'] for w in words]==beat['text'].split(),'Incomplete Hinglish subtitles')
        phrases=list(beat.get('caption_phrases',[]))
        for claim in story.get('claims',[]):
            if claim['id'] in beat.get('ids',[]):
                phrases.extend(re.findall(r'\b[A-Z][A-Za-z]+(?: (?:to|of|and|for|the|in|[A-Z][A-Za-z]+)){1,5}\b',claim['claim']))
        visible=display_words(words,story.get('pronunciations',{}))
        groups=list(caption_groups(visible,phrases,story.get('language')))
        for i, group in enumerate(groups):
            end=groups[i+1][0]['start'] if i+1<len(groups) else beat['end_frame']/FPS
            caption=dict(start=group[0]['start'],end=end,text=' '.join(w['text'] for w in group))
            captions.append(caption)
            timeline.append(dict(caption,words=group))
    save(folder/'timing.json',{'captions':captions,'speech':beats,'subtitle_cues':timeline})
    def stamp(seconds):
        n = round(seconds*1000)
        return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
    (folder/'subtitles.srt').write_text(''.join(f"{i+1}\n{stamp(c['start'])} --> {stamp(c['end'])}\n{c['text']}\n\n" for i,c in enumerate(captions)))
    return captions

def opening_lead(samples):
    """Spend spare lead-in time on speech before requesting a faster take."""
    preferred=round(.29*RATE)
    minimum=round(.21*RATE)
    available=5*RATE-samples-round(.13*RATE)
    return max(minimum,min(preferred,available))


def narrate(folder,story):
    validate(story)
    beats = story['beats']
    if story.get('language')=='hinglish' and not story.get('voice_production'):
        from narration.production import pronounce_ids
        for beat in beats:
            if beat.get('speech'):
                beat['speech']=pronounce_ids(beat['text'],beat['speech'])
    if story.get('voice_production') and story.get('voice')=='rohit':
        for beat in beats: beat['sentence_cache']=True
    save(folder/'lines.json',beats)
    mixed=story.get('language')=='hinglish'
    male=mixed and story.get('voice') in ('male','omega')
    if mixed:
        require(all(b.get('speech') and not TOKEN.search(b['speech']) for b in beats),'Missing Devanagari speech')
        def current(index,beat):
            cache=folder/f'beat{index}.indic'
            seed=json.dumps([beat['speech'],beat['speed'],'fb652a96e508091045890dae5bb99fe511facbcf']).encode()
            return cache.is_file() and cache.read_text()==hashlib.sha256(seed).hexdigest() and (folder/f'beat{index}.wav').is_file()
        if story.get('voice')=='rohit':
            command(ROOT/'parler-venv/bin/python',ROOT/'parler.py',folder,timeout=1200)
        elif male:
            from male_voice import produce
            produce(folder,beats,voice='hm_omega' if story['voice']=='omega' else 'hm_psi')
        elif not (folder/'voice.json').is_file() or not all(current(i,b) for i,b in enumerate(beats)):
            command(ROOT/'indic-venv/bin/python',ROOT/'indic.py',folder,timeout=1200)
        mixed_timing(folder,beats)
    else:
        command('node',ROOT/'voice.mjs',folder)
    chunks = []
    cursor = 0
    for i,b in enumerate(beats):
        with wave.open(str(folder/f'beat{i}.wav')) as f:
            require(f.getframerate()==RATE and f.getnchannels()==1,'Unexpected WAV format')
            samples = np.frombuffer(f.readframes(f.getnframes()),dtype='<i2')
        meta = load(folder/f'beat{i}.json')
        active = np.flatnonzero(np.abs(samples.astype(float))>200)
        require(len(active)>0,'No speech')
        left = max(0,active[0]-int(.08*RATE))
        right = min(len(samples),active[-1]+int(.12*RATE))
        lead = opening_lead(right-left) if i==0 else int(.08*RATE)
        offset = cursor*SAMPLES + lead-left
        # Preserve the audible lead-in. Mixed-language ASR may start at zero,
        # so anchor its approximate word clock to the first active sample.
        if not mixed:
            offset -= max(0, round(meta['wtimes'][0]*24)-active[0])
        tail=int((.42 if i==0 and story.get('visual') in ('reel','editorial') else .13)*RATE)
        if story.get('discovery'):
            if i==len(beats)-2:
                tail=int(.31*RATE)
            if i==len(beats)-1:
                # Leave the listing readable after the spoken invitation.
                # The spoken line, lead-in and quiet hold occupy at least five
                # seconds together; the pause is not made by slowing speech.
                tail=max(int(.45*RATE),5*RATE-(right-left)-lead)
        data = np.pad(samples[left:right],(lead,tail))
        frames = math.ceil(len(data)/SAMPLES)
        data = np.pad(data,(0,frames*SAMPLES-len(data)))
        b.update(fps=FPS,start_frame=cursor,end_frame=cursor+frames,layout=ZONES,words=[],visemes=[])
        incomplete_end=not mixed and meta['wdurations'][-1] is None and meta['vtimes'][-1]+meta['vdurations'][-1]>len(samples)/24
        if mixed or incomplete_end:
            # Anchor an overlong model timeline to the measured speech interval.
            start=meta['wtimes'][0]
            if incomplete_end:
                last_end=meta['vtimes'][-1]+meta['vdurations'][-1]
                meta['wdurations'][-1]=last_end-meta['wtimes'][-1]
                meta['vtimes']=[value-start for value in meta['vtimes']]
            span=meta['wtimes'][-1]+meta['wdurations'][-1]-start
            require(span>0,'Empty recognition timeline')
            ratio=(active[-1]-active[0]+1)/(span*24)
            meta['wtimes']=[(value-start)*ratio for value in meta['wtimes']]
            meta['wdurations']=[value*ratio for value in meta['wdurations']]
            if incomplete_end:
                meta['vtimes']=[value*ratio for value in meta['vtimes']]
                meta['vdurations']=[value*ratio for value in meta['vdurations']]
            offset=cursor*SAMPLES+lead+active[0]-left
        for key,prefix in [('words','w'),('visemes','v')]:
            for j,word in enumerate(meta[key]):
                a = max(cursor*SAMPLES,offset+round(meta[prefix+'times'][j]*24))
                if mixed and key=='visemes':
                    a = max(cursor*SAMPLES,cursor*SAMPLES+lead-left+round(meta['vtimes'][j]*24))
                duration=meta[prefix+'durations'][j]
                if duration is None and key=='words':
                    # HeadTTS may omit a duration for the last word. Use the
                    # next measured onset or the audible end of this take.
                    end=offset+round(meta['wtimes'][j+1]*24) if j+1<len(meta[key]) else cursor*SAMPLES+lead-left+active[-1]+1
                else:
                    require(duration is not None,'Missing speech duration')
                    end=a+round(duration*24)
                z = min((cursor+frames)*SAMPLES,end)
                if z<=a: continue
                item = dict(text=word.strip(),start=a/RATE,end=z/RATE)
                if prefix=='v': item['phoneme']=meta['phonemes'][j]
                b[key].append(item)
        require(len(b['words'])==len(meta['words']),'Incomplete word timing')
        # TTS may combine words or split acronyms. Keep only real emphasis and tap cues.
        limit=len(b['words'])
        if 'emphasis_words' in b:
            b['emphasis_words']=[i for i in b['emphasis_words'] if type(i)==int and 0<=i<limit][:3]
        if 'effects' in b:
            b['effects']=[e for e in b['effects'] if 'word' not in e or type(e['word'])==int and 0<=e['word']<limit]
        chunks.append(data)
        cursor += frames
    save(folder/'storyboard.json',beats)
    captions=write_captions(folder,story)
    audio = np.concatenate(chunks).astype(float)
    audio *= 27000/np.abs(audio).max()
    from mix import apply
    report=apply(folder,audio,beats)
    require(report['mix']['clipped_samples']==0,'Clipped mix')
    command('ffmpeg','-loglevel','error','-y','-i',folder/'narration.wav','-b:a','128k',folder/'narration.mp3')
    timing(beats)
    # Verify the downloadable narration after MP3 encoding, including the first word.
    decoded=command('ffmpeg','-v','error','-xerror','-i',folder/'narration.mp3',
                    '-f','s16le','-ar',str(RATE),'-ac','1','-')
    mp3=np.frombuffer(decoded,dtype='<i2').astype(float)
    require(abs(len(mp3)-len(audio))<=SAMPLES,'MP3 timing mismatch')
    active=np.flatnonzero(abs(mp3)>200)
    require(active.size and .2<=active[0]/RATE<=.4,'Opening lead-in out of range')
    require(np.max(abs(mp3))<32767,'Clipped MP3')
    require(all(c['start']<c['end']<=cursor/FPS for c in captions),'Invalid caption timing')
    if story.get('voice')=='rohit':
        import os
        model=Path((Path(os.environ['STUDIO_DATA'])/'parler-cache/snapshot').read_text())
        shutil.copy(model/'README.md',folder/'model-README.md')
    elif male:
        shutil.copy(ROOT/'models/mixed/README.md',folder/'model-README.md')
    elif mixed:
        for name in ('LICENSE','README.md'):
            shutil.copy(ROOT/'hinglish'/name,folder/('hinglish-'+name))
    else:
        for name in ('README.md','VOICES.md','KOKORO.md'):
            shutil.copy(ROOT/'models'/name,folder/('model-'+name))
        shutil.copy(ROOT/'node_modules/@met4citizen/headtts/LICENSE',folder/'HeadTTS-LICENSE.txt')
    save(folder/'audio.json',{'fps':FPS,'duration':cursor/FPS,'peak':float(np.abs(audio).max()),'source':'narration.wav','sfx':report['effects'],'music':report['music']})

def finish_timing(folder,story):
    """Bind sound to the final visual cues and give a quick result time to read."""
    import mix
    beats=story['beats']
    audio=load(folder/'audio.json')
    report=load(folder/'mix-check.json')
    changed=False
    for beat in beats:
        scene=beat.get('scene',{})
        if scene.get('control'):
            pulses=[] if scene.get('control_disabled') else scene.get('pulse_words',[])
            events=[dict(type='tap',word=i) for i in pulses]
            if beat.get('effects')!=events:
                beat['effects']=events
                changed=True
            continue
        cues=[scene[k] for k in ('switch_word','change_word','reveal_word') if k in scene]
        if len(cues)==1 and len(beat.get('effects',[]))==1:
            index=cues[0]
            require(type(index)==int and 0<=index<len(beat['words']),'Unknown spoken cue')
            event=beat['effects'][0]
            if event.get('type')=='tap' and event.get('word')!=index:
                beat['effects']=[dict(type='tap',word=index)]
                changed=True
    result=beats[-2]
    scene=result.get('scene',{})
    if 'rows_after' in scene and 'change_word' in scene:
        index=scene['change_word']
        require(type(index)==int and 0<=index<len(result['words']),'Unknown final result cue')
        reveal=round(result['words'][index]['start']*FPS)
        gap=result['end_frame']-reveal
        hold=min(max(0,round(3.25*FPS)-gap),max(0,59*FPS-beats[-1]['end_frame']))
    else:
        hold=0
    if not hold and not changed: return
    with wave.open(str(folder/'narration.wav')) as source:
        samples=np.frombuffer(source.readframes(source.getnframes()),dtype='<i2').astype(float)
    if hold and story.get('visual') in ('reel','editorial'):
        # Preserve reading time without extending the pause beyond the delivery budget.
        offset=result['end_frame']*SAMPLES
        before=np.flatnonzero(np.abs(samples[:offset])>200)
        after=np.flatnonzero(np.abs(samples[offset:])>200)
        if before.size and after.size:
            pause=offset+after[0]-before[-1]
            hold=min(hold,max(0,int((.72*RATE-pause)//SAMPLES)))
    if hold:
        offset=result['end_frame']*SAMPLES
        samples=np.concatenate((samples[:offset],np.zeros(hold*SAMPLES),samples[offset:]))
        result['end_frame']+=hold
        final=beats[-1]
        final['start_frame']+=hold
        final['end_frame']+=hold
        for item in final['words']+final['visemes']:
            item['start']+=hold/FPS
            item['end']+=hold/FPS
        audio['duration']=len(samples)/RATE
        write_captions(folder,story)
        timing(beats)
    # The dry voice has already been leveled. Add only the updated sound cues.
    report=mix.apply(folder,samples,beats,leveled=True)
    audio.update(sfx=report['effects'],music=report['music'])
    save(folder/'audio.json',audio)
    command('ffmpeg','-v','error','-y','-i',folder/'narration.wav','-b:a','128k',folder/'narration.mp3')

def shorten_result_pause(folder,story):
    """Repair a long hold from a previously timed board, without touching spoken samples."""
    import mix
    beats=story['beats']
    result,final=beats[-2:]
    if 'rows_after' not in result.get('scene',{}) or not (folder/'narration.wav').exists(): return False
    with wave.open(str(folder/'narration.wav')) as source:
        samples=np.frombuffer(source.readframes(source.getnframes()),dtype='<i2').astype(float)
    offset=final['start_frame']*SAMPLES
    before=np.flatnonzero(np.abs(samples[:offset])>200)
    after=np.flatnonzero(np.abs(samples[offset:])>200)
    if not before.size or not after.size: return False
    excess=offset+after[0]-before[-1]-round(.72*RATE)
    remove=min(int(excess//SAMPLES),int((offset-before[-1]-1)//SAMPLES))
    if remove<=0 or excess<.18*RATE: return False
    start=offset-remove*SAMPLES
    if start<round(result['words'][-1]['end']*RATE): return False
    if any(v['end']>start/RATE for v in result['visemes']): return False
    samples=np.concatenate((samples[:start],samples[offset:]))
    result['end_frame']-=remove
    final['start_frame']-=remove
    final['end_frame']-=remove
    for item in final['words']+final['visemes']:
        item['start']-=remove/FPS
        item['end']-=remove/FPS
    timing(beats)
    write_captions(folder,story)
    report=mix.apply(folder,samples,beats,leveled=True)
    audio=load(folder/'audio.json')
    audio.update(duration=len(samples)/RATE,sfx=report['effects'],music=report['music'])
    save(folder/'audio.json',audio)
    save(folder/'story.json',story)
    save(folder/'storyboard.json',beats)
    command('ffmpeg','-v','error','-y','-i',folder/'narration.wav','-b:a','128k',folder/'narration.mp3')
    return True

def compact_pauses(folder,story):
    """Shorten only verified quiet tails at cuts, retaining the original takes."""
    from visual.quality import silent_intervals
    import mix
    path=folder/'narration.wav'
    if not path.exists() or not (folder/'audio.json').exists(): return False
    with wave.open(str(path)) as source:
        if (source.getframerate(),source.getnchannels(),source.getsampwidth())!=(RATE,1,2): return False
        samples=np.frombuffer(source.readframes(source.getnframes()),dtype='<i2').astype(float)
    beats=story['beats']
    gaps=silent_intervals(samples/32768)
    changed=False
    for i in range(len(beats)-2,-1,-1):
        beat=beats[i]
        boundary=beat['end_frame']/FPS
        gap=next(((a,b) for a,b in gaps if a<boundary<=b),None)
        if not gap: continue
        a,b=gap
        remove=min(int((b-a-.62)*FPS),int((boundary-a-.1)*FPS))
        if remove<1: continue
        end=beat['end_frame']*SAMPLES
        start=end-remove*SAMPLES
        limit=start/RATE
        if np.max(np.abs(samples[start:end]))>1000: continue
        if any(v['end']>limit and v['text']!='PP' for v in beat['visemes']): continue
        last=beat['words'][-1]
        if last['start']>=limit: continue
        # An aligned word can include a quiet tail when a single noise spike
        # stretches the ASR interval. Never remove audible audio or an open mouth.
        if last['end']>limit and beat.get('timing_quality')!='estimated':
            if np.max(np.abs(samples[start:end]))>=.015*32768: continue
        last['end']=min(last['end'],limit)
        beat['visemes']=[v for v in beat['visemes'] if v['start']<limit]
        beat['visemes'][-1]['end']=min(limit,beat['visemes'][-1]['end'])
        beat['end_frame']-=remove
        for later in beats[i+1:]:
            later['start_frame']-=remove
            later['end_frame']-=remove
            for item in later['words']+later['visemes']:
                item['start']-=remove/FPS
                item['end']-=remove/FPS
        samples=np.concatenate((samples[:start],samples[end:]))
        changed=True
    if not changed: return False
    timing(beats)
    write_captions(folder,story)
    report=mix.apply(folder,samples,beats,leveled=True)
    audio=load(folder/'audio.json')
    audio.update(duration=len(samples)/RATE,sfx=report['effects'],music=report['music'])
    save(folder/'audio.json',audio)
    save(folder/'story.json',story)
    save(folder/'storyboard.json',beats)
    command('ffmpeg','-v','error','-y','-i',path,'-b:a','128k',folder/'narration.mp3')
    return True

def pronunciations(story,direction):
    """Keep the agent's spoken spelling separate from the display spelling."""
    result={}
    guides=direction.get('pronunciation',{})
    if not isinstance(guides,dict):
        # Hinglish guidance is a list of Devanagari cues, not caption replacements.
        return result
    for display,guide in guides.items():
        if not isinstance(guide,str): continue
        spoken=guide.split(',')[0].strip()
        if (spoken and len(spoken)<=32 and any(spoken in b['text'] for b in story['beats'])
            and any(display in b['screen'] or display in b['label'] or
                    any(display in b.get('scene',{}).get(key,'') for key in ('after_screen','after_label','layer_label'))
                    for b in story['beats'])):
            result[spoken]=display
    return result

class SpeechMismatch(ValueError):
    """Recognition disagrees with the recording just produced."""

def transcribe(folder):
    from faster_whisper import WhisperModel
    stt = WhisperModel(str(ROOT/'models/stt'),device='cpu',compute_type='int8',cpu_threads=2,local_files_only=True)
    segments,_ = stt.transcribe(str(folder/'narration.mp3'),language='en',beam_size=5,word_timestamps=True)
    heard = ' '.join(s.text.strip() for s in segments)
    expected = ' '.join(b['text'] for b in load(folder/'storyboard.json'))
    dictionary=load(folder/'story.json').get('pronunciations',{}) if (folder/'story.json').exists() else {}
    import difflib
    a,b = normalized_english(expected,dictionary),normalized_english(heard,dictionary)
    # Only resolve a homophone where the script gives the same surrounding words.
    for i in range(1,min(len(a),len(b))-1):
        unit_range=(i>=2 and i+2<len(a) and a[i-2].isdigit() and a[i+1].isdigit()
                    and a[i-1]==a[i+2] and a[i-1].isalpha()
                    and a[i-2:i]==b[i-2:i] and a[i+1:i+3]==b[i+1:i+3])
        infinitive=a[i-1] in ('have','has','had') and a[i-1]==b[i-1] and a[i+1]==b[i+1]
        if a[i]=='to' and b[i]=='2' and (infinitive or unit_range):
            b[i]='to'
    diff = [dict(expected=a[i:j],heard=b[k:l]) for op,i,j,k,l in difflib.SequenceMatcher(None,a,b).get_opcodes() if op!='equal']
    save(folder/'speech-check.json',{'expected':expected,'heard':heard,'differences':diff,'verified':not diff})
    if diff:raise SpeechMismatch('Speech mismatch. Inspect speech-check.json and correct pronunciation or script.')
