"""Non-negotiable scene constraints independent of editorial scores."""
from calculations import check_numeric
from display import copy_safety, exposed, check_edit, value
from contracts import CTA_FRAMES
import outcomes


def check_queue(scene,position,placements):
    """The director selects the relationship. Check its visual prerequisites again after repairs."""
    sid=scene["id"]
    if placements.get("views",{}).get(sid)!="queue":
        return
    steps=scene["diagram"].get("steps",[])
    if (not 0<position<=len(steps) or scene.get("code") or sid in placements.get("instruments",{})
            or (placements.get("diagram") or {}).get("scene")==sid
            or scene.get("move",{}).get("preset")!="build"):
        raise ValueError(f"{sid}: queue needs a native story shot with build and no code, instrument or schematic")
    step=steps[position-1]
    if step["change"]!="inspect" or step["source"]==step["target"]:
        raise ValueError(f"{sid}: queue requires inspect and separate incoming item and destination slots")
    labels=[step[key].strip().casefold() for key in ("sourceLabel","targetLabel")]
    if not all(labels) or labels[0]==labels[1]:
        raise ValueError(f"{sid}: distinguish the two queue endpoints")
    if any(c.isdigit() for value in [*labels,step["outcome"],scene["title"]] for c in value):
        raise ValueError(f"{sid}: illustrative queue has no numeric readout. Use qualitative labels.")
    cues={e["action"]:e["offset"] for e in scene["events"]}
    hold=placements.get("requirements",{}).get(sid,{}).get("holdFrames",15)
    if (not {"act","result","hold"}<=cues.keys() or cues["result"]-cues["act"]<18
            or scene["duration"]-cues["result"]<max(15,hold)):
        raise ValueError(f"{sid}: insufficient time for distinct arrivals and a hold. Use auto with inspect.")


def inspect_plan(movie, placements):
    issues=[]
    last=None
    for i,s in enumerate(movie["scenes"]):
        try:
            outcomes.check(s,i,placements," ".join(r["line"] for r in movie["scenes"][:i+1]))
            check_queue(s,i,placements)
            copy_safety(s,i,placements)
            if s.get("code"):
                check_numeric(s["code"])
            if i==0 and (s["preview"]!="hook" or len(s["line"].split())>7):
                issues.append("Opening needs one concise question")
            if s["layout"]=="end" and (s["duration"]!=CTA_FRAMES or s["start"]+CTA_FRAMES!=movie["frames"]):
                issues.append("CTA must cover the final five seconds")
            if s["layout"]==last:
                issues.append(f"{s['id']}: consecutive layout {last}")
            last=s["layout"]
            if placements.get("requirements"):
                visible=exposed(s,placements)
                for name in visible:
                    check_edit(s["id"],visible,name,value(s,name))
        except ValueError as exc:
            issues.append(f"{s['id']}: {exc}")
    return issues
