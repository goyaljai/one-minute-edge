"""One integer clock for pictures, timed captions and the recording guide."""
import math
import re

from calculations import check_numeric
from contracts import CATALOG, CTA_FRAMES, FPS, LINE, MAX_FRAMES, MOVIE, SCRIPT, TOPIC, validate


class NeedsRewrite(ValueError):
    pass


def token(word):
    return word.casefold().strip(".,?!…:;()[]'‘’“”\"")


# These connective words may stay in dialogue but should never receive a cue.
CONNECTORS=frozenset("""the a an at it i to is of on if for from as and its with before when of in our
they this was during will can can't cannot you we your my all do does while then than that these those do
have has had he she or so only again about how which what where why there here enough your it's their our
into who one’s who’s also still are did along by most without up after ya pe ko thi ke hai hi aur bhi par
kya ho ki ke hai nahi se ka kya hain karein aap hum ko jab unke usse kar jaise liye mein toh kyun
tay karta karte karti karna kiya kiye banata banati banate rahi raha padta rakhe rakhna chahiye karo kijiye
karegi milega milegi milta milti banaiye karke milkar lekin us par tak se har kab ek
get gets takes take tell happens happen alone question need needs share about very really typical
some just every an is your only still should could make need and represent represents what how can create""".split())


def significant(word):
    w=token(word).replace("’","'")
    return bool(w and w not in CONNECTORS and any(c.isalnum() for c in w))


def reflow(groups):
    """Repair a dangling glue-word group without changing text, order or reading duration."""
    words=" ".join(groups).split()
    boundaries=set()
    n=0
    for g in groups:
        n+=len(g.split())
        boundaries.add(n)
    best={0:(0,[])}
    for j in range(1,n+1):
        choices=[]
        for i in range(max(0,j-4),j):
            if i not in best or not any(map(significant,words[i:j])):
                continue
            cost,parts=best[i]
            phrase=" ".join(words[i:j])
            penalty=(j not in boundaries)*4+sum(i<k<j for k in boundaries)*4
            if len(phrase)>25 and j-i>1:
                continue
            penalty+=max(0,len(phrase)-24)**2+(j-i==1)*5
            penalty+=int(not significant(words[j-1]))
            choices.append((cost+penalty,[*parts,phrase]))
        if choices:
            best[j]=min(choices)
    if n not in best:
        raise NeedsRewrite("This phrase needs a concrete term for emphasis")
    return best[n][1]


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
        candidates=[i for i,w in enumerate(words) if significant(w)]
        highlight=max(candidates or range(len(words)),key=lambda i:(
            token(words[i])==token(emphasis), any(c.isdigit() for c in words[i]),
            words[i].isupper(), len(token(words[i]))))
        captions.append(dict(words=words, highlight=highlight, start=previous, duration=end - previous))
        previous = end
    return captions


def validate_brief(brief):
    validate(TOPIC, brief)
    if len(brief["hook"].split()) > 7:
        raise NeedsRewrite("Opening text exceeds seven words")
    return brief


def verify_illustration(chart, lines):
    """Spoken observations have to be demonstrable on the chosen instrument."""
    if "rates" not in chart:
        return
    intervals=[1000/r for r in chart["rates"]]
    shown=[*intervals,chart["workMs"],chart["uiMs"],chart["workMs"]-intervals[1]]
    for line in lines:
        # Named misses are legitimate when the separate expected/actual data is
        # present. Never turn an interval or a CPU slice into a deadline.
        if re.search(r"\bdeadlines?\b",line,re.I) and (
                not chart.get("presentation") or re.search(r"\d|\b(refresh|Hz|ms|milliseconds?)\b",line,re.I)
                or not re.search(r"\b(miss(?:ed|es|ing)?|expected|actual|exceeded|compare|Perfetto)\b",line,re.I)):
            raise NeedsRewrite("A refresh interval is not a deadline. Refer to expected and actual display events separately.")
        for value,unit in re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(Hz|ms|milliseconds?)\b",line,re.I):
            number=float(value)
            if unit.lower()=="hz":
                if number not in chart["rates"]:
                    raise NeedsRewrite("Use only the two supplied refresh rates")
            elif not any(abs(number-t)<=.051 for t in shown):
                raise NeedsRewrite(f"{value} ms is not shown. Use only the recorded task times or refresh intervals")


