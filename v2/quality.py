"""Non-negotiable scene constraints independent of editorial scores."""
from calculations import check_numeric
from display import copy_safety, check_visible
from contracts import CTA_FRAMES


def inspect_plan(movie, placements):
    issues=[]
    last=None
    for i,s in enumerate(movie["scenes"]):
        try:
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
                check_visible(s,placements)
        except ValueError as exc:
            issues.append(f"{s['id']}: {exc}")
    return issues
