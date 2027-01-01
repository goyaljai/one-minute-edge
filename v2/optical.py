"""Verify local cyclic motion on phone-size pixels, independently of declared phase.

The renderer reports only the parent basis for locating an elliptical orbit here.
Fit the visible marker axis from opposite colours on that orbit, without looking
at the angle channel, before comparing direction, speed and the mechanism.
"""
from collections import defaultdict
from math import radians, degrees, sin, cos, hypot, atan2, isfinite
import subprocess

from PIL import Image
from jobs import read

PHONE=(360,640)
ANGLES=tuple((cos(radians(a)),sin(radians(a)),cos(radians(2*a)),sin(radians(2*a)))
             for a in range(0,180,2))


def periodic(a,b):
    """Shortest signed movement for a subject with two indistinguishable ends."""
    return (a-b+90)%180-90


def orient(matrix):
    return degrees(atan2(matrix[1],matrix[0]))


def measured_axis(image,basis,radius):
    """Estimate a two-ended amber marker's axis from the *image*, modulo 180.

    Exclude the central pivot, body and all footage outside a thin band.
    Pair points through the centre so a single patch of warm scenery cannot
    determine the measurement. Express direction in the display plane, relative
    to the LOCAL horizon. Both zoom and roll cancel.
    """
    a,b,c,d,e,f=(x*image.width/1080 for x in basis)
    long=hypot(a,b)
    short=hypot(c,d)
    if long==0 or short*radius<3 or a*d-b*c<=0:
        return None
    px=image.load()
    width,height=image.size
    def colour(x,y):
        if not (0<=x<width and 0<=y<height):
            return 0
        r,g,blue=px[int(x),int(y)]
        return max(0,min(r-blue,r-g+32)-14)
    u=v=s=0.0
    for x,y,m,n in ANGLES:
        dx=(a*x+c*y)*radius
        dy=(b*x+d*y)*radius
        pos=neg=0
        for size in (.90,.97,1.04,1.10):
            pos+=colour(e+size*dx,f+size*dy)
            neg+=colour(e-size*dx,f-size*dy)
        val=min(pos,neg)**2
        s+=val
        u+=val*m
        v+=val*n
    if s<2000 or hypot(u,v)<.55*s:
        return None
    phi=.5*atan2(v,u)
    return degrees(atan2(short*sin(phi),long*cos(phi)))


def frames(path,count):
    """Decode in presentation order, one frame at a time. Never seek or resample time."""
    if path.is_dir():
        for frame in range(count):
            with Image.open(path/(str(frame)+".jpg")) as sample:
                if sample.size!=PHONE:
                    raise ValueError("Expected a phone proof")
                yield sample.convert("RGB")
        return
    raw=PHONE[0]*PHONE[1]*3
    args=["ffmpeg","-nostdin","-v","error","-xerror","-threads","1","-filter_threads","1",
          "-i",str(path),"-map","0:v:0","-vf","scale=360:640:flags=lanczos",
          "-fps_mode","passthrough","-pix_fmt","rgb24","-threads","1","-f","rawvideo","-"]
    with subprocess.Popen(args,stdout=subprocess.PIPE) as p:
        try:
            for i in range(count):
                buf=p.stdout.read(raw)
                if len(buf)!=raw:
                    raise ValueError(f"Truncated phone proof at frame {i}")
                yield Image.frombytes("RGB",PHONE,buf)
            if p.stdout.read(1) or p.wait(timeout=15):
                raise ValueError("Phone proof contains missing or extra frames")
        finally:
            if p.poll() is None:
                p.kill()


def projected(matrix,basis):
    return degrees(atan2(hypot(basis[2],basis[3])*matrix[1],hypot(basis[0],basis[1])*matrix[0]))


def sample(image,part,radius):
    b=part["base"]
    return measured_axis(image,b,radius), projected(part["matrix"],b)