def schedule(script, selection, wps):
    """Calculate reading windows before requesting any visual direction."""
    if not 0 < wps <= 2.5:
        raise ValueError("Invalid reading speed")
    hooks = script["hooks"]
    verify_illustration(script["diagram"],[*hooks,*[b["line"] for b in script["beats"]]])
    if script["language"]=="hinglish" and any(re.search(r"[\u0900-\u097f]",s) for s in
            (*hooks,script["rationale"],script["description"],*[b["delivery"] for b in script["beats"]])):
        raise NeedsRewrite("Keep copy, hooks and directions in Roman script")
    if len(set(hooks)) != 3 or any(len(h.split()) > 7 for h in hooks):
        raise NeedsRewrite("Provide three distinct hooks of at most seven words")
    if type(selection) is not int or not 0 <= selection < len(hooks):
        raise ValueError("Select a hook")
    known = {c["id"] for c in script["claims"]}
    if len(known) != len(script["claims"]):
        raise ValueError("Duplicate source")
    beats = script["beats"]
    windows = []
    if beats[-1]["line"] != ("Play Store se app download karo." if script["language"]=="hinglish"
                             else "Download the app from the Play Store."):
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
                limit=math.floor((8-beat["pause"])*wps)
                raise NeedsRewrite(f"{beat['id']} needs {frames/FPS:.2f}s at {wps} words/s. "
                                   f"Rewrite only this sentence in at most {limit} words. Keep its pause, ID and evidence.")
        if any(not 1<=len(g.split())<=4 for g in beat["groups"]):
            raise NeedsRewrite(f"Use one to four words per caption in {beat['id']}")
        windows.append((beat, frames))
    total = sum(frames for _, frames in windows)
    if total > MAX_FRAMES:
        raise NeedsRewrite(f"{total} frames exceed 75 seconds. Shorten the script.")
    return windows


def validate_diagram(chart):
    family=chart.get("kind","trace")
    if family=="story":
        names={p["slot"] for p in chart["props"]}
        subjects={p["subject"].strip().casefold() for p in chart["props"]}
        used={s[k] for s in chart["steps"] for k in ("source","target")}
        if names!=used or len(names)!=len(chart["props"]) or len(subjects)!=len(names):
            raise ValueError("Supply one distinct prop brief per referenced slot and no unused props")
    elif family=="trace":
        if not chart["uiMs"] < 1000/chart["rates"][1] < chart["workMs"] < 1000/chart["rates"][0]:
            raise ValueError("Measurements do not support a missed interval followed by recovery")
        if "presentation" in chart:
            times=chart["presentation"]
            if not times["before"]>times["target"]==times["after"]:
                raise ValueError("The example must show a late presentation and a successful retest")
    elif family=="classifier":
        a,b=chart["baseline"],chart["trial"]
        if (not 1<=sum(a.values())<=100 or sum(a.values())!=sum(b.values()) or
            a["tp"]+a["fn"]!=b["tp"]+b["fn"] or not 0<a["tp"]+a["fn"]<sum(a.values()) or
            chart["positive"].casefold()==chart["negative"].casefold()):
            raise ValueError("Both matrices need the same cases and the same two classes")
    elif family=="classifier_single":
        values=chart["counts"]
        total=sum(values.values())
        if (not 1<=total<=10000 or not 0<values["tp"]+values["fn"]<total or
            chart["positive"].strip().casefold()==chart["negative"].strip().casefold()):
            raise ValueError("A single matrix needs one nonempty test set and two distinct classes")
    elif family=="decoder":
        if (len(set(chart["prefixes"]))!=2 or any(sum(row)!=100 or row[2]>=100 for row in chart["weights"]) or
                any(len({x.strip() for x in row if x.strip()})!=2 for row in chart["continuations"])):
            raise ValueError("Use distinct contexts and tokens. All probability rows must sum to 100")
    return family


