"""Check the decoded movie and collect actual frames for the visual reviewer."""
import json
import re
import subprocess
from pathlib import Path
import sys
import numpy as np
from PIL import Image


_TYPEOF_RESULT=re.compile(r'\btypeof\b[^·→:]{1,60}(?:·|→|:)\s*["\']?([^"\'\s·→:]+)',re.I)
_JS_TYPES={'undefined','boolean','number','string','bigint','symbol','function','object'}


def code_example_findings(plan):
    """Catch a displayed JavaScript operator result that is actually a raw value.

    This is a review finding, not a schema rejection: historical scene plans
    remain renderable while a new cut can repair the teaching error.
    """
    findings=[]
    start=0
    for scene in plan.get('scenes',[]):
        diagram=scene.get('diagram') or {}
        rows=[]
        for key in ('labels','before','after','final'):
            value=diagram.get(key)
            rows.extend(value if isinstance(value,list) else [value] if isinstance(value,str) else [])
        rows.extend(step.get('label') for step in diagram.get('steps',[]))
        rows.extend(row for state in diagram.get('states',[]) for row in state.get('rows',[]))
        for row in rows:
            if not isinstance(row,str): continue
            match=_TYPEOF_RESULT.search(row)
            if match and match.group(1).lower() not in _JS_TYPES:
                findings.append({'timestamp':f'{start/plan["fps"]:.2f}–{(start+scene["frames"])/plan["fps"]:.2f}s',
                    'evidence':f'The displayed JavaScript typeof result is not a type name: {row}',
                    'repair':'Show the actual JavaScript type returned by typeof for this value. Put the raw value in a separate row if the viewer needs it. Preserve the demonstrated input and narration.'})
        start+=scene['frames']
    return findings


def numeric_result_cue_findings(plan):
    """Flag a numeric result revealed on a filler word just before its number."""
    findings=[]
    offset=0
    fps=plan['fps']
    for scene in plan.get('scenes',[]):
        diagram=scene.get('diagram') or {}
        for rows_key,cue_key in (('after','cue'),('final','finalCue')):
            rows=diagram.get(rows_key)
            cue=diagram.get(cue_key)
            if not isinstance(rows,list) or not isinstance(cue,int): continue
            values=set(re.findall(r'\d+(?:[.,]\d+)*',' '.join(str(row) for row in rows)))
            if not values: continue
            words=scene.get('words') or []
            for index,word in enumerate(words[:-1]):
                if abs(round(word['start']*fps)-cue)>1: continue
                if re.sub(r'[^a-z]','',word['text'].lower()) not in {'a','an','the','for','to'}: continue
                next_word=words[index+1]
                if not values.intersection(re.findall(r'\d+(?:[.,]\d+)*',next_word['text'])): continue
                findings.append({'timestamp':f'{(offset+cue)/fps:.2f}s',
                    'evidence':f'The numeric result appears on “{word["text"]}” before “{next_word["text"]}” is spoken.',
                    'repair':f'Move this result cue to the measured onset of “{next_word["text"]}”. Keep the prior pending state until then and preserve the narration.'})
                break
        offset+=scene['frames']
    return findings


def causal_trace_findings(plan):
    """Catch a source investigation presented as disconnected output-first rows."""
    findings=[]
    offset=0
    for scene in plan.get('scenes',[]):
        diagram=scene.get('diagram') or {}
        steps=diagram.get('steps') or []
        title=str(scene.get('title','')).lower()
        setup=str((diagram.get('setup') or {}).get('label','')).lower()
        reverse_marked=bool(re.search(r'\b(?:reverse|backtrace|backward|trace back)\b',title+' '+setup) or
            any('←' in step.get('label','') for step in steps))
        if (len(steps)>=2 and diagram.get('type')=='flow' and diagram.get('surface')=='console' and
                re.search(r'\b(?:trace|debug|investigat\w*)\b',title) and
                not reverse_marked and
                re.match(r'\s*(?:bot|answer|output|response|result)\b',steps[0].get('label',''),re.I) and
                any(re.search(r'\b(?:input|source|policy|retrieved|request)\b',step.get('label',''),re.I)
                    for step in steps[1:])):
            findings.append({'timestamp':f'{offset/plan["fps"]:.2f}–{(offset+scene["frames"])/plan["fps"]:.2f}s',
                'evidence':'The trace reveals the output before the source or input, without showing a backward investigation. The rows do not explain what produced the result.',
                'repair':'Show source or input, operation, and output as a connected causal path. If the story deliberately starts at the output, label it as a backward trace and show the connection. Keep every reveal on its spoken cue.'})
        offset+=scene['frames']
    return findings


