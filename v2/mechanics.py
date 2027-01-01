"""Measure the action in the subject's own space. Captions, scenery and lenses are excluded."""
from hashlib import sha256
from math import hypot, isfinite
import json

from PIL import Image, ImageChops
from calculations import check_numeric
from jobs import read
from outcomes import evidence_errors
import rotation


def key(obj):
    return sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def moves(samples, motion):
    """The browser reports part coordinates in its *parent* basis, never screen pixels."""
    if len(samples)<2:
        return False
    if motion=="change":
        return len({s["state"] for s in samples if s.get("state")})>1
    def point(s):
        m=s["matrix"]
        if len(m)!=6 or not all(isfinite(x) for x in m):
            raise ValueError("Invalid local transform")
        a,b,c,d,e,f=m
        if motion=="rotate":
            size=hypot(a,b)
            if size<1e-6:
                raise ValueError("Invisible rotation")
            return a/size,b/size
        if motion=="translate":
            return e,f
        if motion=="scale":
            return hypot(a,b),hypot(c,d)
        raise ValueError("Unsupported local motion")
    points=[point(s) for s in samples]
    threshold={"rotate":.09,"translate":2,"scale":.05}[motion]
    x,y=points[0]
    return any(hypot(x-u,y-v)>threshold for u,v in points[1:])


def local_failures(requirement,measurements):
    """Never award a pass to a missing track or to a lens/parent transform."""
    issues=[]
    for part in requirement["parts"]:
        name=part["name"]
        how=part["motion"]
        path=[p for sample in measurements for p in sample.get("parts",[])
              if p["name"]==name and p.get("visible",True)]
        if len(path)<2 or not moves(path,how):
            issues.append(f"{name}: missing visible local {how} relative to its own parent")
    return issues


def overlap(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))


def area(box):
    return (box[2]-box[0])*(box[3]-box[1])


def attached(parts):
    """On ordinary shots, a pivoted layer still travels with its parent."""
    parents={p["name"]:p for p in parts if not p.get("anchor")}
    for part in parts:
        if anchor:=part.get("anchor"):
            fixed=parents[anchor["parent"]]
            yield dict(part,dx=fixed["dx"],dy=fixed["dy"])
        else:
            yield part


def pinned(folder):
    """For films without local transform logs, reconstruct renderer tracks from actual
    pinned RGBA layers. This is a conservative evidence test, never a spin-rate estimate.
    A separate moving annotation does not actuate a static subject. Paired pose swaps
    count as a change of drawing, never as proof of independent part rotation.
    """
    if not (folder/"animation.json").is_file():
        return None
    animation=attached(read(folder/"animation.json"))
    pieces=[]
    for i,track in enumerate(animation):
        path=folder/f"{i}.png"
        if not path.is_file():
            return None
        with Image.open(path) as f:
            part=f.convert("RGBA").resize((205,168),Image.Resampling.LANCZOS)
        # Reject the shadow/support line, including contact shading in a separate layer.
        box=part.getchannel("A").point(lambda a:255 if a>=110 else 0).getbbox()
        if not box or area(box)<8:
            continue
        pieces.append((part,track,box))
    if not pieces:
        return None
    local=[]
    for t in (0,.4,.6,1):
        composite=Image.new("RGBA",(205,168))
        for part,track,box in pieces:
            k=min(1,max(0,2*t-.5))
            alpha={"both":1,"before":1-k*k*(3-2*k),"after":k*k*(3-2*k)}[track["visible"]]
            layer=part.copy()
            layer.putalpha(part.getchannel("A").point(lambda a:int(a*alpha)))
            composite.alpha_composite(layer,(round(track["dx"]*t/2),round(track["dy"]*t/2)))
        local.append(composite)
    # Associate overlapping part silhouettes. Do not award credit for a second object,
    # a detached badge, or a moving overlay whose bounds merely touch the subject.
    clusters=[]
    for i,(_,_,box) in enumerate(pieces):
        if min(box[2]-box[0],box[3]-box[1])<=2:
            continue
        linked=[group for group in clusters if any(
            overlap(box,pieces[j][2])>.12*min(area(box),area(pieces[j][2])) for j in group)]
        clusters=[group for group in clusters if group not in linked]+[{i}.union(*linked)]
    groups=[]
    for group in clusters:
        lo=[pieces[i][2] for i in sorted(group)]
        rect=(min(x[0] for x in lo),min(x[1] for x in lo),max(x[2] for x in lo),max(x[3] for x in lo))
        # Restrict to group members in the original asset coordinate system.
        def signature(t):
            layer=Image.new("RGBA",(205,168))
            for i in sorted(group):
                part,track,_=pieces[i]
                if track["visible"] in ("both","after" if t else "before"):
                    layer.alpha_composite(part,(round(track["dx"]*t/2),round(track["dy"]*t/2)))
            return layer
        delta=ImageChops.difference(signature(0),signature(1)).convert("RGB").convert("L").point(lambda p:255 if p>15 else 0)
        groups.append(dict(area=area(rect),parts=[pieces[i][1]["name"] for i in sorted(group)],
                           changed=delta.histogram()[255]>=6))
    groups.sort(key=lambda g:-g["area"])
    signature=[sha256(x.tobytes()).hexdigest()[:24] for x in local]
    return dict(states=signature,groups=groups)


