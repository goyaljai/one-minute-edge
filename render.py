from media import *
import cinema
import subtitle_layer
from functools import lru_cache
import os

@lru_cache(None)
def font(size,face=FONT):
    return ImageFont.truetype(face,size)

SYMBOL_FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
SYMBOL_GLYPHS=TTFont(SYMBOL_FONT).getBestCmap()

def aligned(d,text,zone,size,color='white',minimum=34,max_lines=2):
    x,y,X,Y = zone
    parts=[' '.join(line.split()) for line in text.splitlines() if line.strip()]
    text=' '.join(parts)
    if len(parts)>1:
        max_lines=max(max_lines,len(parts))
    face=FONT if all(ord(c) in GLYPHS for c in text) else SYMBOL_FONT
    if face==SYMBOL_FONT:
        require(all(ord(c) in SYMBOL_GLYPHS for c in text),'Missing font glyph')
    for px in range(size,minimum-1,-2):
        f = font(px,face)
        lines = []
        for part in parts:
            lines.append('')
            for word in part.split():
                new = (lines[-1]+' '+word).strip()
                if f.getlength(new)>X-x and lines[-1]: lines.append(word)
                else: lines[-1]=new
        msg = '\n'.join(lines)
        bbox = d.multiline_textbbox((0,0),msg,font=f,align='center',spacing=9)
        w,h = bbox[2]-bbox[0],bbox[3]-bbox[1]
        if w<=X-x and h<=Y-y and len(lines)<=max_lines:
            d.multiline_text(((x+X-w)/2-bbox[0],(y+Y-h)/2-bbox[1]),msg,font=f,align='center',fill=color,spacing=9)
            return
    raise ValueError('Text exceeds phone-safe bounds: '+text)

def background(index,b,cut):
    im = Image.new('RGB',(W,H),INK)
    d = ImageDraw.Draw(im)
    tint = [(20,94,118),(68,62,132),(90,62,41),(12,105,91)][index%4]
    for r in range(660,0,-5):
        c = tuple(int(a+(v-a)*(1-r/660)**2) for a,v in zip((8,17,34),tint))
        d.ellipse((350-r,630-r,350+r,630+r),fill=c)
    for x in range(0,720,72):
        d.line((x,344,x,882),fill='#21354b')
    for y in range(344,890,72):
        d.line((0,y,720,y),fill='#21354b')
    d.rectangle((0,875,W,906),fill='#1a2b40')
    d.line((0,875,W,875),fill='#4d6b7d',width=3)
    d.rounded_rectangle((42,58,80,96),8,fill=MINT)
    for x in (49,58,67): d.line((x,84,x+7,69),fill=INK,width=5)
    aligned(d,b['screen'],ZONES['headline'],68 if cut==1 else 72)
    return im

@lru_cache(maxsize=24)
def prop_plate(name):
    path=ROOT/'rig'/(name+'.png')
    if not path.is_file(): return None
    return Image.open(path).convert('RGBA')

def scene_timing(beat):
    """Resolve the director's word indices against the recorded narration."""
    scene=beat.get('scene',{}).copy()
    def position(index):
        words=beat['words']
        require(type(index)==int and 0<=index<len(words),'Unknown spoken cue')
        start=beat['start_frame']
        frame=math.ceil(words[index]['start']*FPS-1e-8)
        frame=min(frame,beat['end_frame']-1)
        return (frame-start)/(beat['end_frame']-start)
    for key in ('switch','reveal','pose','change'):
        if key+'_word' in scene:
            scene[key+'_at']=position(scene[key+'_word'])
        if key+'_at' in scene:
            value=scene[key+'_at']
            require(type(value) in (float,int) and 0<=value<1,'Visual cue outside shot')
    if scene.get('control_disabled'):
        scene.pop('pulse_words',None)
        scene.pop('pulse_at',None)
    elif 'pulse_words' in scene:
        indices=scene['pulse_words']
        require(isinstance(indices,list) and 1<=len(indices)<=3,'Invalid pulse cues')
        scene['pulse_at']=[position(i) for i in indices]
    if 'state_sequence' in scene:
        states=scene['state_sequence']
        require(scene.get('mode')=='cards' and isinstance(states,list) and 2<=len(states)<=5,
                'Timed card states need two to five card changes')
        previous=-1
        for item in states:
            require(isinstance(item,dict) and isinstance(item.get('rows'),list) and
                    len(item['rows'])==2 and all(isinstance(row,str) and row.strip() for row in item['rows']),
                    'Timed card state needs two readable rows')
            word=item.get('word')
            require(type(word)==int and word>previous,'Timed card words must be ascending')
            position(word)
            previous=word
    if 'control' in scene and not scene.get('control_disabled'):
        require(scene.get('mode')=='cards' and 'pulse_at' in scene and 'change_at' in scene,'Missing interactive cues')
        require(len(scene['rows'])==2 and len(scene.get('rows_after',scene['rows']))==2,'Expected two states')
        require(scene.get('rows_after')!=scene['rows'] or scene.get('after_screen') or len(scene['pulse_at'])>1,'Action must change the result')
    return scene

