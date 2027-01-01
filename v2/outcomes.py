"""Validate scene evidence without interpreting subject names or guessing a winner."""
from decimal import Decimal
import re
import unicodedata

import rotation
from contracts import obj, one, text, validate

POSE=one("before","after","change","reverse")
CELL=obj(slot=text(32),condition=text(16),reading=text(25),state=POSE)
PAIR=obj(kind=one("state","distance","displacement","measured","equal","procedure"),
         left=CELL,right=CELL,nearer=one("left","right","none"))
SUBJECT=obj(kind=one("subject"),slot=text(32),state=one("change","reverse"))
ROLE=obj(kind=one("static","handoff"))
OBSERVATION={"anyOf":[PAIR,SUBJECT,ROLE,rotation.ROTATION,{"type":"null"}]}

GUIDANCE="""For each middle scene declare an observation. Use null for an instrument, code,
schematic, queue or force diagram only. For every other native scene, explicitly choose static
(unchanged reference) or handoff (only a signal moves between two distinct subjects) if no
prop changes. Do not describe a new prop pose for static or handoff.
For an unresolved inspection use static and inspect. Between two subjects inspect moves only
an attention ring. For handoff use build, auto view and a bench, probe, solve, compare or
handoff layout. The detail and lesson layouts show only an arrow or cross. A packet travels
one way from source (sender) toward target (recipient). Keep their labels with them. transfer
and recover reach the recipient with a check. reject stops short with a cross, overload blocks
multiple packets. Only show a block when supported. For a reply swap the endpoints. A single
handoff cannot also show a return, physical movement of either subject, or a changed state.
For a native prop changing on its own, choose subject, its slot and change (initial to final)
or reverse. Describe the two visible poses of that same prop in intent.initial and intent.result.
Reuse one canonical before/after drawing per slot, swapping the poses for reverse. A movement
alone or the appearance of a different prop does not define the two poses.
For every native view=compare and every two-slot contrast, bind both sides. Give each its exact slot,
condition (sourceLabel/targetLabel), reading (detail/result for compare, reuse the condition on
automatic contrasts) and pose. before and after hold the initial and final artwork respectively.
change and reverse animate only if the script describes a transition. If a result is already true as the caption starts, show that pose immediately. Never assume the right side wins. Use state for visible outcomes;
on the same subject show two different final poses. For an equal result use equal with distinct
conditions and the same supported reading. For a distance comparison use the same slot and
same fixed pose on both sides and choose nearer left or right. Each panel draws a fixed vertical
marker and gap. distance compares two established distances from the first frame.
Use displacement with the same fields only to show the farther subject moving away from
a common starting point. Never reset an established difference. Never infer a measured distance. Otherwise nearer is none. For measured use
two nonnegative readings each in the form number followed by the same unit, with both
condition names preceding their readings in the spoken explanation. Repeat the actual words;
for a tie both conditions must explicitly share the result in the script. Measured readings get a common scale. If the result is unknown use procedure with distinct test
steps and no claimed measurement or winner. Do not repeat conditions as results. Use build on
bound scenes and assign the separate schematic elsewhere. Keep comparison text, speech, and the
visual state consistent. Use an available view instead of an imaginary movement."""+rotation.GUIDANCE


def schema(beats):
    return obj(**{beat["id"]:OBSERVATION for beat in beats[1:-1]})


def normalized(value):
    return " ".join(re.findall(r"\w+",unicodedata.normalize("NFKC",value).casefold()))


def quantity(value):
    match=re.fullmatch(r"(\d+(?:\.\d+)?)\s*([^\d\s]+)?",value.strip())
    if match:
        return Decimal(match[1]),match[2] or ""
    return None


def supported(reading,spoken):
    pieces=re.split(r"\s+",reading.strip())
    return re.search(r"(?<![\w.\-])"+r"\s+".join(map(re.escape,pieces))+r"(?!\w|\.\d)",spoken) is not None