def repeated(observations):
    """Concept and demonstration are orthogonal. Replay of the same idea is allowed."""
    previously={}
    problems=[]
    for r in observations:
        if not r.get("concept") or not r.get("action") or not r.get("states"):
            continue
        signature=key([r["action"],r["states"]])
        prior=previously.get(signature)
        if prior and r["concept"]!=prior["concept"]:
            problems.append((prior["id"],r["id"]))
        previously[signature]=r
    return problems


def signals(job,rows):
    """One deterministic pass for previews and retained footage. Uses no titles or topic names as rules."""
    plan=read(job/"scenes.json")
    placements=read(job/"placements.json") if (job/"placements.json").exists() else {}
    ids={r["sceneId"]:r for r in rows}
    rehearsals=[]
    facts=[]
    slots={}
    def art(slot):
        if slot not in slots:
            slots[slot]=pinned(job/"assets"/slot)
        return slots[slot]
    def issue(sid,kind,what,suggestion):
        facts.append(dict(sceneId=sid,frame=ids[sid]["frames"][-2],category=kind,severity="major",
                          observation=what,suggestion=suggestion,patch=None))
    layout=job/"preflight/layout.json"
    if placements.get("observations") and (job/"video.mp4").is_file() and (job/"layout.json").is_file():
        layout=job/"layout.json"
    sampled=read(layout) if layout.exists() else []
    for i,s in enumerate(plan["scenes"]):
        sid=s["id"]
        if s.get("code"):
            try:
                check_numeric(s["code"])
            except ValueError as err:
                issue(sid,"math",str(err),"Derive displayed operands and output from one checked calculation.")
            continue
        req=placements.get("requirements",{}).get(sid,{})
        samples=[x for x in sampled if s["start"]<=x["frame"]<s["start"]+s["duration"]]
        binding=placements.get("observations",{}).get(sid)
        if binding:
            def tracks(slot):
                return list(attached(read(job/"assets"/slot/"animation.json")))
            if binding["kind"]=="rotation":
                parts=tracks(binding["slot"]) if art(binding["slot"]) else []
                from turn_pixels import check_speed
                problems=[*rotation.evidence(s,binding,samples,parts),
                          *check_speed(job/"assets"/binding["slot"],s,binding,parts)]
            else:
                problems=evidence_errors(s,binding,samples,art,tracks)
            for err in dict.fromkeys(problems):
                issue(sid,"binding",err,"Bind the declared state to a visible part or choose a supported view.")
        if req and req.get("parts"):
            for err in local_failures(req,samples):
                issue(sid,"part",err,"Actuate the required visible part in its local space.")
        instrument=placements.get("instruments",{}).get(sid)
        if instrument:
            # Compare the measured subject only, never the headline, lens or narration.
            actions=[x["subject"] for x in samples if x.get("subject")]
            if actions:
                rehearsals.append(dict(id=sid,concept=req.get("concept"),action=actions[0]["action"],
                                       states=actions[-1]["states"]))
            continue
        steps=s.get("diagram",{}).get("steps") or []
        if not steps or i>len(steps):
            continue
        if i==0:
            if s["layout"]!="teaser":
                continue
            lead=placements.get("cover") or steps[0]["source"]
            item=art(lead)
            if not item or not item["groups"]:
                continue
            group,*others=item["groups"]
            if (not group["changed"] and len(group["parts"])>=2 and
                    any(g["changed"] for g in others)):
                issue(sid,"part",f"Local layer evidence: {', '.join(group['parts'])} stay fixed. "
                      "Only a separate illustration changes. The camera does not actuate the main subject.",
                      "Show a working part changing on the subject itself.")
            continue
        step=steps[i-1]
        mode=placements.get("views",{}).get(sid,"auto")
        diagram=placements.get("diagram") or {}
        if diagram.get("scene")==sid and mode!="compare":
            # A rejected schematic has no rendered layers. Ordinary props take its
            # place, so the diagram assignment alone can no longer prove a change.
            if "observations" in placements and not binding and mode in ("auto","detail"):
                meta=job/"assets"/diagram["slot"]/"asset.json"
                if meta.is_file() and read(meta).get("fallback"):
                    issue(sid,"binding","The assigned diagram was replaced by ordinary props without a bound demonstration.",
                          "Redraw the diagram to show the intended action and its held result.")
            continue
        # SingleSubject uses identical local action regardless of changes to the camera,
        # layout name, or the verb overprinted above the same animation.
        src,dst=step["source"],step["target"]
        if src==dst and mode in ("detail","auto","compare") and (item:=art(src)):
            action="paired" if mode=="compare" else "inspect"
            if binding:
                # Distinguish real pose differences without counting changed labels.
                action=[binding["kind"],binding.get("nearer"),
                        [binding[k]["state"] for k in ("left","right") if k in binding],
                        binding.get("state")]
                if binding["kind"]=="rotation":
                    # A description or list reordering cannot create a new action.
                    motion={t["part"]:{k:v for k,v in t.items() if k not in {"part","purpose"}}
                            for t in binding["tracks"]}
                    action.extend([binding["tilt"],motion])
                if binding["kind"]=="measured":
                    action.extend(binding[k]["reading"] for k in ("left","right"))
            concept=req.get("concept") or tuple(w.casefold() for w in (step["sourceLabel"],step["targetLabel"]))
            rehearsals.append(dict(id=sid,concept=concept,action=action,states=item["states"]))
    for previous,current in repeated(rehearsals):
        issue(current,"repeat",f"Same local action and same visual states as {previous} for a different explanation.",
              "Give the new concept a distinct visible operation and consequence. A changed label is insufficient.")
    return dict(findings=facts,observations=rehearsals,local=slots)