def review_frames(beat):
    """Sample the opening, the middle, the end and each directed change."""
    start,end=beat['start_frame'],beat['end_frame']
    scene=scene_timing(beat)
    frames={start,(start+end)//2,end-1}
    frames.update(n*FPS for n in range(9) if start<=n*FPS<end)
    cues=list(scene.get('pulse_at',[]))
    cues.extend(scene[k] for k in ('switch_at','reveal_at','change_at','pose_at') if k in scene)
    for key in ('first_word_at','full_reply_at'):
        if key in scene and 0<=scene[key]<len(beat['words']):
            frames.add(round(beat['words'][scene[key]]['start']*FPS))
    for effect in beat.get('effects',[]):
        if 'at' in effect:
            target=start+math.ceil(effect['at']*FPS)
            frames.update((target-1,target))
        elif 'word' in effect:
            frames.add(round(beat['words'][effect['word']]['start']*FPS))
    for cue in cues:
        target=start+math.ceil(cue*(end-start)-1e-8)
        frames.update((target-1,target))
        if cue in scene.get('pulse_at',[]): frames.add(target+4)
    return sorted(n for n in frames if start<=n<end)

def comparison_values(screen):
    """Only use a comparison the director actually supplied. Keep units and order."""
    values=re.split(r'\s+(?:vs\.?|versus)\s+|\s*→\s*',screen,flags=re.I)
    if len(values)==1:
        values=screen.splitlines()
        if len(values)==2 and '·' in values[0]:
            values[0]=values[0].partition('·')[2].strip()
    if len(values)==2 and all(re.search(r'\d',part) and len(part)<=22 for part in values):
        return [part.strip() for part in values]
    return None

def comparison_plate(canvas, values, progress=0):
    """Use a large shared scale for two observed values, independent of the prop."""
    draw=ImageDraw.Draw(canvas)
    for i,value in enumerate(values):
        y=344+i*227
        color=('#fffdf7','#f5a77e')[i]
        if i==1:
            y+=round(10*math.sin(min(1,progress*3)*math.pi))
        draw.rounded_rectangle((52,y+8,668,y+194),36,fill='#07121d')
        draw.rounded_rectangle((52,y,668,y+186),36,fill=color)
        measurement=re.search(r'\d[\d.,%:–+\-a-zA-Z]*(?:\s+\d[\d.,%:–+\-a-zA-Z]*)*',value)
        label=(value[:measurement.start()]+' '+value[measurement.end():]).strip()
        if label:
            aligned(draw,measurement[0],(76,y+8,644,y+116),96,INK,minimum=50,max_lines=1)
            aligned(draw,label,(76,y+118,644,y+173),39,INK,minimum=30,max_lines=1)
        else:
            aligned(draw,value,(77,y+12,643,y+174),94,INK,minimum=38)

@lru_cache(maxsize=1)
def illustrated_poses():
    """Slice the four authored cels, retaining their shared baseline and mouth anchors."""
    sheet=Image.open(ROOT/'rig/bit-sheet.png').convert('RGBA')
    width,height=sheet.width//2,sheet.height//2
    poses=[]
    for index,(mx,my) in enumerate(((322,261),(947,260),(301,886),(921,882))):
        x,y=(index%2)*width,(index//2)*height
        cel=sheet.crop((x,y,x+width,y+height))
        # Ignore isolated transparent edge noise when checking the visible bounds.
        cel.putalpha(cel.getchannel('A').point(lambda value:0 if value<32 else value))
        poses.append((cel,((mx-x)/width,(my-y)/height)))
    return poses

@lru_cache(maxsize=64)
def mouth_shape(viseme,smile):
    """Draw a curved lip line and a mouth interior, rather than a glowing disc."""
    w,h={'aa':(18,10),'O':(10,10),'U':(8,7),'E':(18,5),'I':(17,4),'PP':(14,0),'FF':(15,2)}.get(viseme,(15,3))
    layer=Image.new('RGBA',(240,156))
    pen=ImageDraw.Draw(layer)
    def edge(sign):
        points=[]
        for x in range(-w*4,w*4+1):
            u=x/(w*4)
            curve=1-u*u
            y=(smile*curve+sign*h*curve**.6)*4
            points.append((120+x,78+round(y)))
        return points
    upper,lower=edge(-1),edge(1)
    if h:
        pen.polygon(upper+lower[::-1],fill='#050e1e')
        if h>=5:
            pen.line([(x,y+5) for x,y in upper[len(upper)//5:-len(upper)//5]],fill='#fffdf7',width=5)
        if h>=9:
            pen.ellipse((100,90,140,109),fill='#fa947e')
    pen.line(upper,fill='#73ead6',width=7)
    if h: pen.line(lower,fill='#51bcaf',width=5)
    return layer.resize((60,39),Image.Resampling.LANCZOS)

def interaction_board(beat,progress):
    """One control, visible presses and a receipt tied to the same action."""
    scene=beat['scene']
    control=scene['control']
    pulses=scene['pulse_at']
    require(isinstance(control,str) and 0<len(control)<=16 and 1<=len(pulses)<=3,'Invalid interaction')
    require(all(a<b for a,b in zip(pulses,pulses[1:])),'Repeated press cue')
    require(scene['change_at']>=pulses[-1],'Missing outcome after action')
    changed=progress>=scene['change_at']
    rows=scene.get('rows_after',scene['rows']) if changed else scene['rows']
    im=Image.new('RGBA',(280,440))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((2,16,278,418),30,fill='#fffdf7')
    d.rounded_rectangle((96,28,184,36),4,fill='#b7cbc5')
    icon=scene.get('icon')
    if icon:
        require(icon in ('mug','box','book','chip','phone','timer','chat','target'),'Unknown interaction icon')
        image=prop_plate(icon)
        require(image is not None,'Missing interaction icon')
        image=image.crop(image.getbbox())
        image.thumbnail((70,68),Image.Resampling.LANCZOS)
        im.alpha_composite(image,((280-image.width)//2,45))
    for i,word in enumerate(rows):
        top=122+i*65
        accents=scene.get('accents_after' if changed else 'accents')
        color='#9ae4c5' if changed and word!=scene['rows'][i] else '#e2edea'
        if accents:
            palette={'red':'#ffb3a3','blue':'#afdaff','green':'#7be4af','yellow':'#ffda65','gold':GOLD,'mint':'#9ae4c5','neutral':'#e2edea'}
            require(len(accents)==2 and all(v in palette for v in accents),'Invalid card colors')
            color=palette[accents[i]]
        d.rounded_rectangle((12,top,268,top+58),15,fill=color)
        aligned(d,word,(20,top+3,260,top+55),32,'#173d35',minimum=22)
    span=(beat['end_frame']-beat['start_frame'])/FPS
    hits=[(progress-at)*span for at in pulses if progress>=at]
    pressed=hits and hits[-1]<.22
    top=281+(5 if pressed else 0)
    d.rounded_rectangle((22,288,258,358),22,fill='#17493f')
    d.rounded_rectangle((22,top,258,top+69),22,fill='#f5a77e' if pressed else '#236555')
    aligned(d,control,(31,top+4,249,top+66),35,INK if pressed else 'white',minimum=25)
    for index in range(len(pulses)):
        x=140+38*index-19*(len(pulses)-1)
        d.rounded_rectangle((x-13,372,x+13,398),6,fill='#236555' if index<len(hits) else '#b7cbc5')
        if index<len(hits):
            d.line((x-7,385,x-2,390,x+7,379),fill='white',width=4)
    if hits and hits[-1]<.4:
        radius=round(12+hits[-1]*90)
        d.ellipse((229-radius,313-radius,229+radius,313+radius),outline='#f57b46',width=4)
        d.ellipse((214,298,244,328),fill='#fffdf7',outline=INK,width=3)
    return im

def scene_graphic(b,progress,index,second):
    scene=b.get('scene',{})
    mode=scene.get('mode','single')
    if mode=='single' or ('control' not in scene and progress<scene.get('switch_at',0)):
        return graphic(b,progress,index,second)
    im=Image.new('RGBA',(280,440))
    d=ImageDraw.Draw(im)
    def place(name,x,y,size):
        plate=prop_plate(name)
        require(plate is not None,'Missing scene prop '+name)
        im.alpha_composite(plate.resize((size,size),Image.Resampling.LANCZOS),(x,y))
        if name=='phone':
            for j in range(3):
                u=(.402+j*.054)*size
                v=(.385+j*.011)*size
                radius=size*(.017+.006*math.cos(progress*22-2*j))
                d.ellipse((x+u-radius,y+v-radius,x+u+radius,y+v+radius),fill=INK)
        if name=='timer':
            pos=progress if mode!='replies' else min(progress,.25)
            angle=pos*math.pi*2
            cx=x+size//2
            cy=y+size//2
            d.line((cx,cy,cx+size*.25*math.sin(angle),cy-size*.25*math.cos(angle)),fill=GOLD,width=5)
    if mode=='cards':
        rows=scene['rows']
        if 'control' in scene and not scene.get('control_disabled'):
            return interaction_board(b,progress)
        if 'rows_after' in scene and not scene.get('control_disabled') and progress>=scene['change_at']:
            rows=scene['rows_after']
        icon=scene.get('icon')
        if icon:
            require(icon in ('mug','box','book','chip','phone','timer','chat','target'),'Unknown card icon')
            plate=prop_plate(icon)
            require(plate is not None,'Missing card icon')
            im.alpha_composite(plate.resize((90,90),Image.Resampling.LANCZOS),(95,-1))
        require(len(rows)==2 and all(isinstance(row,str) and 0<len(row)<=32 and not re.search(r'\d|\[|\]',row) for row in rows),'Invalid illustrative cards')
        font_size=32 if max(map(len,rows))>18 else 36
        for i,text in enumerate(rows):
            if i==1 and progress<scene.get('reveal_at',0):
                continue
            y=93+i*119 if icon else 25+i*155
            height=108 if icon else 137
            tint=('#fffdf7','#f5a77e')[i] if 'reveal_at' in scene else '#a5bfcd'
            if i==1 and 'reveal_at' in scene:
                # A short settle follows the spoken reveal, without moving the first row.
                elapsed=(progress-scene['reveal_at'])*(b['end_frame']-b['start_frame'])/FPS
                y+=round(14*max(0,1-elapsed/.24)**2)
            tap=False
            if i==1 and 'effects' in b:
                elapsed=progress*(b['end_frame']-b['start_frame'])/FPS
                tap=any(0<=elapsed-effect['at']<.11 for effect in b['effects'] if 'at' in effect)
            if 'rows_after' in scene and rows[i]!=scene['rows'][i]:
                tint=MINT
                y+=round(8*max(0,1-(progress-scene['change_at'])*12))
            accents=scene.get('accents_after' if rows is scene.get('rows_after') else 'accents')
            if accents:
                colors={'red':'#ff867d','blue':'#78bbff','green':'#7be4af','yellow':'#ffda65','gold':GOLD,'mint':MINT,'neutral':'#a5bfcd'}
                require(len(accents)==2 and all(a in colors for a in accents),'Invalid card colors')
                tint=colors[accents[i]]
            # A filled result surface carries the state, with a short pulse on the spoken cue.
            pulse=max((max(0,1-abs(progress-start)*12) for start in scene.get('pulse_at',[])),default=0)
            if i==1 and tap: pulse=1
            y-=round(pulse*5)
            color=tuple(bytes.fromhex(tint[1:]))
            surface=tuple(round(c*(.92+.08*pulse)) for c in color)
            d.rounded_rectangle((5,y+5,275,y+height+5),20,fill='#061321')
            d.rounded_rectangle((5,y,275,y+height),20,fill=surface)
            aligned(d,text,(18,y+10,262,y+height-10),font_size+2,INK,minimum=26,max_lines=3 if height>=137 else 2)
            if tap:
                d.ellipse((225,y+height-42,259,y+height-8),outline=GOLD,width=5)
    elif mode=='pair':
        pair=scene.get('pair',[b['prop'],scene['secondary']])
        place(pair[0],0,15,212)
        place(pair[1],115,151,165)
    else:
        which=int(progress>=.5)
        if mode=='replies':
            words=b.get('words',[])
            duration=(b['end_frame']-b['start_frame'])/FPS
            start=b['start_frame']/FPS
            first,full=.16,.29
            if words and 'first_word_at' in scene and 'full_reply_at' in scene:
                a,z=scene['first_word_at'],scene['full_reply_at']
                if type(a)==type(z)==int and 0<=a<z<len(words):
                    first=(words[a]['start']-start)/duration
                    full=(words[z]['start']-start)/duration
            switch=min(.83,max(.5,full+(1-full)*.46))
            which=int(progress>=switch)
        aligned(d,scene['names'][which],(2,0,278,53),38,MINT)
        bottom=311 if mode=='comparison' else 230
        d.rounded_rectangle((3,64,276,bottom),25,fill='#fffdf7' if not which else '#f5a77e')
        if mode=='comparison':
            text=scene['prompt']
            aligned(d,text,(15,76,265,300),36,INK,minimum=32,max_lines=5)
        else:
            text=scene['replies'][which]
            if not which:
                if progress<first: text='…'
                elif progress<full: text=text.split()[0]
            # Freeze on the first token and hold through both illustrative answers.
            progress=min(.25,.25*progress/max(first,.01))
            aligned(d,text,(14,72,266,222),36,INK,minimum=32,max_lines=4)
            place('timer',85,233,110)
    label=b['label']
    if progress>=scene.get('change_at',scene.get('switch_at',2)):
        label=scene.get('after_label',label)
    if mode=='replies':
        label='Example replies'
    aligned(d,label,(4,345,276,438),38,MINT,minimum=26,max_lines=3)
    return im

def graphic(b,progress,index,second):
    im = Image.new('RGBA',(280,440))
    d = ImageDraw.Draw(im)
    p = b['prop']
    scene=b.get('scene',{})
    if p=='quad':
        return quad_graphic(b,progress)
    y = 174+int(9*math.sin(6*progress))
    def rect(x,a,X,A,c,r=14):
        d.rounded_rectangle((x,y+a,X,y+A),r,fill=c)
    plate=prop_plate(p)
    if plate:
        label=scene.get('after_label',b['label']) if progress>=scene.get('switch_at',2) else b['label']
        if p=='slots' and progress>.65:
            plate=prop_plate('one')
            label='4 bits'
        scale=int(274+6*math.sin(progress*math.pi))
        pulses=scene.get('pulse_at',[])
        if pulses:
            require(len(pulses)<=3 and all(0<=v<=1 for v in pulses),'Invalid animation cue')
            pulse=max(max(0,1-abs(progress-v)/.12) for v in pulses)
            scale=round(235+42*pulse)
            y=174
        frame=plate.resize((scale,scale),Image.Resampling.LANCZOS)
        if p!='stack' and not pulses: frame=frame.rotate(5*math.sin(progress*math.pi*2),resample=Image.Resampling.BICUBIC)
        im.alpha_composite(frame,((280-scale)//2,y-scale//2))
        if p=='stack' and prop_plate('stack-base') is not None:
            im=Image.new('RGBA',(280,440))
            d=ImageDraw.Draw(im)
            lift=max(0,min(1,(progress-.5)*10))
            for layer,name in enumerate(('stack-base','stack-adapter0','stack-adapter1')):
                part=prop_plate(name).resize((264,264),Image.Resampling.LANCZOS)
                if layer and 'reveal_at' in scene:
                    reveal=scene['reveal_at']
                    require(0<reveal<1,'Invalid layer cue')
                    visible=layer==2 or progress>=reveal
                    if not visible:
                        part.putalpha(part.getchannel('A').point(lambda v:v//4))
                    else:
                        tint=Image.new('RGBA',part.size,MINT)
                        tint.putalpha(part.getchannel('A'))
                        part=Image.blend(part,tint,.35)
                    lift=0
                dx=round(13*lift*math.sin(progress*21+layer)) if layer else 0
                dy=round(-lift*(layer*15+5*math.sin(progress*20+layer))) if layer else 0
                im.alpha_composite(part,(8+dx,56+dy))
            layer_label=scene.get('layer_label')
            if layer_label:
                im=Image.new('RGBA',(280,440))
                d=ImageDraw.Draw(im)
                # Each independently revealed layer gets its own identity.
                for layer,top in enumerate((24,94)):
                    visible=layer==0 or progress>=scene.get('reveal_at',.5)
                    color='#9ae4c5' if visible else '#657485'
                    d.rounded_rectangle((12,top,268,top+54),16,fill=color)
                    aligned(d,layer_label if visible else '…',(20,top+1,260,top+53),33,INK,minimum=25,max_lines=1)
                d.line((140,150,140,180),fill=MINT,width=5)
                d.polygon([(128,172),(152,172),(140,190)],fill=MINT)
                d.rounded_rectangle((12,194,268,288),18,fill='#fffdf7')
                aligned(d,label,(22,196,258,286),36,INK,minimum=23)
                return im
        if p=='phone':
            # A moving loading indicator gives the opening question a visual payoff.
            for j in range(3):
                x=121+j*20
                h=4+int(4*math.sin(progress*24-j*2))
                d.ellipse((x-5,y-38-h,x+5,y-28-h),fill=INK)
        elif p=='timer':
            a=progress*math.pi*2
            d.line((140,y,140+57*math.sin(a),y-57*math.cos(a)),fill=GOLD,width=7)
    elif p in ('slots','one'):
        count = 4 if p=='slots' else 1
        if p=='slots' and progress>.65: count=1
        for j in range(4):
            top = 92-j*63
            rect(27,top,247,top+54,'#344558')
            if j<count:
                rect(27,top,247,top+45,GOLD if count==4 else MINT)
                rect(48,top+13,222,top+20,'#effffa',3)
        label = '4 bits' if count==1 else b['label']
    else:
        label = b['label']
        if p=='phone':
            rect(56,-146,224,146,'#96a8bb',29)
            rect(64,-138,216,138,INK,23)
            rect(110,-130,170,-119,'#39465f',5)
            for a in range(4): rect(85,-84+a*46,195,-55+a*46,MINT if a==int(progress*8)%4 else '#334c62')
        elif p in ('timer','target','gauge'):
            d.ellipse((32,y-108,248,y+108),fill=INK,outline=MINT,width=12)
            if p=='timer': rect(110,-133,170,-110,GOLD)
            for j in range(12):
                a = j*math.pi/6
                d.line((140+77*math.sin(a),y-77*math.cos(a),140+91*math.sin(a),y-91*math.cos(a)),fill='white',width=4)
            a = progress*math.pi*(4 if p=='timer' else 1)-1
            d.line((140,y,140+73*math.sin(a),y-73*math.cos(a)),fill=GOLD,width=12)
            d.ellipse((126,y-14,154,y+14),fill=GOLD)
        elif p in ('book','folder','chat'):
            rect(16,-85,264,94,GOLD)
            for x in (26,144):
                rect(x,-99,x+109,77,'#fff8ef')
                for j in range(4): rect(x+14,-70+31*j,x+92,-59+31*j,'#65758e',5)
            rect(130,-99,146,91,'#b47740',6)
        elif p=='stack':
            rect(23,-6,257,129,'#34475f',22)
            rect(31,2,249,120,'#17273c',18)
            for col in range(5):
                for row in range(2):
                    rect(45+col*41,19+row*44,72+col*41,41+row*44,'#8da7bb',6)
            for row in range(2):
                top=-124+row*59
                rect(45,top,235,top+48,GOLD if row==0 else MINT,13)
                for col in range(4):
                    if (col+int(progress*12))%3:
                        rect(62+col*42,top+13,88+col*42,top+33,INK,5)
        elif p in ('steps','path','signal'):
            bars=scene.get('bars',int(progress*4)+1)
            require(type(bars)==int and 0<=bars<=4,'Invalid bar count')
            for j in range(4):
                h = 38+j*49
                rect(26+j*60,107-h,70+j*60,107,MINT if j<bars else '#526477')
        else:
            for i in range(5):
                for j in (-1,1):
                    rect(130+j*103-12,-80+i*36,130+j*103+28,-64+i*36,GOLD,5)
                    rect(50+i*41,-122*j,64+i*41,-122*j+32,GOLD,5)
            rect(42,-106,238,106,'#64758a',27)
            rect(50,-98,230,98,INK,22)
            for i in range(3):
                for j in range(3):
                    rect(66+i*53,-76+j*53,107+i*53,-35+j*53,MINT if (i+j+int(progress*8))%3 else '#258e92',8)
    if progress>=scene.get('switch_at',2):
        label=scene.get('after_label',label)
    if b.get('start_frame') or not b.get('screen'):
        aligned(d,label,(4,327,276,436),42 if second else 38,MINT,minimum=26,max_lines=3)
    return im

def rate_sensor(canvas,draw,scene,progress,tilt):
    """Track the roll, then show angular rate passing from the gyro to the controller."""
    cue=scene.get('reveal_at',scene.get('pose_at',.35))
    if progress<cue:
        if tilt<=0: return
        end=255+46*tilt
        draw.arc((72,29,208,165),245,end,fill=GOLD,width=5)
        angle=math.radians(end)
        x,y=140+68*math.cos(angle),97+68*math.sin(angle)
        draw.polygon([(x+9,y+7),(x-10,y+6),(x,y-9)],fill=GOLD)
        return
    circuit=ImageDraw.Draw(canvas)
    circuit.rounded_rectangle((116,103,164,137),6,outline=GOLD,width=3)
    circuit.rectangle((119,109,132,128),fill=INK,outline=MINT,width=3)
    circuit.line((132,118,151,118),fill=MINT,width=3)
    circuit.ellipse((146,112,158,124),fill=GOLD)
    # A magnified signal path stays readable even beside the presenter.
    draw.line((116,164,52,235),fill=MINT,width=2)
    draw.line((144,155,193,235),fill=GOLD,width=2)
    draw.rounded_rectangle((4,233,93,276),7,fill=INK,outline=MINT,width=2)
    draw.rounded_rectangle((137,233,276,276),7,fill=INK,outline=GOLD,width=2)
    draw.text((48,255),'Gyro',font=font(25),fill=MINT,anchor='mm')
    draw.text((207,255),'Controller',font=font(22),fill=GOLD,anchor='mm')
    draw.line((94,255,133,255),fill=MINT,width=3)
    draw.polygon([(127,248),(137,255),(127,262)],fill=MINT)
    pulse=scene.get('pulse_at',[(cue+1)/2])[0]
    moment=min(1,max(0,(progress-pulse)*14))
    if progress>=pulse:
        x=98+30*moment
        draw.ellipse((x-5,250,x+5,260),fill='white')
    # Keep the replay above the airframe and away from the level reference.
    if progress>=pulse:
        end=310+35*moment
        draw.arc((99,42,201,144),225,end,fill=GOLD,width=5)
        angle=math.radians(end)
        x,y=150+51*math.cos(angle),93+51*math.sin(angle)
        draw.polygon([(x+7,y+8),(x-9,y+5),(x+3,y-8)],fill=GOLD)

def quad_graphic(beat,progress):
    """Composite the 3D airframe and four independently rotating blade plates."""
    scene=beat.get('scene',{})
    phase=scene.get('flight','balanced')
    switch=scene.get('switch_at',2)
    switched=progress>=switch
    if switched and scene.get('after_flight',phase)!=phase:
        phase=scene.get('after_flight',phase)
        progress=(progress-switch)/(1-switch)
    elif not switched and switch<1 and scene.get('after_flight',phase)!=phase:
        progress/=switch
    require(phase in ('assembly','spin','balanced','gust','flow','motor','controller','lift','roll'),'Unknown flight view')
    frame=Image.new('RGBA',(280,440))
    d=ImageDraw.Draw(frame)
    body=prop_plate('quad')
    blade=prop_plate('blade')
    require(body is not None and blade is not None,'Missing 3D flight plates')
    if phase in ('lift','gust','controller','roll'):
        body=prop_plate('quad-side')
        require(body is not None,'Missing 3D side view')
    airframe=body.resize((256,256),Image.Resampling.LANCZOS)
    canvas=Image.new('RGBA',(280,280))
    canvas.alpha_composite(airframe,(12,12))
    rotor=blade.resize((105,105),Image.Resampling.LANCZOS)
    locations=((71,71),(209,71),(209,209),(71,209))
    if phase in ('lift','gust','controller','roll'):
        locations=((71,94),(209,94),(209,142),(71,142))
    if phase=='balanced':
        # Trace each opposing pair briefly, leaving the controller visible.
        trace=ImageDraw.Draw(canvas)
        for a,b,color in ((0,2,GOLD),(1,3,MINT)):
            for i in (a,b):
                x,y=locations[i]
                trace.line((x,y,140+(x-140)*.46,140+(y-140)*.46),fill=color,width=5)
    for i,(x,y) in enumerate(locations):
        direction=1 if phase=='spin' or i%2==0 else -1
        turns=progress
        if phase=='roll':
            # Increase the right-hand motors during recovery, after the right side dips.
            turns+=(.4*progress-.2*progress**2)*(1 if i in (1,2) else -1)
        angle=-direction*turns*1040
        if phase=='assembly':
            angle=20+i*50
        plate=rotor.rotate(angle,resample=Image.Resampling.BILINEAR)
        if phase in ('lift','gust','controller','roll'):
            plate=plate.resize((105,38),Image.Resampling.LANCZOS)
            canvas.alpha_composite(plate,(x-52,y-19))
            continue
        canvas.alpha_composite(plate,(x-52,y-52))
        if phase in ('spin','balanced'):
            color=GOLD if direction==1 else MINT
            marks=ImageDraw.Draw(canvas)
            end=(turns*360*direction)%360
            start=end-195 if direction==1 else end
            marks.arc((x-51,y-51,x+51,y+51),start,start+195,fill=color,width=4)
            a=math.radians(end)
            tip=(x+51*math.cos(a),y+51*math.sin(a))
            marks.polygon([tip,(tip[0]-10*math.cos(a)+direction*12*math.sin(a),tip[1]-10*math.sin(a)-direction*12*math.cos(a)),
                           (tip[0]+6*math.cos(a)+direction*12*math.sin(a),tip[1]+6*math.sin(a)-direction*12*math.cos(a))],fill=color)
    if phase=='spin':
        # Reserve the corners of the moving board so spinning blades never crop.
        board=canvas.resize((198,198),Image.Resampling.LANCZOS)
        canvas=Image.new('RGBA',(280,280))
        canvas.alpha_composite(board,(41,41))
    if phase=='spin':
        # Clockwise rotors give the body a counter-clockwise reaction.
        canvas=canvas.rotate(360*progress,resample=Image.Resampling.BILINEAR)
        # Highlight the direction of the frame separately from the rotor arrows.
        marks=ImageDraw.Draw(canvas)
        marks.arc((7,7,273,273),205,315,fill='white',width=4)
        marks.polygon([(17,91),(16,70),(32,78)],fill='white')
    if phase in ('gust','controller','roll'):
        # A frontal view makes roll distinct from yaw. Hold the dip until correction.
        tilt=min(1,progress*3) if phase=='gust' else 1-progress if phase=='roll' else 1
        if phase=='controller':
            circuit=ImageDraw.Draw(canvas)
            circuit.rounded_rectangle((118,104,162,137),6,outline=GOLD,width=3)
            for x,y in (locations[1],locations[2]):
                fraction=(progress*3)%1
                junction=(178,108 if y<120 else 133)
                circuit.line(((140,120),junction,(x,y)),fill=GOLD,width=3)
                circuit.rounded_rectangle((junction[0]-9,junction[1]-6,junction[0]+9,junction[1]+6),3,fill=INK,outline=MINT,width=3)
                if fraction<.5:
                    px=140+(junction[0]-140)*fraction*2
                    py=120+(junction[1]-120)*fraction*2
                else:
                    px=junction[0]+(x-junction[0])*(fraction*2-1)
                    py=junction[1]+(y-junction[1])*(fraction*2-1)
                circuit.ellipse((px-6,py-6,px+6,py+6),fill=MINT)
            for x,y in (locations[1],locations[2]):
                circuit.ellipse((x-15,y-15,x+15,y+15),outline=MINT,width=3)
            d.line((178,131,200,78),fill=MINT,width=2)
            d.text((200,68),'ESC',font=font(25),fill=MINT,anchor='mm')
            d.line((122,140,88,84),fill=GOLD,width=2)
            d.text((82,69),'Controller',font=font(21),fill=GOLD,anchor='mm')
        if phase in ('gust','controller','roll'):
            # A single line through the two motor pairs carries the tilt between shots.
            axis=ImageDraw.Draw(canvas)
            axis.line((66,118,214,118),fill=GOLD,width=4)
            for x in (66,214):
                axis.ellipse((x-6,112,x+6,124),fill=GOLD)
        canvas=canvas.rotate(-17*tilt,resample=Image.Resampling.BILINEAR)
        d.line((4,176,276,176),fill='#9eb5ca',width=2)
        if phase=='gust':
            for i in range(3):
                y=48+i*26
                x=round(24*progress)
                d.line((x,y,x+54,y),fill=MINT,width=4)
                d.polygon([(x+52,y-7),(x+66,y),(x+52,y+7)],fill=MINT)
            rate_sensor(canvas,d,scene,progress,tilt)
        if phase=='roll':
            for x in (55,225):
                y=round(172+tilt*(26 if x>140 else -26))
                end=y-48-(round(76*tilt) if x>140 else 0)
                d.line((x,y,x,end),fill=GOLD,width=6)
                d.polygon([(x-9,end),(x+9,end),(x,end-13)],fill=GOLD)
    if phase=='flow':
        for x in range(12,280,28):
            for y in range(30,290,36):
                shift=round(36*progress)
                d.ellipse((x-shift,y,x+5-shift,y+5),fill='#94c2d7')
        d.line((48,25,222,25),fill=MINT,width=5)
        d.polygon([(216,16),(216,34),(233,25)],fill=MINT)
        sensor=ImageDraw.Draw(canvas)
        sensor.rounded_rectangle((106,120,174,164),8,fill=INK,outline=GOLD,width=2)
        sensor.ellipse((112,129,137,154),outline=MINT,width=4)
        sensor.rectangle((146,130,166,151),outline=GOLD,width=3)
        sensor.line((124,150,61,266),fill=MINT,width=3)
        sensor.line((156,150,221,266),fill=GOLD,width=3)
        for x,name,color in ((60,'Camera',MINT),(218,'Range',GOLD)):
            d.rounded_rectangle((x-56,300,x+56,333),6,fill=INK)
            d.text((x,316),name,font=font(23),fill=color,anchor='mm')
    if phase=='lift':
        # A low angle separates downward airflow from upward force on the frame.
        height=178-round(42*progress)
        for x in (40,90,190,240):
            y=height+50+round(25*progress)
            d.line((x,height+25,x,y),fill=MINT,width=5)
            d.polygon([(x-9,y),(x+9,y),(x,y+14)],fill=MINT)
        d.line((140,height,140,height-62),fill=GOLD,width=8)
        d.polygon([(125,height-60),(155,height-60),(140,height-80)],fill=GOLD)
        frame.alpha_composite(canvas,(0,height-140))
    if phase=='motor':
        focus=locations[0]
        ImageDraw.Draw(canvas).ellipse((focus[0]-31,focus[1]-31,focus[0]+31,focus[1]+31),outline=GOLD,width=6)
    if phase!='lift':
        frame.alpha_composite(canvas,(0,34))
    label=scene.get('after_label',beat['label']) if switched else beat['label']
    if beat['start_frame'] or not beat.get('screen'):
        aligned(d,label,(4,327,276,436),38,MINT)
    return frame

class Film:
    def __init__(self,folder,cut=1):
        self.folder=folder
        self.cut=cut
        self.beats=load(folder/'storyboard.json')
        story=load(folder/'story.json') if (folder/'story.json').is_file() else {}
        self.title=story.get('title','')
        self.series=story.get('series','')
        self.store_card=story.get('discovery',False)
        self.store_qr=None
        if self.store_card and story.get('store_url'):
            import io, subprocess
            raw=subprocess.check_output(['node',ROOT/'visual/store-qr.mjs',story['store_url']],timeout=10)
            self.store_qr=Image.open(io.BytesIO(raw)).convert('RGB').resize((246,246),Image.Resampling.NEAREST)
        choices=[name for name in ('night','loft','ridge') if (ROOT/'rig'/(name+'.png')).is_file()]
        setting=story.get('setting')
        if setting not in choices:
            key=story.get('topic',self.title).casefold().encode()
            setting=choices[hashlib.sha256(key).digest()[0]%len(choices)]
        timing(self.beats)
        for beat in self.beats:
            beat['setting']=setting
            beat['scene']=scene_timing(beat)
            if 'rows_after' in beat['scene']:
                require(beat['scene'].get('mode')=='cards' and 'change_at' in beat['scene'],'Missing card change cue')
        self.timeline=load(folder/'timing.json')
        self.captions=self.timeline['captions']
        self.subtitles=subtitle_layer.layer(self.timeline,self.beats[-1]['end_frame'])
        self.anchors=load(folder/'anchors.json')
        self.poses=[Image.open(folder/f'pose{i}.png').convert('RGBA') for i in range(10)]
        self.actions=load(ROOT/'rig/action.json') if (ROOT/'rig/action.json').exists() else {}
        self.illustration=illustrated_poses() if (ROOT/'rig/bit-sheet.png').is_file() else None
        self.base = self.poses[0].getbbox()
        self.opening_crop=None
        opening=self.beats[0]
        if cinema.camera(0,opening,len(self.beats)) in ('macro','insert') and opening['scene'].get('mode','single')=='single':
            # A stable crop over the whole shot keeps rotating graphics from
            # changing scale as their silhouette changes.
            bounds=[scene_graphic(opening,k/12,0,cut==2).getbbox() for k in range(12)]
            bounds=[box for box in bounds if box]
            if bounds:
                self.opening_crop=(max(0,min(box[0] for box in bounds)-9),max(0,min(box[1] for box in bounds)-9),
                                   min(280,max(box[2] for box in bounds)+9),min(440,max(box[3] for box in bounds)+9))

    def frame(self,i,n):
        b=self.beats[i]
        t=n/FPS
        elapsed=t-b['start_frame']/FPS
        p=(n-b['start_frame'])/(b['end_frame']-b['start_frame'])
        canvas,mode=cinema.stage(i,b,p,len(self.beats))
        scene=b.get('scene',{})
        headline=b['screen']
        # A switch can introduce the cards before their contents change.
        if p>=scene.get('change_at',scene.get('switch_at',2)):
            headline=scene.get('after_screen',headline)
        values=comparison_values(headline) if scene.get('mode')=='cards' else None
        if values and i==0 and self.title and not scene.get('show_actor'):
            aligned(ImageDraw.Draw(canvas),self.title,(34,45,686,284),66,minimum=38)
            comparison_plate(canvas,values,p)
            if '·' in headline:
                aligned(ImageDraw.Draw(canvas),headline.partition('·')[0],(70,770,650,888),44,MINT,minimum=32)
            if self.subtitles: self.subtitles.paste(canvas,n)
            return canvas
        if values and i==0 and scene.get('show_actor'):
            # The spoken reaction needs the actor and status, with the time
            # comparison still visible in the space above the demonstration.
            heading=ImageDraw.Draw(canvas)
            aligned(heading,self.title,(32,32,688,150),48,minimum=34)
            for pos,value in enumerate(values):
                left=28+pos*342
                heading.rounded_rectangle((left,166,left+322,290),20,fill=('#fffdf7','#f5a77e')[pos])
                aligned(heading,value,(left+10,172,left+312,284),49,INK,minimum=31)
        else:
            opening_title=self.title if i==0 else ''
            if i==0 and scene.get('mode')=='cards':
                headline=opening_title or headline
                opening_title=''
            cinema.title(canvas,headline,mode,aligned,font,opening_title=opening_title,series=self.series)
        actor,object_layout=cinema.layout(mode,p)
        d=ImageDraw.Draw(canvas)
        if actor:
            cx,cy,size=actor
            poses=b.get('scene',{}).get('poses',[i%6,(i+2)%6])
            moment=scene.get('pose_at',scene.get('change_at',scene.get('reveal_at',.52)))
            pose=poses[int(p>=moment)]
            if object_layout and p>=moment:
                pose=1 if mode=='reverse' else 4
            if mode=='presenter' and 'poses' not in scene:
                pose=3 if p<.52 else 2
            if i==len(self.beats)-1 and mode=='presenter':
                cy-=68
                size=round(size*.83)
            anchor=self.anchors[str(pose)]
            plate=self.poses[pose]
            if self.illustration:
                expression=3 if pose in (3,5) else 1 if pose in (0,4) else 2 if pose==1 else 0
                plate,anchor=self.illustration[expression]
                size=round(size*(.7 if mode=='presenter' else .84))
            elif self.actions:
                # Hold a gesture through the phrase instead of looping it twice per shot.
                phase=(p-moment)*(b['end_frame']-b['start_frame'])/FPS
                step=0 if phase<-.32 else 1 if phase<0 else 3 if phase<.22 else 4
                if int(elapsed*FPS)%83 in (40,41): step=2
                key=f'action{pose}-{step}'
                anchor=self.actions[key]
                plate=prop_plate(key)
            actor=plate.resize((size,size),Image.Resampling.BILINEAR)
            reaction=max(0,1-abs(p-moment)*10)
            angle=1.2*math.sin(elapsed*2)+2.4*reaction
            if mode=='reverse': angle*=-1
            actor=actor.rotate(angle,resample=Image.Resampling.BILINEAR)
            bbox=actor.getbbox()
            x=cx-size//2
            baseline=cy+round(size*.33)
            y=baseline-round(size*(578/627 if self.illustration else 448/540))
            require(x+bbox[0]>=10 and x+bbox[2]<=710 and y+bbox[1]>=302 and y+bbox[3]<=938,'Host outside safe area')
            if object_layout:
                require((x+bbox[2]<=387 if mode=='wide' else x+bbox[0]>=331),'Host outside shot')
            shadow=cinema.contact_shadow()
            canvas.paste('#050910',(cx-140,baseline-35,cx+140,baseline+35),shadow)
            canvas.paste(actor,(x,y),actor)
            ax,ay=anchor
            r=math.radians(angle)
            mx=x+size*(.5+(ax-.5)*math.cos(r)+(ay-.5)*math.sin(r))
            my=y+size*(.5+(ay-.5)*math.cos(r)-(ax-.5)*math.sin(r))
            v=next((v['text'] for v in b['visemes'] if v['start']<=t<v['end']),'PP')
            scale=size/490
            smile=4 if b.get('delivery')=='invitation' or i==len(self.beats)-1 else 2
            if self.illustration:
                # Keep the drawn smile at rest. During speech, animate the visor
                # inside the same face anchor, without moving the eyes.
                scale*=1.25
                d.ellipse((mx-17*scale,my-10*scale,mx+17*scale,my+11*scale),fill='#061530')
            lips=mouth_shape(v,smile).resize((round(74*scale),round(48*scale)),Image.Resampling.LANCZOS)
            lips=lips.rotate(angle,resample=Image.Resampling.BILINEAR)
            canvas.paste(lips,(round(mx-lips.width/2),round(my-lips.height/2)),lips)
        if object_layout:
            cx,cy,scale=object_layout
            prop=scene_graphic(b,p,i,self.cut==2)
            if i==0 and self.opening_crop:
                prop=prop.crop(self.opening_crop)
                scale=min(620/prop.width,574/prop.height)*(0.95+.05*p)
            elif scene.get('control') and not actor:
                scale=1.44
            prop=prop.resize((int(prop.width*scale),int(prop.height*scale)),Image.Resampling.LANCZOS)
            x,y=cx-prop.width//2,cy-prop.height//2
            require(x>=14 and x+prop.width<=706 and y>=284 and y+prop.height<=965,'Prop outside safe area')
            canvas.paste(prop,(x,y),prop)
        if i==len(self.beats)-1 and mode=='presenter':
            d.rounded_rectangle((60,790,660,903),32,fill='#f5a77e')
            if self.store_qr:
                canvas.paste(self.store_qr,(237,525))
            aligned(d,'Download the app from Play Store.' if self.store_card else 'Download the app',(76,802,644,892),48,'#173d35',minimum=30,max_lines=2)
        if self.subtitles:
            self.subtitles.paste(canvas,n)
        else:
            c=next((c for c in self.captions if c['start']<=t<c['end']),None)
            cinema.captions(canvas,c,t,font,b['words'])
        return canvas

    def board(self):
        out=self.folder
        sheet=Image.new('RGB',(5*270,2*270),INK)
        for i,pose in enumerate([plate for plate,_ in self.illustration] if self.illustration else self.poses):
            small=pose.resize((270,270))
            sheet.paste(small,(i%5*270,i//5*270),small)
        sheet.save(out/'character.png')
        board=Image.new('RGB',(360*len(self.beats),640),INK)
        for i,b in enumerate(self.beats):
            img=self.frame(i,b['start_frame']+int((b['end_frame']-b['start_frame'])*.32))
            board.paste(img.resize((360,640)),(360*i,0))
        board.save(out/f'board{self.cut}.png')
        motion=Image.new('RGB',(260*len(self.beats),3*462),INK)
        evidence=[]
        for i,b in enumerate(self.beats):
            for j,position in enumerate((.15,.43,.92)):
                n=b['start_frame']+int((b['end_frame']-b['start_frame'])*position)
                frame=self.frame(i,n)
                motion.paste(frame.resize((260,462)),(260*i,462*j))
                evidence.append({'shot':i+1,'frame':n,'caption':next((c['text'] for c in self.captions if c['start']<=n/FPS<c['end']),'')})
        motion.save(out/'motion.png')
        save(out/'motion.json',evidence)
        self.encode(out/'performance.mp4',limit=min(FPS*6,self.beats[-1]['end_frame']))

    def proof(self):
        """Show the editor exact boundary frames in addition to the motion grid."""
        images=[]
        manifest=[]
        for i,beat in enumerate(self.beats):
            for n in review_frames(beat):
                frame=self.frame(i,n)
                path=self.folder/f'preview-{self.cut}-{n:04}.jpg'
                frame.resize((320,569)).save(path,quality=92)
                images.append(path)
                manifest.append(dict(shot=i,frame=n,time=round(n/FPS,3),
                                     caption=next((c['text'] for c in self.captions if c['start']<=n/FPS<c['end']),'')))
        return manifest,images

    def encode(self,output,limit=None,progress=None):
        nframes = limit or self.beats[-1]['end_frame']
        args=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','720x1280','-r',str(FPS),'-i','pipe:0',
              '-i',str(self.folder/'master.wav' if (self.folder/'master.wav').exists() else self.folder/'mix.wav' if (self.folder/'mix.wav').exists() else self.folder/'narration.wav'),'-t',str(nframes/FPS),'-c:v','libx264','-threads','2','-preset','veryfast','-crf','18',
              '-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',str(output)]
        with subprocess.Popen(args,stdin=subprocess.PIPE) as process:
            for i,b in enumerate(self.beats):
                if progress: progress(i,len(self.beats))
                for n in range(b['start_frame'],min(nframes,b['end_frame'])):
                    process.stdin.write(self.frame(i,n).tobytes())
            process.stdin.close()
            require(process.wait(timeout=60)==0,'FFmpeg failed')

def check(folder,cut):
    movie=folder/f'cut{cut}.mp4'
    probe=json.loads(command('ffprobe','-v','error','-show_streams','-of','json',movie))
    v,a=probe['streams']
    require((v['codec_name'],v['width'],v['height'],v['r_frame_rate'],a['codec_name'])==('h264',W,H,f'{FPS}/1','aac'),'Incorrect output format')
    require(float(v['duration'])<60 and abs(float(v['duration'])-float(a['duration']))<.06,'Duration or sync failure')
    # Decode the actual AAC stream and compare its start and duration with the mix.
    pcm=command('ffmpeg','-v','error','-xerror','-i',movie,'-map','0:a:0','-f','s16le','-ac','1','-ar',str(RATE),'-')
    samples=np.frombuffer(pcm,dtype='<i2').astype(float)
    active=np.flatnonzero(abs(samples)>200)
    audio=load(folder/'audio.json')
    effects=audio.get('sfx') or []
    lead=active[0]/RATE if active.size else -1
    if effects and effects[0]['at']<.2:
        require(abs(lead-effects[0]['at'])<.025,'Opening tap out of sync')
        lead=load(folder/'mix-check.json')['narration']['lead_in']
    require(.2<=lead<=.4,'Opening narration out of bounds')
    require(abs(len(samples)/RATE-float(v['duration']))<.06,'Truncated audio stream')
    with wave.open(str(folder/('master.wav' if (folder/'master.wav').exists() else 'mix.wav'))) as source:
        reference=np.frombuffer(source.readframes(source.getnframes()),dtype='<i2').astype(float)
    duration=min(len(reference),len(samples))
    similarity=float(np.corrcoef(reference[:duration],samples[:duration])[0,1])
    require(np.isfinite(similarity) and similarity>.98,'Encoded audio differs from the checked mix')
    require(np.max(abs(samples))<32767,'Clipping in encoded audio')
    audio_evidence={'mix_similarity':round(similarity,5),'peak_db':round(20*math.log10(abs(samples).max()/32768),2),
                    'rms_db':round(20*math.log10(np.sqrt(np.mean(samples**2))/32768),2)}
    command('ffmpeg','-v','error','-xerror','-i',movie,'-f','null','-')
    command('ffmpeg','-v','error','-xerror','-i',folder/'narration.mp3','-f','null','-')
    beats=load(folder/'storyboard.json')
    frames={n for b in beats for n in review_frames(b)}
    frames.update(range(0,min(5*FPS,beats[-1]['end_frame']),FPS))
    frames.update(min(beats[-1]['end_frame']-1,int(c['start']*FPS)+1) for c in load(folder/'timing.json')['captions'])
    for beat in beats:
        if beat['prop']=='stack' or beat.get('scene',{}).get('mode')=='replies':
            frames.update(beat['start_frame']+int((beat['end_frame']-beat['start_frame'])*v) for v in (.2,.47,.75))
    review=folder/f'frames{cut}'
    review.mkdir(exist_ok=True)
    import av
    with av.open(str(movie)) as container:
        for n,frame in enumerate(container.decode(video=0)):
            require(frame.to_ndarray(format='gray').std()>10,'Blank frame '+str(n))
            if n in frames:
                frame.to_image().resize((360,640)).save(review/f'{n:04}.jpg',quality=93)
                frames.remove(n)
    require(not frames and n+1==beats[-1]['end_frame'],'Missing scene frames')
    timeline=load(folder/'timing.json')
    subtitles=subtitle_layer.layer(timeline,n+1)
    caption_qa=dict(subtitles.report) if subtitles else {'engine':'legacy'}
    caption_qa['peak_characters_per_second']=round(max(len(c['text'])/(c['end']-c['start']) for c in timeline['captions']),2)
    save(folder/f'checks{cut}.json',{'format':'720x1280 H.264/AAC','fps':FPS,'duration':float(v['duration']),'frames':n+1,'audio_duration':float(a['duration']),'blank_frames':0,'audio_lead':round(lead,3),'sfx':effects,'audio_evidence':audio_evidence,'safe_zones':ZONES,'subtitles':caption_qa,'review':'needs_visual_review'})