def compile_movie(brief, script, selection, wps, app_name):
    validate_brief(brief)
    validate(SCRIPT, script)
    if script["topicId"] != brief["id"] or len(script["beats"]) != len(script["shots"]):
        raise ValueError("Mismatched brief or missing direction")
    chart = script["diagram"]
    family=validate_diagram(chart)
    if family=="story" and len(chart["steps"])!=len(script["beats"])-2:
        raise ValueError("Plan one demonstration for each middle beat")
    windows = schedule(script, selection, wps)
    cursor = 0
    scenes = []
    for i, ((beat,frames),shot) in enumerate(zip(windows,script["shots"],strict=True)):
        if beat["id"] != shot["id"] or any(s["id"] == beat["id"] for s in scenes):
            raise ValueError("Scene IDs must be unique and match their lines")
        if shot.get("code"):
            check_numeric(shot["code"])
        layout = CATALOG[shot["layout"]]
        if (layout["family"] not in {"all",family} and
            not (family=="classifier_single" and layout["family"]=="classifier" and shot["layout"] not in {"triage","verdict"}) and
            not (layout["family"]=="explainer" and family!="trace")):
            raise ValueError("Layout requires a different diagram")
        if (i==len(windows)-1) != (shot["layout"]=="end") or (i==0) != (layout.get("preview")=="hook"):
            raise ValueError("Invalid opening or closing layout")
        if scenes and scenes[-1]["layout"] == shot["layout"]:
            raise ValueError("Adjacent scenes need different compositions")
        events = [dict(offset=round(e["at"] * frames), action=e["action"]) for e in shot["events"]]
        offsets = [e["offset"] for e in events] + [frames]
        if offsets[0] or any(not 0 < b - a <= FPS * 3 for a, b in zip(offsets, offsets[1:])):
            raise ValueError(f"Unordered or sparse events on {beat['id']}")
        if chart["illustrative"] and family=="trace":
            copy = " ".join((shot["title"], *shot["copy"].values()))
            verify_illustration(chart,[copy])
            if shot["layout"] in {"scope", "focus", "replay", "receipts"} and not re.search(
                    "illustrative|example", shot["copy"]["label"], re.I):
                raise ValueError("Example traces must be labelled illustrative")
        if [e["action"] for e in events] != layout["sequence"]:
            raise ValueError(f"Unsupported event sequence for {shot['layout']}")
        if shot["characters"] and not layout["actor"]:
            raise ValueError(f"No actor space in {shot['layout']}")
        if ("kind" in chart or "presentation" in chart) and layout.get("presenter"):
            if not shot["characters"] or shot["characters"][0]["id"]!="bit":
                raise ValueError(f"Give Bit a cue in the {shot['layout']} presenter slot")
        scenes.append({
            **{k: beat[k] for k in LINE}, **shot, "format": script["format"],
            "start": cursor, "duration": frames, "diagram": script["diagram"],
            "events": events, "captions": caption_groups(beat["groups"], beat["stress"], frames)
        })
        cursor += frames
    previews = [s["preview"] for s in scenes if s["preview"]]
    if previews != ["hook","diagnosis","result"] or any(
        s["preview"] and s["preview"]!=CATALOG[s["layout"]].get("preview") for s in scenes):
        raise ValueError("Select hook, diagnosis and result in order on eligible layouts")
    return validate(MOVIE, dict(version=1, language=script["language"], topic=brief["title"],
                                fps=FPS, frames=cursor, scenes=scenes, appName=app_name, draft=True))