def examine(movie,rows,stream,expected):
    """Require a declaration and a witness. Absence of evidence is a hold.

    The matrix check is exact for every adjacent frame. The pixel check measures
    independent angles at phone resolution and reports speed order over a
    100 ms observation as well as any single-frame ties inside pixel precision.
    """
    from config import ROOT
    spec=read(ROOT/"motion/cycle.json")
    if movie["fps"]!=spec["fps"] or spec["symmetry"]!=2:
        raise ValueError("Unsupported cycle sampling rate or symmetry")
    if len(rows)!=movie["frames"]:
        raise ValueError("Incomplete motion evidence")
    if any(row['frame']!=i for i,row in enumerate(rows)):
        raise ValueError("Unexpected motion sample order")
    report={"fps":movie["fps"],"size":list(PHONE),"scenes":{},"failures":[]}
    by_frame={s["start"]+offset:s for s in movie["scenes"] for offset in range(s["duration"])}
    analyses={}
    for sid in expected:
        analyses[sid]=dict(poses=[],guides=[],frames=0,detected=0,unseen=0,step=[],signal=[],slip=[],
                           order=0,ordered=0,resolutionTies=0,active=set(),power=set(),
                           previous={},windows=defaultdict(list),flags={},first=None,last=None)
    for n,(layout,image) in enumerate(zip(rows,stream,strict=True)):
        shot=by_frame[n]
        sid=shot["id"]
        if sid not in expected:
            continue
        state=analyses[sid]
        state["frames"]+=1
        def fail(cause):
            f=state["flags"].setdefault(cause,{"count":0,"firstFrame":n})
            f["count"]+=1
        parts={p["name"]:p for p in layout.get("parts",[]) if p.get("visible")}
        linked={k:p for k,p in parts.items() if p.get("driver")}
        if not linked:
            if n-shot["start"]>=15 and shot["start"]+shot["duration"]-n>15:
                fail("No independent cyclic part data during the demonstration")
            continue
        state["first"]=n if state["first"] is None else state["first"]
        state["last"]=n
        if not set(expected[sid]["parts"]).issubset(linked):
            fail("Missing required cyclic parts")
        actuators=defaultdict(lambda:defaultdict(list))
        local_steps=defaultdict(lambda:defaultdict(list))
        for key,p in parts.items():
            if "output" not in p:
                continue
            pair=p["output"]
            if len(pair)!=2 or not all(isfinite(x) and 0<=x<=1 for x in pair):
                fail("Invalid paired command")
                continue
            pose=orient(p.get("pose",p["matrix"]))
            if "guide" in p:
                state["guides"].append(orient(p["guide"]))
            if key==expected[sid]["assembly"]:
                state["poses"].append(pose)
                state["power"].add(tuple(pair))
            if (pair[0]-pair[1])*pose<-.001 or abs(pose)>spec["bankLimit"]:
                fail("Tilt contradicts paired commands")
            if abs(pose)>.5 and pair[0]==pair[1]:
                fail("Tilt without a command difference")
        for name,p in linked.items():
            key=p["driver"]
            if key not in parts or p["channel"] not in (0,1) or p["direction"] not in (-1,1):
                fail("No signed command channel for a visible part")
                continue
            side=p["channel"]
            before=state["previous"].get(name)
            observed,actual=sample(image,p,spec["markerRadius"])
            if observed is None:
                state["unseen"]+=1
            else:
                state["detected"]+=1
                state["slip"].append(abs(periodic(observed,actual)))
            state["active"].add(name)
            state["previous"][name]=(n,observed,actual,p["phase"])
            if before is None or before[0]!=n-1:
                continue
            direction=p["direction"]
            local=periodic(actual,before[2])*direction
            state["signal"].append(local)
            local_steps[key][side].append(local)
            tol=spec["angularTolerance"]
            if not (spec["minimumStep"]-tol<=local<=spec["minimumStep"]+spec["stepRange"]+tol<90) or abs(
                    (p["phase"]-before[3])*direction-local)>tol:
                fail("Local travel froze, reversed, aliased or contradicted the input")
            if before[1] is not None and observed is not None:
                change=periodic(observed,before[1])*direction
                state["step"].append(change)
                if not 0<change<90:
                    fail("A visible marker stalled, reversed or crossed the alias boundary")
                actuators[key][side].append(change)
        for key,channels in local_steps.items():
            if len(channels)!=2:
                fail("Missing opposing channel")
                continue
            readings=parts[key]["output"]
            delta=readings[0]-readings[1]
            if delta==0 and max(channels[0]+channels[1])-min(channels[0]+channels[1])>tol:
                fail("Equal inputs generated inconsistent display rates")
            if delta!=0:
                faster,slower=(0,1) if delta>0 else (1,0)
                if min(channels[faster])-max(channels[slower])<spec["minimumGap"]-tol:
                    fail("Unequal commands are not visually separable")
        for key,channels in actuators.items():
            if len(channels)!=2:
                continue
            a,b=(sum(channels[i])/len(channels[i]) for i in (0,1))
            pair=parts[key]["output"]
            signal=(pair[0]-pair[1])*spec["stepRange"]
            if signal:
                fast,slow=(0,1) if signal>0 else (1,0)
                if min(channels[fast])<=max(channels[slow]):
                    state["resolutionTies"]+=1
                    fail("Single-frame apparent rate order lost")
                signal=(1 if signal>0 else -1)*spec["minimumGap"]
            window=state["windows"][key]
            if window and window[-1][0]!=n-1:
                window.clear()
            window.append((n,signal,a-b))
            del window[:-3]
            if len(window)==3:
                gap=sum(x[1] for x in window)
                # Below two degrees integrated, this is sub-pixel at a 20 px radius.
                if abs(gap)>=2:
                    state["order"]+=1
                    if sum(x[2] for x in window)*gap>0:
                        state["ordered"]+=1
                    else:
                        fail("Apparent speed order contradicted a separable input difference")
    def bounds(samples):
        return [round(f(samples),3) for f in (min,max)] if samples else []
    for sid,state in analyses.items():
        req=expected[sid]
        reasons=state["flags"]
        total=state["detected"]+state["unseen"]
        if not state["signal"] or len(state["signal"])<.8*state["frames"]*len(req["parts"]):
            reasons["Insufficient coverage of working parts"]={}
        if len(state["step"])<.98*len(state["signal"]) or not total:
            reasons["Insufficient visible marker coverage"]={}
        if not state["slip"] or sum(x>10 for x in state["slip"])>.01*total:
            reasons["Visible marker orientation inconsistent with mechanism"]={}
        angles=state["poses"]
        guides=state["guides"]
        sense=req["sense"]
        if not angles or (sense and (max(x*sense for x in angles)<4 or min(x*sense for x in angles)<-.3)):
            reasons["Assembly did not move in the intended direction"]={}
        if guides and max(guides)-min(guides)>.25:
            reasons["Calibration guide rotated with the assembly"]={}
        if req["guide"] and not guides:
            reasons["Missing stationary reference"]={}
        report["scenes"][sid]=dict(frames=state["frames"],coverage=[state["first"],state["last"]],
            pose=bounds(angles),guide=bounds(guides),signal=bounds(state["signal"]),steps=len(state["step"]),
            pixelStep=bounds(state["step"]),measured=state["detected"],lost=state["unseen"],
            registeredError=bounds(state["slip"]),orderSamples=state["order"],correctOrder=state["ordered"],
            singleFrameUnresolved=state["resolutionTies"],parts=sorted(state["active"]),
            outputRange=[bounds([p[i] for p in state["power"]]) for i in range(2)],failures=reasons)
        for reason,detail in reasons.items():
            report["failures"].append({"id":sid,"issue":reason,**detail})
    return report