def linked(labels,readings,spoken):
    """Require each condition to own its reading before the next condition or quantity."""
    matches=[]
    for i,label in enumerate(labels):
        pattern=r"(?<!\w)"+re.escape(label)+r"(?!\w)"
        matches.extend((m.start(),m.end(),i) for m in re.finditer(pattern,spoken,re.I))
    matches.sort()
    found=set()
    for n,(_,end,i) in enumerate(matches):
        tail=spoken[end:matches[n+1][0] if n+1<len(matches) else None]
        clause=re.split(r"[!?;]|\.(?!\d)",tail,1)[0]
        value=readings[i]
        first_number=re.search(r"\d",clause)
        if supported(value,clause) and (not first_number or
                supported(value,clause[first_number.start():]) and clause[first_number.start():].startswith(value)):
            found.add(i)
            if (n and readings[0]==readings[1] and
                    not re.search(r"[.!?;\d]",spoken[matches[n-1][1]:end])):
                found.add(matches[n-1][2])
    return found=={0,1}


def transfer_cue(scene,step,placements):
    """Mirror Story's two-slot Movement branch independently of the requested observation."""
    sid=scene["id"]
    layout=scene.get("layout")
    change=step["change"]
    if (step["source"]==step["target"] or change=="contrast" or scene.get("code")
            or sid in placements.get("instruments",{})
            or (placements.get("diagram") or {}).get("scene")==sid
            or placements.get("views",{}).get(sid,"auto") not in {"auto","detail"}
            or layout not in {"bench","probe","solve","compare","handoff","detail","lesson"}):
        return None
    blocked=change in {"reject","overload"}
    travel="none"
    if change=="inspect":
        cue="attention ring"
    elif layout in {"detail","lesson"}:
        cue="static cross" if blocked else "static arrow"
    elif change in {"transfer","recover","reject","overload"}:
        cue="multiple packets" if change=="overload" else "one packet"
        travel="stops short with cross" if blocked else "reaches target with check"
    else:
        return None
    return dict(source=step["source"],target=step["target"],change=change,cue=cue,packetTravel=travel)


