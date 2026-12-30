"""Inspect the decoded movie in display order, including frames between cues."""
from fractions import Fraction
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryFile

from PIL import Image, ImageChops, ImageStat
from contracts import FPS
from jobs import read, write

WIDTH, HEIGHT = 270, 480


def check_clock(path: Path, expected: int):
    # Averages alone can hide variable presentation intervals.
    probe = subprocess.run(["ffprobe", "-v", "error", "-threads","1", "-select_streams","v:0",
                            "-show_entries", "stream=time_base:frame=best_effort_timestamp",
                            "-of", "json", str(path)],capture_output=True,check=True,timeout=180)
    if probe.stderr:
        raise ValueError("Decoder reported an error reading timestamps")
    data = json.loads(probe.stdout)
    tick = Fraction(data["streams"][0]["time_base"])
    if len(data["frames"]) != expected:
        raise ValueError("Frame timestamps incomplete")
    for i, frame in enumerate(data["frames"]):
        if abs(Fraction(frame["best_effort_timestamp"])*tick-Fraction(i,FPS))>tick/2:
            raise ValueError(f"Off-clock video frame {i}")


def thumbnails(path):
    """Stream small RGB frames without creating an uncompressed copy on disk."""
    command = ["ffmpeg","-nostdin","-v","error","-xerror","-threads","1","-filter_threads","1",
               "-i",str(path),"-map","0:v:0","-vf",f"scale={WIDTH}:{HEIGHT}:flags=area",
               "-fps_mode","passthrough","-threads","1","-pix_fmt","rgb24","-f","rawvideo","-"]
    size = WIDTH*HEIGHT*3
    with TemporaryFile(dir=path.parent) as diagnostics, subprocess.Popen(
            command,stdout=subprocess.PIPE,stderr=diagnostics) as proc:
        try:
            while data := proc.stdout.read(size):
                if len(data)!=size:
                    raise ValueError("Incomplete video frame")
                yield Image.frombytes("RGB",(WIDTH,HEIGHT),data)
            if proc.wait(timeout=30):
                raise ValueError("Frame decode failed")
        finally:
            if proc.poll() is None:
                proc.kill()


def inspect_frames(frames, references):
    # Ignore UI-reserved strips. Compare with the last visibly changed image,
    # so compression noise does not count as a new visual event.
    anchor = None
    longest = 0
    anchor_index = 0
    total = 0
    empty, errors = [], {}
    for i, image in enumerate(frames):
        total += 1
        if i in references:
            diff = ImageChops.difference(image, references[i])
            errors[str(i)] = round(sum(ImageStat.Stat(diff).mean)/3,3)
        active = image.convert("L").crop((0,50,WIDTH,400))
        lo,hi = active.getextrema()
        if hi-lo < 18:
            empty.append(i)
        if anchor is None or sum(ImageChops.difference(active,anchor).histogram()[16:]) >= 0.005*WIDTH*350:
            anchor = active
            anchor_index = i
        longest = max(longest, i-anchor_index+1)
    return dict(frames=total, blankFrames=empty, longestLowChangeFrames=longest,
                referenceMeanAbsoluteError=errors)


def audit_movie(job):
    path = job / "video.mp4"
    movie = read(job/"scenes.json")
    check_clock(path,movie["frames"])
    references = {}
    for sample in read(job/"previews.json"):
        with Image.open(job/(sample["role"]+".png")) as png:
            references[sample["frame"]] = png.convert("RGB").resize((WIDTH,HEIGHT),Image.Resampling.BOX)
    report = inspect_frames(thumbnails(path),references)
    report["constantFrameRate"] = FPS
    report["method"] = ("Decoded in presentation order. A new visual state requires at least 0.5% of "
                        "safe-area pixels to differ by 16 luma levels. Editorial meaning requires review.")
    write(job/"frames.json",report)
    if report["frames"]!=movie["frames"] or report["blankFrames"]:
        raise ValueError("Missing or blank frames in the video")
    if report["longestLowChangeFrames"]>3*FPS:
        raise ValueError("More than three seconds with no significant pixel change")
    errors = report["referenceMeanAbsoluteError"]
    if len(errors)!=3 or max(errors.values())>5:
        raise ValueError("Video differs from the approved preview images")
    return report
