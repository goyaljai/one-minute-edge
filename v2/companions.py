"""Build the pilot's recording material directly from the approved frame clock."""
from pathlib import Path

from contracts import FPS, MAX_FRAMES, MOVIE, WRITING, validate
from jobs import read, write, job_app


def timestamp(frame, srt=False):
    minutes, millis = divmod(round(frame*1000/FPS), 60000)
    seconds, millis = divmod(millis, 1000)
    if srt:
        return f"00:{minutes:02}:{seconds:02},{millis:03}"
    return f"{minutes:02}:{seconds:02}.{millis:03}"


def save_text(path: Path, lines):
    temporary = path.with_name(path.name + ".partial")
    temporary.write_text("\n".join(lines).rstrip()+"\n",encoding="utf-8")
    temporary.replace(path)


def recording_material(job, config):
    movie = validate(MOVIE, read(job/"scenes.json"))
    writing = validate(WRITING, read(job/"writing.json"))
    app=job_app(job,config)
    if movie["appName"] != app["name"]:
        raise ValueError("App configuration changed since approval")
    guide = ["# " + movie["topic"], "",
             "Silent video · Read the opening title once. Follow each cue and leave space for the pause.",
             "Illustrative example." + ("" if (job/"logo.png").is_file() else " Draft · app logo pending."), "",
             "| Window | Line | Delivery | Stress |",
             "| --- | --- | --- | --- |"]
    ledger = {"claims":writing["claims"], "lines":[]}
    claims = {entry["id"] for entry in writing["claims"]}
    subtitles = []
    cursor = 0
    count = 0
    for scene in movie["scenes"]:
        start = scene["start"]
        end = start + scene["duration"]
        if start != cursor or end > MAX_FRAMES or FPS*len(scene["line"].split()) > 2.5*scene["duration"]:
            raise ValueError("Invalid recording window on "+scene["id"])
        if (scene["tag"] == "fact" and not scene["claimIds"]) or not set(scene["claimIds"]) <= claims:
            raise ValueError("Missing claim in recording ledger")
        ledger["lines"].append({key:scene[key] for key in ("id","line","tag","claimIds")})
        window = f"{timestamp(start)} – {timestamp(end)}"
        row = [window, scene["line"], scene["delivery"], scene["stress"]]
        guide.append("| " + " | ".join(s.replace("|",r"\|").replace("\n"," ") for s in row)+" |")
        words = []
        for group in scene["captions"]:
            if cursor != start+group["start"]:
                raise ValueError("Caption gap or overlap")
            count += 1
            last = cursor + group["duration"]
            subtitles.extend([str(count),timestamp(cursor,True)+" --> "+timestamp(last,True),
                              " ".join(group["words"]),""])
            words.extend(group["words"])
            cursor = last
        if cursor != end or " ".join(words) != scene["line"]:
            raise ValueError("Caption text or timing does not match recording line")
    if cursor != movie["frames"]:
        raise ValueError("Recording window does not cover the whole video")
    save_text(job/"recording_script.md",guide)
    save_text(job/"captions.srt",subtitles)
    write(job/"sources.json",ledger)
    save_text(job/"post.txt",[movie["topic"],"",writing["description"],"",movie["appName"],
                               app["storeUrl"] or "[Draft · Google Play listing pending]"])
    return {"lines":len(ledger["lines"]), "captionGroups":count, "frames":cursor}