def check(scene,index,placements,spoken,*,proposal=False):
    if "observations" not in placements:
        return  # Stored plans keep their original renderer and review protocol.
    sid=scene["id"]
    row=placements["observations"].get(sid)
    steps=scene["diagram"].get("steps",[])
    view=placements.get("views",{}).get(sid,"auto")
    if not 0<index<=len(steps) or scene.get("code") or sid in placements.get("instruments",{}):
        if row is not None:
            raise ValueError(f"{sid}: only bind ordinary middle illustrations")
        return
    step=steps[index-1]
    same=step["source"]==step["target"]
    paired=view=="compare" or (view!="queue" and not same and step["change"]=="contrast")
    if row is None and not paired:
        if (view in {"auto","detail"} and (placements.get("diagram") or {}).get("scene")!=sid):
            raise ValueError(f"{sid}: specify subject, static reference or handoff")
        return
    if not paired and row and row.get("kind") in ("static","handoff"):
        validate(ROLE,row)
        if view not in {"auto","detail"} or (row["kind"]=="handoff" and same):
            raise ValueError(f"{sid}: choose a valid reference or two distinct handoff endpoints")
        if proposal and row["kind"]=="handoff":
            cue=transfer_cue(scene,step,placements)
            if not cue or cue["packetTravel"]=="none":
                raise ValueError(f"{sid}: handoff requires packet travel. Use transfer, recover, reject or overload "
                                 "on a native bench, probe, solve, compare or handoff layout without a schematic. "
                                 "For an unresolved inspection use static with inspect.")
            check_window(scene,placements)
        return
    if row is None:
        raise ValueError(f"{sid}: bind each comparison condition to a slot, pose and reading")
    rotating=row.get("kind")=="rotation"
    if rotating:
        if paired or not same:
            raise ValueError(f"{sid}: use one illustrated subject for a local rotation")
        rotation.check(scene,row)
    else:
        validate(PAIR if paired else SUBJECT,row)
    cues,hold=check_window(scene,placements)
    if rotating and any(t["after"]=="hold" and scene["duration"]-cues[t["end"]]<hold for t in row["tracks"]):
        raise ValueError(f"{sid}: leave time to hold the completed rotation")
    if not paired:
        if row["slot"] not in (step["source"],step["target"]):
            raise ValueError(f"{sid}: missing subject")
        return
    kind=row["kind"]
    cells=[row["left"],row["right"]]
    labels=[step["sourceLabel"],step["targetLabel"]]
    names=list(map(normalized,labels))
    if not all(names) or names[0]==names[1]:
        raise ValueError(f"{sid}: distinguish the conditions")
    if view!="compare" and kind!="state":
        raise ValueError(f"{sid}: use compare to display both readings")
    for cell,slot,label,field in zip(cells,("source","target"),labels,("detail","result")):
        if (cell["slot"]!=step[slot] or cell["condition"]!=label or
                cell["reading"]!=(scene["copy"][field] if view=="compare" else label)):
            raise ValueError(f"{sid}: reading, slot and condition must stay together")
    readings=[c["reading"] for c in cells]
    if view=="compare" and any(normalized(r) in names or not normalized(r) for r in readings):
        raise ValueError(f"{sid}: report observations, not condition labels")
    ends=[c["state"] in ("after","change") for c in cells]
    if same and kind=="state" and ends[0]==ends[1]:
        raise ValueError(f"{sid}: a different label alone cannot show a different state")
    if (kind in {"distance","displacement"})!=(row["nearer"]!="none"):
        raise ValueError(f"{sid}: select the nearer side only for distance")
    if kind in {"distance","displacement"} and (not same or cells[0]["state"]!=cells[1]["state"]
                             or cells[0]["state"] not in ("before","after")):
        raise ValueError(f"{sid}: keep one fixed subject pose against a common mark")
    nums=[quantity(r) for r in readings]
    if kind=="equal":
        if (readings[0]!=readings[1] or (same and ends[0]!=ends[1])
                or not linked(labels,readings,spoken)):
            raise ValueError(f"{sid}: ties require matching supported outcomes")
    elif normalized(readings[0])==normalized(readings[1]):
        raise ValueError(f"{sid}: duplicate readings need a verified tie")
    if kind=="measured":
        if (not all(nums) or not nums[0][1] or nums[0][1]!=nums[1][1] or nums[0][0]==nums[1][0]
                or not linked(labels,readings,spoken)):
            raise ValueError(f"{sid}: use established comparable quantities with matching units")
    elif view=="compare" and kind!="equal" and any(nums):
        raise ValueError(f"{sid}: use measured for quantities or equal for a tie")
    if kind=="procedure" and any(re.search(r"\d",r) for r in readings):
        raise ValueError(f"{sid}: show the measurement procedure without a predicted result")


def check_window(scene,placements):
    sid=scene["id"]
    if (placements.get("views",{}).get(sid,"auto") not in {"auto","detail","compare"}
            or scene.get("move",{}).get("preset")!="build"
            or (placements.get("diagram") or {}).get("scene")==sid):
        raise ValueError(f"{sid}: keep the evidence in view, use build and assign the schematic elsewhere")
    cues={event["action"]:event["offset"] for event in scene["events"]}
    hold=placements.get("requirements",{}).get(sid,{}).get("holdFrames",15)
    if (not {"act","result"}<=cues.keys() or cues["result"]-cues["act"]<12
            or scene["duration"]-cues["result"]<hold):
        raise ValueError(f"{sid}: leave time for the change and its result")
    return cues,hold