def poster_numeric_cue_finding(plan):
    """Keep a poster's numeric reveal on the first matching spoken quantity."""
    first=(plan.get('scenes') or [{}])[0]
    clue=first.get('posterClue') or {}
    if not first.get('openingPlate') or not isinstance(clue.get('cue'),int): return None
    numbers=set(re.findall(r'\d+(?:[.,]\d+)*',clue.get('after','')))
    if not numbers: return None
    spoken=[round(word['start']*plan['fps']) for word in first.get('words',[])
            if numbers.intersection(re.findall(r'\d+(?:[.,]\d+)*',word['text']))]
    if not spoken or clue['cue']>=min(spoken)-1: return None
    cue=min(spoken)
    return {'timestamp':f'{clue["cue"]/plan["fps"]:.2f}–{cue/plan["fps"]:.2f}s',
        'evidence':f'The poster reveals {clue["after"]!r} before its first matching spoken quantity.',
        'repair':f'Move the poster reveal to frame {cue}, the measured onset of that quantity. Keep the prior state visible until then.'}


def visual_preflight_findings(plan):
    """Find structural defects that can be repaired before encoding a movie."""
    findings=[]
    opening=opening_clue_finding(plan)
    if opening: findings.append(opening)
    poster=poster_numeric_cue_finding(plan)
    if poster: findings.append(poster)
    findings.extend(code_example_findings(plan))
    findings.extend(numeric_result_cue_findings(plan))
    findings.extend(causal_trace_findings(plan))
    dominant_cards=card_dominance_finding(plan)
    if dominant_cards: findings.append(dominant_cards)
    findings.extend(text_artifact_findings(plan))
    findings.extend(transient_prepress_findings(plan))
    return findings


def card_dominance_finding(plan):
    """Flag a lesson told mostly by changing labels on similar boards."""
    scenes=plan.get('scenes') or []
    interior=scenes[1:-1]
    if len(interior)<4:return None
    cards=[]
    for index,scene in enumerate(interior,1):
        diagram=scene.get('diagram') or {}
        if (diagram.get('type')=='comparison' and diagram.get('surface')!='metrics' and
                not diagram.get('route') and not scene.get('artifact')):
            cards.append(index)
    if len(cards)<4 or len(cards)*10<len(interior)*7:return None
    return {'timestamp':'middle scenes',
            'evidence':f'{len(cards)} of {len(interior)} teaching scenes use comparison cards without an animated relationship or artifact. Changing labels alone will make the lesson look static.',
            'repair':'Give at least one of these scenes a supported, story-relevant route between named endpoints, timed process, readable text artifact or physical state. Keep the approved narration and exact word cues; never invent an observed outcome.'}


def transient_prepress_findings(plan):
    """A new text state should not flash briefly just before a measured press."""
    findings=[]
    offset=0
    for index,scene in enumerate(plan.get('scenes',[])):
        diagram=scene.get('diagram') or {}
        states=diagram.get('states') or []
        if diagram.get('control') and len(states)>=3:
            for press in diagram.get('presses',[]):
                prior=[state for state in states if state['frame']<press]
                if len(prior)<2:continue
                previous,current=prior[-2:]
                hold=press-current['frame']
                if 0<hold<12 and current.get('rows')!=previous.get('rows') and any(
                        len(row)>12 for row in current.get('rows',[])):
                    findings.append({'timestamp':f"{(offset+current['frame'])/plan['fps']:.2f}–{(offset+press)/plan['fps']:.2f}",
                                     'evidence':f'Shot {index} replaces a readable state with {current.get("rows")} only {hold} frames before the {diagram["control"]} press.',
                                     'repair':f'Remove the fleeting intermediate text state at local frame {current["frame"]}; hold the preceding verified state until the press at local frame {press}.'})
        offset+=scene['frames']
    return findings