def verify(job,proof=False):
    from config import ROOT
    library=read(ROOT/"motion/instruments.json")
    movie=read(job/"scenes.json")
    placements=read(job/"placements.json")
    needs={}
    for sid,rig in placements.get("instruments",{}).items():
        declaration=library[rig["kind"]]
        if not (track:=declaration.get("periodic")):
            continue
        view=declaration["modes"][rig["view"]]
        needs[sid]=dict(parts=list(declaration["parts"]),assembly=track["assembly"],
                        sense={"left":-1,"right":1,"none":0}[rig["direction"]],guide=view.get("guide",False))
    turns={sid:binding for sid,binding in placements.get("observations",{}).items()
           if binding and binding["kind"]=="rotation"}
    if not (turns or needs):
        return {"applicable":False,"failures":[]}
    folder=job/"proof" if proof else job
    rows=read(folder/"layout.json")
    def check(fn,expected):
        stream=frames(folder if proof else job/"video.mp4",movie["frames"])
        try:
            return fn(movie,rows,stream,expected)
        finally:
            stream.close()
    result=check(examine,needs) if needs else dict(applicable=True,failures=[])
    if turns:
        from functools import partial
        from turn_pixels import measure
        report=check(partial(measure,job),turns)
        result["rotations"]=report["scenes"]
        result["failures"].extend(report["failures"])
    return result
