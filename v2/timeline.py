"""One integer clock for pictures, timed captions and the recording guide."""
import math
import re

from contracts import CATALOG, CTA_FRAMES, FPS, LINE, MAX_FRAMES, MOVIE, SCRIPT, TOPIC, validate


class NeedsRewrite(ValueError):
    pass


def token(word):
    return word.casefold().strip(".,?!…")


def caption_groups(groups, emphasis, duration):
    total = sum(len(group.split()) for group in groups)
    captions = []
    previous = 0
    count = 0
    for group in groups:
        words = group.split()
        if not 1 <= len(words) <= 4:
            raise NeedsRewrite(f"Use one to four words in {group!r}")
        count += len(words)
        end = round(duration * count / total)
        # One editorial accent per phrase. It is not a measured word onset.
        highlight = next((i for i, w in enumerate(words) if token(w) == token(emphasis)),
                         max(range(len(words)), key=lambda i: (any(c.isdigit() for c in words[i]),
                                                               len(token(words[i])))))
        captions.append(dict(words=words, highlight=highlight, start=previous, duration=end - previous))
        previous = end
    return captions


def validate_brief(brief):
    validate(TOPIC, brief)
    if len(brief["hook"].split()) > 7:
        raise NeedsRewrite("Opening text exceeds seven words")
    return brief


def schedule(script, selection, wps):
    """Calculate reading windows before requesting any visual direction."""
    if not 0 < wps <= 2.5:
        raise ValueError("Invalid reading speed")
    hooks = script["hooks"]
    if len(set(hooks)) != 3 or any(len(h.split()) > 7 for h in hooks):
        raise NeedsRewrite("Provide three distinct hooks of at most seven words")
    if type(selection) is not int or not 0 <= selection < len(hooks):
        raise ValueError("Select a hook")
    known = {c["id"] for c in script["claims"]}
    if len(known) != len(script["claims"]):
        raise ValueError("Duplicate source")
    beats = script["beats"]
    windows = []
    if beats[-1]["line"] != "Play Store se app download karo.":
        raise NeedsRewrite("Use only the approved download invitation")
    for i, beat in enumerate(beats):
        if i == 0 and hooks[selection] != beat["line"]:
            words = hooks[selection].split()
            beat = dict(beat, line=hooks[selection], stress=token(words[-1]),
                        groups=[" ".join(words[n:n+4]) for n in range(0, len(words), 4)])
        line = beat["line"]
        if " ".join(beat["groups"]) != line or token(beat["stress"]) not in map(token, line.split()):
            raise NeedsRewrite(f"Check caption text and stress word for {beat['id']}")
        if script["language"] == "hinglish" and re.search(r"[\u0900-\u097f]", line):
            raise NeedsRewrite("Keep the recording script in Roman letters")
        if not set(beat["claimIds"]) <= known or (beat["tag"] == "fact" and not beat["claimIds"]):
            raise ValueError(f"Unverified claim on {beat['id']}")
        count = len(line.split())
        frames = math.ceil((count / wps + beat["pause"]) * FPS)
        final = i == len(beats) - 1
        if final:
            if frames > CTA_FRAMES:
                raise NeedsRewrite("Invitation too long for five seconds")
            frames = CTA_FRAMES
        elif i == 0:
            frames = max(2 * FPS, frames)
            if frames > 4 * FPS:
                raise NeedsRewrite("Shorten the opening")
        else:
            frames = max(4 * FPS, frames)
            if frames > 8 * FPS:
                raise NeedsRewrite(f"Split long beat {beat['id']}")
        windows.append((beat, frames))
    total = sum(frames for _, frames in windows)
    if total > MAX_FRAMES:
        raise NeedsRewrite(f"{total} frames exceed 75 seconds. Shorten the script.")
    return windows


def compile_movie(brief, script, selection, wps, app_name):
    validate_brief(brief)
    validate(SCRIPT, script)
    if script["topicId"] != brief["id"] or len(script["beats"]) != len(script["shots"]):
        raise ValueError("Mismatched brief or missing direction")
    chart = script["diagram"]
    if not chart["uiMs"] < 1000/chart["rates"][1] < chart["workMs"] < 1000/chart["rates"][0]:
        raise ValueError("Measurements do not support a missed interval followed by recovery")
    windows = schedule(script, selection, wps)
    cursor = 0
    scenes = []
    for i, ((beat,frames),shot) in enumerate(zip(windows,script["shots"],strict=True)):
        if beat["id"] != shot["id"] or any(s["id"] == beat["id"] for s in scenes):
            raise ValueError("Scene IDs must be unique and match their lines")
        if (i==len(windows)-1) != (shot["layout"]=="end") or (i==0) != (shot["layout"]=="hero"):
            raise ValueError("Invalid opening or closing layout")
        if scenes and scenes[-1]["layout"] == shot["layout"]:
            raise ValueError("Adjacent scenes need different compositions")
        events = [dict(offset=round(e["at"] * frames), action=e["action"]) for e in shot["events"]]
        offsets = [e["offset"] for e in events] + [frames]
        if offsets[0] or any(not 0 < b - a <= FPS * 3 for a, b in zip(offsets, offsets[1:])):
            raise ValueError(f"Unordered or sparse events on {beat['id']}")
        layout = CATALOG[shot["layout"]]
        if chart["illustrative"]:
            copy = " ".join((shot["title"], *shot["copy"].values()))
            if re.search(r"\bdeadline\b", copy, re.I):
                raise ValueError("Do not infer a scheduler deadline from the interval. Fix all affected labels.")
            if shot["layout"] in {"scope", "focus", "replay", "receipts"} and not re.search(
                    "illustrative|example", shot["copy"]["label"], re.I):
                raise ValueError("Example traces must be labelled illustrative")
        if [e["action"] for e in events] != layout["sequence"]:
            raise ValueError(f"Unsupported event sequence for {shot['layout']}")
        if shot["characters"] and not layout["actor"]:
            raise ValueError(f"No actor space in {shot['layout']}")
        scenes.append({
            **{k: beat[k] for k in LINE}, **shot, "format": script["format"],
            "start": cursor, "duration": frames, "diagram": script["diagram"],
            "events": events, "captions": caption_groups(beat["groups"], beat["stress"], frames)
        })
        cursor += frames
    previews = [(s["preview"], s["layout"]) for s in scenes if s["preview"]]
    if previews != [("hook","hero"), ("diagnosis","focus"), ("result","replay")]:
        raise ValueError("Select hook on hero, diagnosis on focus and result on replay, in order")
    return validate(MOVIE, dict(version=1, language=script["language"], topic=brief["title"],
                                fps=FPS, frames=cursor, scenes=scenes, appName=app_name, draft=True))