def text_artifact_findings(plan):
    """Catch source artwork that would hide actions or reduce a result to phone microtype."""
    findings=[]
    offset=0
    phases={}
    first={}
    for index,scene in enumerate(plan.get('scenes',[])):
        artifact=scene.get('artifact') or {}
        diagram=scene.get('diagram') or {}
        when=f"{offset/plan['fps']:.2f}–{(offset+scene['frames'])/plan['fps']:.2f}"
        if artifact:
            name=artifact.get('id')
            phases.setdefault(name,set()).add(artifact.get('phase'))
            first.setdefault(name,(index,when))
        pending_control=(artifact.get('phase')=='output' and isinstance(artifact.get('revealCue'),int)
                         and artifact['revealCue']>0 and diagram.get('controlDisabled') is True
                         and not diagram.get('presses'))
        if artifact and diagram.get('control') and not pending_control:
            findings.append({'timestamp':when,'evidence':f'Shot {index} places a source artifact over the live {diagram["control"]} control, hiding its measured presses and statuses.',
                             'repair':'Remove artifact from this control shot; retain its diagram and put the same source artifact on the later text transformation shots.'})
        if artifact.get('phase')=='input':
            timed=[state.get('frame',0) for state in diagram.get('states',[]) if state.get('frame',0)>0]
            if timed and (not isinstance(artifact.get('revealCue'),int) or artifact['revealCue']<max(timed)):
                findings.append({'timestamp':when,'evidence':f'Shot {index} places an input artifact over timed setup states, so the viewer cannot see the action before the input appears.',
                                 'repair':f'Keep the diagram visible through its setup changes and reveal the input artifact no earlier than local frame {max(timed)}. Use a measured input word cue.'})
        if artifact.get('phase')=='output':
            if plan.get('height')==1920 and artifact.get('view','pair')=='pair' and len(artifact.get('outputText',''))>45:
                findings.append({'timestamp':when,'evidence':f'Shot {index} places the full sample result and source in two small paired cards at phone size.',
                                 'repair':'Use a source close-up and a result close-up with the same artifact ID, then a large condition comparison. Keep the entire illustrative sample readable.'})
            states=diagram.get('states') or []
            later=next((state['frame'] for state in states if state.get('frame',0)>0 and
                        any(color in ('mint','green') for color in state.get('accents',[]))),None)
            if later and artifact.get('revealCue') is None:
                findings.append({'timestamp':when,'evidence':f'Shot {index} shows the sample result at scene start although its completed diagram state is timed at local frame {later}.',
                                 'repair':f'Set artifact revealCue to the actual spoken result frame (check word cues near {later}); show processing before that cue.'})
            if artifact.get('view')=='compare' and diagram.get('cue',0)>0 and artifact.get('compareCue') is None:
                findings.append({'timestamp':when,'evidence':f'Shot {index} reveals its matching comparison condition before the diagram highlight cue at local frame {diagram["cue"]}.',
                                 'repair':'Keep the full source and result visible first, then set artifact compareCue to the measured condition word.'})
        offset+=scene['frames']
    for name,seen in phases.items():
        if seen.intersection({'input','processing'}) and 'output' not in seen:
            index,when=first[name]
            findings.append({'timestamp':when,
                'evidence':f'Shot {index} shows a readable source artifact {name!r}, but no later shot shows its completed output with the same identity. A result label or expected value alone cannot prove the transformation.',
                'repair':'Keep the same sourceText, outputText and artifact ID through input and completed output. Preserve a visible control shot between them. After the measured action, show a distinct illustrative output and hold the input, expected value and output long enough to compare at phone size.'})
    return findings


