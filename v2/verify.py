"""Read-only acceptance checks for the stills and the single pilot export."""
from fractions import Fraction
import json
import subprocess

from PIL import Image
from contracts import FPS, MAX_FRAMES, CTA_FRAMES
from jobs import read
from frame_audit import measure_again


def check_previews(job):
    movie = read(job / "scenes.json")
    previews = read(job / "previews.json")
    if [p["role"] for p in previews] != ["hook", "diagnosis", "result"]:
        raise ValueError("Missing review still")
    for frame in previews:
        role = frame["role"]
        scene = next((s for s in movie["scenes"] if s["preview"] == role), None)
        if not scene or frame["scene"] != scene["id"]:
            raise ValueError(f"Wrong scene for {role}")
        offset = frame["frame"] - scene["start"]
        if not 0 <= offset < scene["duration"]:
            raise ValueError(f"Stale {role} frame")
        if role == "hook" and (frame["frame"] > FPS / 2 or len(scene["line"].split()) > 7):
            raise ValueError("Opening out of bounds")
        with Image.open(job / (role + ".png")) as png:
            if png.format != "PNG" or png.size != (1080, 1920):
                raise ValueError(f"Wrong {role} format or dimensions")
            if max(high - low for low, high in png.convert("RGB").getextrema()) < 20:
                raise ValueError(f"Blank {role} preview")
    return previews


def check_streams(probe, movie):
    frames = movie["frames"]
    last = movie["scenes"][-1]
    if (not 0 < frames <= MAX_FRAMES or last["layout"] != "end" or
            last["duration"] != CTA_FRAMES or last["start"] + CTA_FRAMES != frames):
        raise ValueError("Duration or final invitation timing is invalid")
    streams = probe["streams"]
    if len(streams) != 1:
        raise ValueError("Expected exactly one video stream with no other tracks")
    stream = streams[0]
    required = dict(codec_type="video", codec_name="h264", width=1080, height=1920,
                    pix_fmt="yuv420p", color_space="bt709", color_transfer="bt709",
                    color_primaries="bt709")
    for key, value in required.items():
        if stream.get(key) != value:
            raise ValueError(f"Expected {key}={value}")
    if int(stream["nb_read_frames"]) != frames or any(
            Fraction(stream[key]) != FPS for key in ("r_frame_rate", "avg_frame_rate")):
        raise ValueError("Decoded frame count or rate differs from timeline")
    for record in (stream, probe["format"]):
        duration = Fraction(record["duration"])
        if duration > MAX_FRAMES / FPS or abs(duration - Fraction(frames, FPS)) > Fraction(1, 1000):
            raise ValueError("File duration differs from timeline")
    return required


def check_mp4(job):
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-threads", "1", "-count_frames", "-show_streams",
        "-show_format", "-of", "json", str(job / "video.mp4")
    ], capture_output=True, check=True, timeout=180)
    if probe.stderr:
        raise ValueError("Decode errors found in MP4")
    metadata = json.loads(probe.stdout)
    movie = read(job / "scenes.json")
    result = check_streams(metadata, movie)
    frames = read(job / "layout.json")
    if [r["frame"] for r in frames] != list(range(movie["frames"])):
        raise ValueError("Incomplete layout measurements")
    failures = [r for r in frames if r["issues"] or not r["count"]]
    rechecked=0
    if failures and all(r["count"] for r in failures) and (job/"measurement/layout.json").is_file():
        rechecked=measure_again(job,frames)
    if len(failures)!=rechecked:
        raise ValueError(f"Layout needs review at frame {failures[0]['frame']}. See layout.json.")
    return dict(**result, frames=movie["frames"], fps=movie["fps"],
                measuredFrames=len(frames), remeasuredFrames=rechecked, duration=metadata["format"]["duration"])
