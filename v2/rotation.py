"""Local rotations of named illustrated parts. All quantities are frame-based."""
from math import atan2, degrees, dist, isfinite

from contracts import array, integer, obj, one, text, validate

TRACK=obj(part=dict(text(32),pattern=r"^[a-z][a-z0-9-]*$"),purpose=text(72),
          direction=one("cw","ccw"),mode=one("turn","spin"),degrees=integer(15,360),
          start=one("setup","act"),end=one("result","hold"),after=one("hold","continue"))
ROTATION=obj(kind=one("rotation"),slot=text(32),tilt=integer(-20,20),tracks=array(TRACK,1,3))
GUIDANCE="""
Only when the explanation calls for a rotating part on one illustrated body, use rotation.
Choose a native auto or detail view with that one slot as both source and target. No schematic,
code, special instrument, queue or paired comparison in this shot. An existing special instrument
remains the first choice if it models the complete mechanism. No rotation for a static example.
Name one to three independently turning parts with short lowercase hyphenated slugs. Each purpose
identifies the illustrated part in plain words. Reuse the same part name and purpose for the same
feature on that slot across shots. The artist locates its pivot. Each shot begins at the drawn pose.
For an angle change choose turn (ease in and out) then hold. For a constant illustrative speed
choose spin, with hold at the end or continue through the scene. Choose clockwise cw or
counterclockwise ccw in front view and a positive degree amount traversed from start cue to end cue.
Use setup to result for a full revolution or act to result for a smaller change. Limit speed to
10 degrees per frame including peak easing. Unlisted parts stay attached but do not turn locally.
Choose tilt 0 for a stationary body or a small signed clockwise tilt in degrees when the parent
must move. Leave all layers readable. Do not present an illustrative speed as a measurement.
"""


def window(track,cues):
    return cues[track["start"]],cues[track["end"]]


def check(scene,row):
    validate(ROTATION,row)
    cues={e["action"]:e["offset"] for e in scene["events"]}
    parts=set()
    for track in row["tracks"]:
        name=track["part"]
        if name in parts or track["mode"]=="turn" and track["after"]!="hold":
            raise ValueError("Use one track per part and hold a completed turn")
        parts.add(name)
        if not {track["start"],track["end"]}<=cues.keys():
            raise ValueError("Missing rotation cues")
        a,b=window(track,cues)
        peak=track["degrees"]*(1.5 if track["mode"]=="turn" else 1)
        if b-a<12 or peak>10*(b-a) or b>=scene["duration"]:
            raise ValueError(f"{scene['id']}: slow the rotation or choose a longer interval")


def commission(resources,observations):
    """Request a single compatible asset even when the director uses several shots."""
    parts={}
    for row in observations.values():
        if row["kind"]!="rotation":
            continue
        features=parts.setdefault(row["slot"],{})
        for track in row["tracks"]:
            name=track["part"]
            if features.setdefault(name,track["purpose"])!=track["purpose"] or len(features)>3:
                raise ValueError("Use at most three distinct moving parts with consistent purposes per object")
    for item in resources:
        if features:=parts.pop(item["slot"],None):
            item["rotations"]=[dict(part=name,purpose=features[name]) for name in sorted(features)]
    if parts:
        raise ValueError("Rotation needs a visible commissioned prop")


def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)


def angle(track,cues,frame):
    start,end=window(track,cues)
    t=max(0,(frame-start)/(end-start))
    if track["mode"]=="turn":
        t=smooth(t)
    elif track["after"]=="hold":
        t=min(1,t)
    return track["degrees"]*t*(1 if track["direction"]=="cw" else -1)


def error(measured,expected):
    return abs((measured-expected+180)%360-180)


def evidence(scene,row,samples,parts):
    """Compare the local transformed basis and its attachment against independent cues."""
    fixed={p["name"] for p in parts if not p.get("anchor")}
    anchors={p["name"]:p["anchor"] for p in parts if p.get("anchor")}
    cues={e["action"]:e["offset"] for e in scene["events"]}
    tracks={t["part"]:t for t in row["tracks"]}
    if not tracks.keys()<=anchors.keys() or any(a.get("parent") not in fixed for a in anchors.values()):
        yield "The approved layer or parent attachment is missing"
        return
    # Allow only the incoming transition and final cut to hide the subject.
    seen=set()
    for sample in samples:
        f=sample["frame"]-scene["start"]
        if f<8 or f>=scene["duration"]-4:
            continue
        seen.add(f)
        tilt=row["tilt"]*smooth((f-cues["act"])/(cues["result"]-cues["act"]))
        for name in anchors:
            point=sample.get("rotations",{}).get(name)
            if not point:
                yield f"{name}: missing local rotation evidence"
                continue
            target=angle(tracks[name],cues,f) if name in tracks else 0
            x,y=point["pivot"]
            u,v=point["tip"]
            if (not all(map(isfinite,[x,y,u,v,point["angle"],point["body"],point["scale"],*point["parentPivot"]]))
                    or dist((x,y),point["parentPivot"])>1.25 or point["scale"]<.45
                    or abs(dist((x,y),(u,v))-50*point["scale"])>1.25
                    or error(point["body"],tilt)>1 or error(point["angle"],target)>1
                    or error(degrees(atan2(v-y,u-x)),target+tilt)>1.6):
                yield f"{name}: observed angle or attachment disagrees with the local pivot"
    for name,track in tracks.items():
        a,b=window(track,cues)
        if not (any(f<=max(10,a) for f in seen) and sum(a<f<b for f in seen)>=3 and any(f>=b for f in seen)):
            yield f"{name}: missing setup, intermediate or final rotation samples"