def silent_intervals(samples):
    """One-second gaps in normalized mono audio at 24 kHz."""
    windows=samples[:len(samples)//480*480].reshape(-1,480)
    quiet=np.sqrt(np.mean(windows**2,axis=1))<.006
    edges=np.flatnonzero(np.diff(np.r_[False,quiet,False]))
    return [(round(a/50,2),round(b/50,2)) for a,b in zip(edges[::2],edges[1::2]) if b-a>=50]


def classify_visual_pauses(audio_check, plan):
    """Recognize a short result hold only when the planned cue and speech agree."""
    offset=0
    allowed=[]
    scenes=plan['scenes']
    for index,scene in enumerate(scenes):
        scene_start=offset
        offset+=scene['frames']
        frames=scene.get('pauseAfterFrames',0)
        if frames:
            start=(offset-frames)/plan['fps']
            end=offset/plan['fps']
            words=scene.get('words') or []
            following=(scenes[index+1].get('words') or []) if index+1<len(scenes) else []
            last_word=(scene_start/plan['fps']+words[-1]['end']) if words else None
            next_word=(end+following[0]['start']) if following else None
            allowed.append((start,end,frames/plan['fps'],last_word,next_word))
    held=[gap for gap in audio_check['silences'] if any(
        gap[0]>=start-.6 and gap[1]<=end+.25 and gap[1]-gap[0]<=duration+.7 and
        (last_word is None or last_word<=gap[0]+.5) and
        (next_word is None or next_word>=gap[1]-.1)
        for start,end,duration,last_word,next_word in allowed)]
    if held:
        audio_check['intentional_visual_pauses']=held
        audio_check['silences']=[gap for gap in audio_check['silences'] if gap not in held]
    return audio_check


def soundtrack(movie):
    """Measure the published AAC track, including gaps introduced by muxing."""
    pcm=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',movie,'-vn','-ac','1','-ar','24000','-f','s16le','-'])
    samples=np.frombuffer(pcm,dtype='<i2').astype(float)/32768
    if not len(samples): raise ValueError('Missing soundtrack')
    gaps=silent_intervals(samples)
    peak=float(np.max(abs(samples)))
    return {'silences':gaps,'peak_db':round(20*np.log10(max(peak,1e-9)),2),
            'clipped_samples':int(np.count_nonzero(abs(samples)>=.999))}


def opening_clue_finding(plan):
    """Catch unreadable poster clues or a demonstration delayed past second five."""
    scenes=plan.get('scenes',[])
    if len(scenes)<2 or not scenes[0].get('openingPlate'):
        return None
    first,second=scenes[:2]
    clue=first.get('posterClue') or {}
    if any(isinstance(clue.get(key),str) and '\n' in clue[key] for key in ('before','after')):
        return {
            'timestamp':f"0.00–{first['frames']/plan['fps']:.2f}",
            'evidence':'The poster clue uses multiple lines inside a single small hero tag. At phone size the two states compete, while the previous state remains visible.',
            'repair':'Use one short line for before and one short line for after. Put only the new fact in after; keep the measured reveal word and the approved claims.'
        }
    diagram=second.get('diagram') or {}
    labels=diagram.get('labels') or []
    if diagram.get('type')!='comparison' or len(labels)!=2 or not diagram.get('after'):
        return None
    if not all(isinstance(label,str) and label.strip().endswith('?') for label in labels):
        return None
    cue=diagram.get('cue')
    if not isinstance(cue,int) or first['frames']+cue<=5*plan['fps']:
        return None
    visible_until=(first['frames']+cue)/plan['fps']
    return {
        'timestamp':f"{first['frames']/plan['fps']:.2f}–{visible_until:.2f}",
        'evidence':f"The first demonstration shows only the unanswered rows {labels!r} until {visible_until:.2f}s. The title plate has already finished, so the first five seconds contain no concrete demonstration clue.",
        'repair':'In shot 1, reveal the first supported fact at its spoken word onset. If the second fact arrives later, use separate after/final states and cues. Keep the later outcome hidden until it is spoken.'
    }


def process_focus_frames(plan):
    """Select readable before/at pairs for a state updated in place."""
    start=0
    for scene in plan.get('scenes',[]):
        diagram=scene.get('diagram') or {}
        steps=diagram.get('steps') or []
        updates=[step for step in steps[1:] if step.get('replacePrevious')]
        if updates:
            cues=[steps[0]['frame'],updates[0]['frame']]
            return [start+frame for cue in cues for frame in (cue-1,cue) if cue>0]
        start+=scene['frames']
    return []


def inspect(folder, filename='final.mp4', silent=False):
    p=Path(folder)
    plan=json.loads((p/'plan.json').read_text())
    movie=p/filename
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',movie]))['streams']
    video=next(s for s in streams if s['codec_type']=='video')
    audio=next((s for s in streams if s['codec_type']=='audio'),None)
    width,height=plan['width'],plan['height']
    count=sum(s['frames'] for s in plan['scenes'])
    if (video['width'],video['height'])!=(width,height) or video['codec_name']!='h264':
        raise ValueError('Unexpected format')
    if silent and audio is not None:
        raise ValueError('Silent export contains audio')
    if not silent and (audio is None or audio['codec_name']!='aac'):
        raise ValueError('Expected AAC narration')
    if not silent and (int(audio['sample_rate'])!=48000 or audio['channels']!=2):
        raise ValueError('Expected stereo audio at 48 kHz')
    if width<height and (count<3*plan['fps'] or int(video['bit_rate'])>25000000 or movie.stat().st_size>1000000000):
        raise ValueError('Invalid Reel duration, video bitrate or file size')
    if any(abs(float(stream['duration'])-count/plan['fps'])>1/plan['fps'] for stream in ([video] if silent else [video,audio])):
        raise ValueError('Audio/video duration mismatch')
    samples=[]
    boundaries=set()
    start=0
    for scene in plan['scenes']:
        duration=scene['frames']
        samples.extend(start+min(duration-1,int(duration*f)) for f in (0,.32,.66,.95))
        diagram=scene.get('diagram',{})
        cues=[scene.get('titleCue'),scene.get('finalTitleCue'),diagram.get('beforeCue'),diagram.get('labelCue'),diagram.get('cue'),diagram.get('finalCue'),diagram.get('resultCue'),*diagram.get('presses',[])]
        teaching=diagram.get('teaching',{})
        cues.extend(teaching.get(key) for key in ('action','send','result','reveal'))
        route=diagram.get('route',{})
        cues.append(scene.get('invitation',{}).get('cue'))
        cues.extend([route.get('send'),route.get('replyStart'),route.get('reply')])
        cues.extend(step['frame'] for step in diagram.get('steps',[]))
        cues.extend(state['frame'] for state in diagram.get('states',[]))
        artifact=scene.get('artifact') or {}
        cues.extend([artifact.get('revealCue'),artifact.get('compareCue')])
        cues.extend(state['frame'] for state in artifact.get('statusStates',[]))
        if diagram.get('setup'): cues.append(diagram['setup']['frame'])
        if 'enableCue' in diagram: cues.append(diagram['enableCue'])
        challenge=diagram.get('challenge',{})
        cues.extend([diagram.get('diagonalCue'),diagram.get('levelCue'),challenge.get('frame'),challenge.get('answer')])
        for cue in cues:
            if cue is not None and 0<cue<duration: boundaries.add(start+cue)
        start+=duration
    boundary_frames=[frame for cue in sorted(boundaries) for frame in (cue-1,cue)]
    cell_w,cell_h=(198,352) if width<height else (352,198)
    thumb=Image.new('RGB',(4*cell_w,cell_h*len(plan['scenes'])))
    opening_frames=[f for f in (0,15,30,60,90,120,149,150) if f<count]
    opening=Image.new('RGB',(4*cell_w,cell_h*2))
    changes=Image.new('RGB',(4*cell_w,cell_h*((len(boundary_frames)+3)//4))) if boundaries else None
    locations={}
    for i,frame in enumerate(boundary_frames):
        locations.setdefault(frame,[]).append(i)
    blank=0
    frames=0
    with subprocess.Popen(['ffmpeg','-loglevel','error','-xerror','-i',movie,'-vf',f'scale={cell_w}:{cell_h}','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE) as process:
        while data:=process.stdout.read(cell_w*cell_h*3):
            if len(data)!=cell_w*cell_h*3: raise ValueError('Short frame')
            picture=np.frombuffer(data,dtype=np.uint8)
            if picture.std()<2: blank+=1
            if frames in opening_frames:
                i=opening_frames.index(frames)
                opening.paste(Image.frombytes('RGB',(cell_w,cell_h),data),(i%4*cell_w,i//4*cell_h))
            if frames in locations:
                cell=Image.frombytes('RGB',(cell_w,cell_h),data)
                for i in locations[frames]:
                    changes.paste(cell,(i%4*cell_w,i//4*cell_h))
            if frames in samples:
                i=samples.index(frames)
                cell=Image.frombytes('RGB',(cell_w,cell_h),data)
                thumb.paste(cell,(i%4*cell_w,i//4*cell_h))
            frames+=1
        if process.wait()!=0: raise ValueError('Decode failed')
    if frames!=count or blank: raise ValueError(f'Expected {count} frames, got {frames}, blank {blank}')
    thumb.save(p/'contact.jpg',quality=91)
    opening.save(p/'opening.jpg',quality=95)
    if changes is not None: changes.save(p/'boundaries.jpg',quality=93)
    focus_frames=process_focus_frames(plan)
    if focus_frames:
        import io
        focus=Image.new('RGB',(960,1708))
        for index,frame in enumerate(focus_frames):
            shot=subprocess.check_output(['ffmpeg','-v','error','-i',movie,'-ss',f'{frame/plan["fps"]:.8f}',
                '-frames:v','1','-vf','scale=480:854','-c:v','png','-f','image2pipe','-'])
            focus.paste(Image.open(io.BytesIO(shot)).convert('RGB'),((index%2)*480,(index//2)*854))
        focus.save(p/'focus.jpg',quality=94)
    audio_check={'mode':'viewer narration pending','silences':[],'clipped_samples':0} if silent else classify_visual_pauses(soundtrack(movie),plan)
    closing=plan['scenes'][-1]
    if closing.get('invitation',{}).get('simple') and closing.get('words'):
        final_start=(count-closing['frames'])/plan['fps']
        held=[gap for gap in audio_check['silences'] if gap[0]>=final_start+.75 and gap[1]>=count/plan['fps']-.1 and gap[1]-gap[0]<=4.0]
        if held:
            audio_check['intentional_closing_hold']=held
            audio_check['silences']=[gap for gap in audio_check['silences'] if gap not in held]
    report={'frames':frames,'blank_frames':blank,'width':width,'height':height,'duration':count/plan['fps'],'audio_duration':None if silent else float(audio['duration']),'samples':samples,'soundtrack':audio_check}
    listing=plan['scenes'][-1].get('invitation',{}).get('url')
    if listing:
        import io, zxingcpp
        frame=subprocess.check_output(['ffmpeg','-v','error','-sseof','-0.35','-i',movie,'-frames:v','1','-vf','scale=540:-2','-c:v','png','-f','image2pipe','-'])
        decoded=zxingcpp.read_barcode(Image.open(io.BytesIO(frame)))
        if not decoded or decoded.text!=listing:
            full=subprocess.check_output(['ffmpeg','-v','error','-sseof','-0.35','-i',movie,
                '-frames:v','1','-c:v','png','-f','image2pipe','-'])
            full_code=zxingcpp.read_barcode(Image.open(io.BytesIO(full)))
            if full_code and full_code.text==listing:
                raise ValueError('Closing QR is too small to decode at phone playback size')
            raise ValueError('Closing QR does not decode to the configured listing')
        report['decoded_store_url']=decoded.text
    report['boundary_frames']=boundary_frames
    report['opening_frames']=opening_frames
    report['focus_frames']=focus_frames
    (p/'visual-checks.json').write_text(json.dumps(report,indent=2))
    return report

if __name__=='__main__':
    print(inspect(*sys.argv[1:]))
