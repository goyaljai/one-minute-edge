"""Shared render bindings. Copy in old files can be read but never silently shortened."""
import json
import re
from pathlib import Path

SPEC = json.loads((Path(__file__).parent / "motion/display.json").read_text())
FIELDS = SPEC["fields"]
LIMITS = {key: item["maxLength"] for key, item in FIELDS.items()}


def exposed(s, placements):
    chart = s.get("diagram", {}).get("presentation")
    facts = dict(hook=s.get("preview") == "hook", story=s.get("diagram", {}).get("kind") == "story",
                 code=bool(s.get("code")), instrument=s["id"] in placements.get("instruments", {}),
                 view=placements.get("views", {}).get(s["id"]), layout=s["layout"],
                 motion=s.get("move", {}).get("preset"), actor=bool(s.get("characters")),
                 ticks=bool(chart and s["copy"]["result"].replace(" ", "") ==
                            f"{chart['before']}→{chart['after']}"))
    return next(rule["show"] for rule in SPEC["rules"]
                if all(facts.get(k) in (v if isinstance(v, list) else [v])
                       for k, v in rule["when"].items()))


def value(scene, field):
    return scene["copy"][field[5:]] if field.startswith("copy.") else scene[field]


def display_bindings(scene, position, placements):
    fields = exposed(scene, placements)
    visible = {k: value(scene, k) for k in fields}
    if scene.get("preview") == "hook":
        visible["title"] = scene["line"]
    elif scene.get("code"):
        visible["code"] = scene["code"]
    elif scene["id"] in placements.get("instruments", {}):
        visible["instrument"] = placements["instruments"][scene["id"]]["kind"]
    elif scene["diagram"].get("kind") == "story" and 0 < position <= len(scene["diagram"]["steps"]):
        row = scene["diagram"]["steps"][position-1]
        visible.update({"demonstration."+key:row[key] for key in ("sourceLabel","targetLabel","outcome")})
    return dict(patchFields=fields,patchLimits={k:LIMITS[k] for k in fields},displayText=visible)


def check_edit(scene_id, fields, field, proposed):
    reasons=[]
    if field not in fields or field not in LIMITS:
        reasons.append(f"{field} is hidden or locked. Use visible patchFields {list(fields)} or a null patch")
    if field in LIMITS and len(proposed)>LIMITS[field]:
        reasons.append(f"{field} has {len(proposed)} characters, maximum {LIMITS[field]}. Rewrite it in full")
    if not proposed.strip() or any(ord(c)<32 or ord(c)==127 for c in proposed):
        reasons.append("Use printable single-line text")
    if reasons:
        raise ValueError(f"{scene_id}: " + ". ".join(reasons))


def check_visible(scene,placements):
    fields=exposed(scene,placements)
    for field in fields:
        check_edit(scene['id'],fields,field,value(scene,field))


def validate_edits(before, after, placements):
    for a,b in zip(before["scenes"],after["scenes"],strict=True):
        for field in LIMITS:
            if value(a,field)!=value(b,field):
                check_edit(b["id"],exposed(b,placements),field,value(b,field))


# Directions are private, including apparently harmless short production cues.
_NOTE=re.compile(r"(?i)(?:^\s*(?:\[(?:direction|cut|camera|vfx|shot|scene|animation|b-roll)\b|(?:shot|scene|frame|beat)\s*#?\d+\s*[-:.)]|(?:art direction|storyboard|camera direction|director|visual note|motion cue|on.screen text|cut to|b-roll|lower third)\s*[:\-]|(?:zoom (?:in|out)|pan (?:left|right)|fade (?:in|out)|wipe (?:to|left|right)|hold (?:for|on))\b)|\b(?:data-box|focus_zoom|map_dive|push_in|count_up)\b)")


def copy_safety(scene, position, placements):
    visible=display_bindings(scene,position,placements)["displayText"]
    words=[scene["line"], *(v for k,v in visible.items() if isinstance(v,str) and k!="instrument")]
    if scene.get("code"):
        words.extend([*scene["code"]["lines"],scene["code"]["resultLabel"],*scene["code"]["result"]])
    if scene.get("move",{}).get("label"):
        words.append(scene["move"]["label"])
    note=scene.get("delivery","").strip().casefold()
    for v in words:
        if _NOTE.search(v) or (len(note)>10 and note==v.strip().casefold()):
            raise ValueError(f"{scene['id']}: private production direction in public copy. Supply audience text")
