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


def measure_again(job, rows):
    """Permit instrumentation fixes only on a visually matching set of stills.

    Keep the original measurements. Recheck every flagged frame and reject even
    a local change to the picture. An unmatched export stays in review.
    """
    directory=job/"measurement"
    indices=[row["frame"] for row in rows if row["issues"]]
    measured=read(directory/"layout.json")
    if (not 1<=len(indices)<=100 or [s["frame"] for s in measured]!=indices
            or any(row["issues"] or row["count"]!=rows[row["frame"]]["count"] for row in measured)):
        raise ValueError("Unresolved layout on the remeasured frames")
    select="+".join(f"eq(n\\,{i})" for i in indices)
    cmd=["ffmpeg","-nostdin","-v","error","-xerror","-threads","1","-filter_threads","1",
         "-i",str(job/"video.mp4"),"-map","0:v:0","-vf","select="+select,
         "-fps_mode","passthrough","-threads","1","-pix_fmt","rgb24","-f","rawvideo","-"]
    errors=[]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
        try:
            for index in indices:
                frame=Image.frombytes("RGB",(1080,1920),proc.stdout.read(1080*1920*3))
                with Image.open(directory/f"{index}.png") as still:
                    if still.size!=frame.size:
                        raise ValueError("Wrong remeasurement resolution")
                    diff=ImageChops.difference(frame,still.convert("RGB"))
                # H.264 4:2:0 changes edges. Check the average and local 40x40 tiles.
                mean=max(ImageStat.Stat(diff).mean)
                local=max(hi for _,hi in diff.resize((27,48),Image.Resampling.BOX).getextrema())
                if mean>3 or local>15:
                    raise ValueError(f"New still does not match encoded frame {index}")
                errors.append(dict(frame=index,mean=round(mean,3),tile=local))
            if proc.stdout.read(1) or proc.wait(timeout=30):
                raise ValueError("Could not verify original frames")
        finally:
            if proc.poll() is None:
                proc.kill()
    write(directory/"comparison.json",errors)
    return len(errors)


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