def evidence_errors(scene,binding,samples,artwork,tracks):
    """Inspect rendered layer coordinates, pose opacity and fixed marks, not headline text."""
    start=scene["start"]
    at={e["action"]:start+e["offset"] for e in scene["events"]}
    windows=[[r.get("observations",{}) for r in samples if test(r["frame"])]
             for test in (lambda frame:at["act"]-5<=frame<=at["act"],
                          lambda frame:at["result"]<=frame)]
    if not windows[0] or len(windows[1])<2:
        yield "Insufficient evidence at setup, action and hold"
        return
    kind=binding["kind"]
    if kind in ("static","handoff"):
        return
    cells={"subject":binding} if kind=="subject" else {key:binding[key] for key in ("left","right")}
    if kind=="state" and binding["left"]["slot"]!=binding["right"]["slot"]:
        poses=[]
        for cell in cells.values():
            art=artwork(cell["slot"])
            if art:
                poses.append(art["states"][-1 if cell["state"] in ("change","after") else 0])
        if len(poses)==2 and poses[0]==poses[1]:
            yield "Both subjects show the same final artwork"
    middle=[s.get("observations",{}) for s in samples
            if at["act"]<s["frame"]<at["result"]]
    for side,cell in cells.items():
        slot=cell["slot"]
        art=artwork(slot)
        if not art or not art["groups"]:
            yield f"{side}: required artwork unavailable"
            continue
        changing=cell["state"] in ("change","reverse")
        if ((changing or (kind=="state" and binding["left"]["slot"]==binding["right"]["slot"]))
                and not art["groups"][0]["changed"]):
            yield f"{side}: main subject has no visible pose change"
        parts=tracks(slot)
        marks=[]
        gaps=[]
        for result,window in enumerate(windows):
            final=cell["state"] in ("change","after")
            end=final if result or not changing else not final
            for measurement in window:
                sample=measurement.get(side,{})
                layers=sample.get("layers",[])
                if len(layers)!=len(parts) or not layers:
                    yield f"{side}: missing rendered subject layers"
                    break
                if not all(_matches(part,layer,end) for part,layer in zip(parts,layers)):
                    yield f"{side}: rendered pose differs from the bound state"
                    break
                if kind in {"distance","displacement"}:
                    if "mark" not in sample or "gap" not in sample:
                        yield f"{side}: reference missing"
                        break
                    marks.append(sample["mark"])
                    gap=sample["gap"]
                    gaps.append(gap)
                    if gap<=0 or "line" not in sample or abs(sample["line"]-gap)>2:
                        yield f"{side}: line must reach the center of the subject"
                        break
                    if result or kind=="distance":
                        other=measurement.get("right" if side=="left" else "left",{}).get("gap",gap)
                        if abs(gap-other)<30 or ((gap<other)!=(binding["nearer"]==side)):
                            yield f"{side}: wrong distance from fixed reference"
                            break
        travel=kind=="displacement" and binding["nearer"]!=side
        if gaps and (not travel and max(gaps)-min(gaps)>2 or travel and gaps[-1]-gaps[0]<30):
            yield f"{side}: missing relative displacement"
        if changing:
            start_layers=windows[0][0].get(side,{}).get("layers")
            end_layers=windows[1][-1].get(side,{}).get("layers")
            if not any((parts_at_time:=point.get(side,{}).get("layers")) and
                       parts_at_time not in (start_layers,end_layers) for point in middle):
                yield f"{side}: no intermediate subject change"
        if gaps and travel and not any(
                gaps[0]+2<point.get(side,{}).get("gap",0)<gaps[-1]-2 for point in middle):
            yield f"{side}: no intermediate displacement"
        if marks and max(marks)-min(marks)>2:
            yield f"{side}: unstable reference"


def _matches(part,layer,end):
    x,y,opacity=layer[:3]
    visible=part["visible"] in ("both","after" if end else "before")
    if abs(float(opacity)-int(visible))>.01:
        return False
    if not visible:
        return True
    for delta,coordinate in ((part["dx"],x),(part["dy"],y)):
        # Browser coordinates are scaled to the prop, local to its parent.
        n=float(coordinate.removesuffix("px"))
        if len(layer)>3 and abs(n-(delta*float(layer[3].removesuffix("px"))/410 if end else 0))>.05:
            return False
        if (end and delta and n*delta<=0) or ((not end or not delta) and abs(n)>.05):
            return False
    return True
