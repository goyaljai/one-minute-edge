"""Build chronological, labelled 360px evidence from a render or lossless preview frames."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont
from jobs import read, write
from display import display_bindings


def events(scene,placements=None):
    """Offsets include early hook, end of transition, action boundaries and result hold."""
    n=scene["duration"]
    offsets=[e["offset"] for e in scene["events"]]
    a=offsets[1] if len(offsets)>1 else n//4
    b=offsets[2] if len(offsets)>2 else max(a+1,n//2)
    value=[min(8,n-1),max(0,a-1),a+4,(a+b)//2,b+10,max(b+12,offsets[-1]+6),n-5]
    if (placements or {}).get("views",{}).get(scene["id"])=="queue":
        # Match motion/queue.mjs. At most nine frames per scene in preflight.
        count=min(4,(b-a)//9)
        arrivals=[a+(b-a)*i//count for i in range(1,count+1)]
        value=[0,a-1,a+4,*arrivals,offsets[-1],n-1]
    row=(placements or {}).get("observations",{}).get(scene["id"])
    if row and row["kind"]=="rotation":
        cues={e["action"]:e["offset"] for e in scene["events"]}
        for track in row["tracks"]:
            first,last=cues[track["start"]],cues[track["end"]]
            value.extend(first+(last-first)*k//4 for k in range(1,5))
    if scene.get("preview")=="hook":
        value=[0,12,22,35,49,59,n-4]
    return sorted(set(scene["start"]+min(n-1,max(0,k)) for k in value))


def index_for(movie,placements):
    return [dict(sceneId=s["id"],frames=events(s,placements),line=s["line"],tag=s["tag"],layout=s["layout"],
                 claimIds=s["claimIds"],**display_bindings(s,i,placements))
            for i,s in enumerate(movie["scenes"])]


def decode(movie, index, folder):
    """Decode one stream without a seek approximation, once per input revision."""
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    nums=sorted(set(n for row in index for n in row["frames"]))
    sel="+".join("eq(n\\,"+str(n)+")" for n in nums)
    ff=["ffmpeg","-hide_banner","-v","error","-xerror","-nostdin","-threads","1","-filter_threads","1",
        "-i",str(movie),"-map","0:v:0","-vf","select="+sel+",scale=360:640:flags=lanczos",
        "-fps_mode","passthrough","-pix_fmt","rgb24","-threads","1","-f","rawvideo","-"]
    out=subprocess.run(ff,capture_output=True,timeout=200,check=True).stdout
    size=360*640*3
    if len(out)!=size*len(nums):
        raise ValueError("Reviewer is missing actual frames")
    paths={}
    for i,n in enumerate(nums):
        p=folder/f"{n}.png"
        Image.frombytes("RGB",(360,640),out[i*size:(i+1)*size]).save(p,compress_level=1)
        paths[n]=p
    return paths


def sheets(index,paths,folder):
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    items=[(i+1,f) for i,row in enumerate(index) for f in row["frames"]]
    pages=[]
    pixel_hash=sha256()
    per_scene={}
    for k in range(0,len(items),12):
        rows=items[k:k+12]
        sheet=Image.new("RGB",(1440,640*((len(rows)+3)//4)),"#191b20")
        for j,(i,f) in enumerate(rows):
            with Image.open(paths[f]) as src:
                im=src.convert("RGB").resize((360,640),Image.Resampling.LANCZOS)
            data=im.tobytes()
            pixel_hash.update(data)
            per_scene.setdefault(index[i-1]["sceneId"],sha256()).update(data)
            # Reference numbers outside the content area. Originals on disk are unmarked.
            draw=ImageDraw.Draw(im)
            draw.rectangle((0,0,145,26),fill="#07090e")
            draw.text((6,2),f"S{i}    f{f}",font=ImageFont.load_default(size=18),fill="white")
            sheet.paste(im,((j%4)*360,(j//4)*640))
        page=folder/f"sheet-{1+k//12:02d}.jpg"
        sheet.save(page,quality=93,subsampling=0)
        pages.append(page)
    stamp=dict(pixels=pixel_hash.hexdigest(),scenes={s:h.hexdigest() for s,h in per_scene.items()})
    write(folder/"pixels.json",stamp)
    write(folder/"index.json",index)
    return pages,stamp


def material(job,folder):
    m=read(job/"scenes.json")
    index=index_for(m,read(job/"placements.json") if (job/"placements.json").exists() else {})
    video=job/"video.mp4"
    token=sha256(video.read_bytes()+json.dumps(index,sort_keys=True).encode()).hexdigest()
    marker=folder/"decoded.json"
    if marker.exists() and read(marker)["token"]==token:
        files=[folder/"frames"/f"{n}.png" for r in index for n in r["frames"]]
        if all(x.is_file() for x in files):
            return index,{int(p.stem):p for p in files}
    paths=decode(video,index,folder/"frames")
    write(marker,dict(token=token))
    return index,paths
