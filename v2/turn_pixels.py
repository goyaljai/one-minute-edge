"""Register the approved silhouette against the decoded film in its parent's coordinates.

Unlike the instrument tracker, no marker colour or two-ended axis is assumed. The
browser supplies only the location and basis of the parent. A phase declaration
alone cannot tell us whether a blade moved in the exported pixels.
"""
from math import cos, sin, radians, hypot

from PIL import Image, ImageFilter, ImageChops, ImageStat

from jobs import read
from rotation import angle, window


def ambiguous_period(image,pivot,peak):
    """Detect repeating artwork that could appear to turn the other way at 30 fps.

    If two consecutive phases can be mistaken for a shorter reverse movement,
    their angular separation is at most twice the peak step. Look for a return
    to the original appearance *after* a visible change inside that interval.
    """
    source=image.convert("RGBa").resize((205,168),Image.Resampling.LANCZOS)
    center=pivot["x"]/2,pivot["y"]/2
    peak_change=0
    for n in range(1,int(4*peak)+1):
        turned=source.rotate(n/2,resample=Image.Resampling.BILINEAR,center=center)
        change=sum(ImageStat.Stat(ImageChops.difference(source,turned)).sum)
        if peak_change>8000 and change<.55*peak_change:
            return n/2
        peak_change=max(peak_change,change)
    return None


def check_speed(folder,scene,binding,parts):
    cues={e["action"]:e["offset"] for e in scene["events"]}
    names={p["name"]:i for i,p in enumerate(parts)}
    for track in binding["tracks"]:
        name=track["part"]
        if name not in names or not (anchor:=parts[names[name]].get("anchor")):
            continue
        start,end=window(track,cues)
        peak=track["degrees"]*(1.5 if track["mode"]=="turn" else 1)/(end-start)
        with Image.open(folder/f"{names[name]}.png") as image:
            if ambiguous_period(image,anchor,peak):
                yield f"{name}: repeating silhouette can appear to reverse. Slow it down or add one distinctive marker."


def template(path,pivot):
    """Sample opaque interior pixels outside the hub, evenly across the layer."""
    with Image.open(path) as image:
        rgba=image.convert("RGBA")
    if rgba.size!=(410,336):
        raise ValueError("Unexpected rotation artwork size")
    alpha=rgba.getchannel("A").filter(ImageFilter.MinFilter(3))
    x0,y0,x1,y1=alpha.getbbox() or (0,0,0,0)
    points=[]
    for y in range(y0,y1,2):
        for x in range(x0,x1,2):
            u,v=x+.5-pivot["x"],y+.5-pivot["y"]
            if alpha.getpixel((x,y))>=185 and hypot(u,v)>10:
                points.append((u,v,*rgba.getpixel((x,y))[:3]))
    if len(points)<10:
        raise ValueError("Moving layer too fine or transparent for independent tracking")
    count=min(144,len(points))
    return [points[i*len(points)//count] for i in range(count)]


def score(image,points,basis,local_angle):
    """Mean capped channel error, with the subject positioned by the parent alone."""
    px=image.load()
    width,height=image.size
    ratio=width/1080
    cx,cy=[coord*ratio for coord in basis["parentPivot"]]
    scale=basis["scale"]*ratio
    theta=radians(basis["body"]+local_angle)
    a,b=cos(theta)*scale,sin(theta)*scale
    total=0
    for x,y,r,g,blue in points:
        u,v=int(cx+x*a-y*b),int(cy+x*b+y*a)
        if not (0<=u<width and 0<=v<height):
            total+=255
            continue
        red,green,c=px[u,v]
        total+=min(255,abs(red-r)+abs(green-g)+abs(c-blue))
    return total/(3*len(points))


def examine_part(image,points,basis,target):
    fit=score(image,points,basis,target)
    stationary=score(image,points,basis,0)
    opposite=score(image,points,basis,-target)
    # A symmetric blade can have several equally good orientations. Check the
    # requested one against an independent sweep instead of choosing an end.
    best=min(score(image,points,basis,deg) for deg in range(0,360,12))
    return fit<=40 and fit<=best+11,stationary-fit,opposite-fit


def measure(job,movie,rows,stream,bindings):
    if len(rows)!=movie["frames"]:
        raise ValueError("Missing per-frame basis for local rotation")
    by_frame={}
    tracks={}
    templates={}
    stats={}
    failures=[]
    for scene in movie["scenes"]:
        sid=scene["id"]
        if sid not in bindings:
            continue
        binding=bindings[sid]
        folder=job/"assets"/binding["slot"]
        parts=read(folder/"animation.json")
        for error in check_speed(folder,scene,binding,parts):
            failures.append(dict(id=sid,issue=error))
        live={item["part"]:item for item in binding["tracks"]}
        cues={event["action"]:event["offset"] for event in scene["events"]}
        for index,part in enumerate(parts):
            if not (anchor:=part.get("anchor")):
                continue
            name=part["name"]
            key=sid,name
            source=(folder,index)
            if source not in templates:
                templates[source]=template(folder/f"{index}.png",anchor)
            tracks[key]=(live.get(name),cues,templates[source])
            stats.setdefault(sid,{})[name]=dict(samples=0,registered=0,moving=0,beatsStatic=0,beatsReverse=0)
        if not live or not live.keys()<=stats.get(sid,{}).keys():
            raise ValueError("Missing artwork for local rotation")
        # Ignore the initial cut and fade. Inspect the intervening action AND the hold.
        for offset in range(10,scene["duration"]-4):
            by_frame[scene["start"]+offset]=sid,offset
    for n,(row,image) in enumerate(zip(rows,stream,strict=True)):
        if row["frame"]!=n:
            raise ValueError("Unexpected optical sample order")
        if n not in by_frame:
            continue
        sid,frame=by_frame[n]
        for name,record in stats[sid].items():
            track,cues,points=tracks[sid,name]
            record["samples"]+=1
            basis=row.get("rotations",{}).get(name)
            if not basis:
                continue
            target=angle(track,cues,frame) if track else 0
            registered,static,reverse=examine_part(image,points,basis,target)
            record["registered"]+=int(registered)
            if track:
                start,end=window(track,cues)
                if start<frame and (frame<=end or track["after"]=="continue"):
                    record["moving"]+=1
                    record["beatsStatic"]+=int(registered and static>5)
                    record["beatsReverse"]+=int(registered and reverse>5)
    for sid,items in stats.items():
        for name,r in items.items():
            if not r["samples"] or r["registered"]<.9*r["samples"]:
                failures.append(dict(id=sid,issue=f"{name}: rendered layer does not follow its local pivot"))
            if tracks[sid,name][0] and (r["moving"]<6 or min(r["beatsStatic"],r["beatsReverse"])<.25*r["moving"]):
                failures.append(dict(id=sid,issue=f"{name}: pixels do not distinguish the requested motion from a fixed or reversed part"))
    return dict(applicable=True,scenes=stats,failures=failures)
