"""Shot direction, parallax and staging for the workshop."""
from media import *
from functools import lru_cache

@lru_cache(maxsize=6)
def set_plate(diagram=False,setting='night'):
    plate=Image.open(ROOT/'rig'/(setting+'.png')).convert('RGB').resize((820,1458),Image.Resampling.LANCZOS)
    if diagram:
        plate=Image.blend(plate.filter(ImageFilter.GaussianBlur(12)),Image.new('RGB',plate.size,'#0c2330'),.62)
    return plate

@lru_cache(maxsize=1)
def vignette():
    y,x=np.mgrid[:H,:W]
    top=np.clip((330-y)/190,0,1)
    bottom=np.clip((y-880)/220,0,1)
    center=np.exp(-((x-360)/330)**2-((y-602)/375)**2)
    opacity=np.maximum(np.maximum(top*.75,bottom*.89),center*.39)
    return Image.fromarray((opacity*255).astype('uint8'))

@lru_cache(maxsize=1)
def contact_shadow():
    shadow=Image.new('L',(280,70))
    ImageDraw.Draw(shadow).ellipse((32,26,248,46),fill=180)
    return shadow.filter(ImageFilter.GaussianBlur(10))

def camera(i,b,total):
    explicit=b.get('camera_mode')
    if explicit in ('macro','presenter','wide','reverse','insert'): return explicit
    if i==0: return 'macro'
    if i==total-1: return 'presenter'
    if b.get('scene',{}).get('mode') in ('replies','comparison'): return 'insert'
    return ('wide','reverse','macro','wide','reverse')[i%5]

def stage(i,b,p,total):
    mode=camera(i,b,total)
    x=round(48+32*math.sin(i*1.5+p*1.2))
    y=round(90+55*math.cos(i+p*1.7))
    canvas=set_plate(mode in ('insert','macro'),b.get('setting','night')).crop((x,y,x+W,y+H))
    canvas.paste(INK,(0,0,W,H),vignette())
    return canvas,mode

def layout(mode,p):
    # x and y center, scale, offset for host and prop respectively
    if mode=='macro':
        return None,(360,615,1.36+.12*p)
    if mode=='insert':
        return None,(360,613,1.46)
    if mode=='presenter':
        return (355,638,690+int(p*24)),None
    if mode=='reverse':
        return (512,627,454+int(p*32)),(175,601,1.03)
    return (208,626,478+int(p*26)),(536,604,1.06)

def captions(canvas,caption,elapsed,font,timed):
    d=ImageDraw.Draw(canvas)
    if caption:
        f=font(49)
        words=caption['text'].split()
        rows=[[]]
        for word in words:
            if f.getlength(' '.join(rows[-1]+[word]))>610 and rows[-1]: rows.append([])
            rows[-1].append(word)
        if len(rows)>2 or any(f.getlength(' '.join(row))>620 for row in rows):
            f=font(40)
            rows=[words[:(len(words)+1)//2],words[(len(words)+1)//2:]]
        require(all(f.getlength(' '.join(row))<=632 for row in rows),'Caption too long')
        boundaries=[item['start'] for item in timed if caption['start']-.001<=item['start']<caption['end']-.001]
        current=max(0,min(len(words)-1,sum(t<=elapsed for t in boundaries)-1))
        index=0
        for j,row in enumerate(rows):
            line=' '.join(row)
            x=360-f.getlength(line)/2
            y=1024+(j-(len(rows)-1)/2)*59
            for word in row:
                d.text((x,y),word,font=f,fill=GOLD if current==index else 'white',stroke_width=3,stroke_fill='#08162a',anchor='lm')
                x+=f.getlength(word+' ')
                index+=1

def title(canvas,screen,mode,aligned,font,opening_title='',series=''):
    d=ImageDraw.Draw(canvas)
    if opening_title and opening_title.casefold()!=screen.casefold():
        aligned(d,opening_title,(36,40,684,172),56,'#fffdf7',minimum=36)
        aligned(d,screen,(38,176,682,288),52,'#f5a77e',minimum=32)
        return
    elif series:
        aligned(d,series,(30,37,690,110),32,'#ffd79a',minimum=26)
    aligned(d,screen,(38,130 if opening_title or series else 100,682,294),80 if mode=='macro' else 69)
