"""Audit the silent motion excerpt against its source timeline. Export only decoded stills."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image,ImageChops,ImageStat

from config import ROOT
from frame_audit import check_clock,inspect_frames,thumbnails
from jobs import read,write

LABELS={"focus_zoom":"Focus zoom","morph":"Phone to trace","count_up":"Count and gauge"}


def verify_study(job):
    clip=job/"motion.mp4"
    seen=read(job/"layout.json")
    if [row["frame"] for row in seen]!=list(range(360)) or any(r["issues"] or not r["count"] for r in seen):
        raise ValueError("Missing or flagged layouts in the 360 frames")
    result=subprocess.run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(clip)],
                          capture_output=True,check=True,timeout=30)
    metadata=json.loads(result.stdout)
    stream,=metadata["streams"]
    needed=dict(codec_name="h264",codec_type="video",pix_fmt="yuv420p",color_space="bt709",
                color_primaries="bt709",color_transfer="bt709",width=1080,height=1920,
                r_frame_rate="30/1",avg_frame_rate="30/1",nb_frames="360")
    if result.stderr or any(stream.get(k)!=v for k,v in needed.items()) or float(metadata["format"]["duration"])!=12:
        raise ValueError("Study encoding mismatch")
    check_clock(clip,360)
    data=read(job/"samples.json")
    refs={}
    frames=[i for m in data for i in m["frames"]]
    if len(frames)!=9 or frames!=sorted(set(frames)):
        raise ValueError("Expected nine distinct ordered samples")
    for i in frames:
        with Image.open(job/f"frame-{i}.png") as png:
            refs[i]=png.convert("RGB").resize((270,480),Image.Resampling.BOX)
    audit=inspect_frames(thumbnails(clip),refs)
    if (audit["frames"]!=360 or audit["blankFrames"] or audit["longestLowChangeFrames"]>90
            or max(audit["referenceMeanAbsoluteError"].values())>5):
        raise ValueError("Review image integrity, timing or changes before publishing")
    write(job/"decoded.json",audit)
    select="+".join(f"eq(n\\,{i})" for i in frames)
    subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-xerror","-threads","1","-filter_threads","1",
        "-i",str(clip),"-map","0:v:0","-vf","select="+select,"-fps_mode","passthrough",
        "-threads","1",str(job/"still-%d.png")],check=True,timeout=90)
    groups=[]
    for m in data:
        samples=[]
        for stage,i in zip(["Before","Peak","After"],m["frames"],strict=True):
            filename=f"still-{frames.index(i)+1}.png"
            with Image.open(job/filename) as image:
                if image.size!=(1080,1920):
                    raise ValueError("Bad decoded frame")
            samples.append(dict(file=filename,frame=i,stage=stage))
        groups.append(dict(name=LABELS[m["move"]],frames=samples))
    info=dict(title=read(job/"scenes.json")["topic"],groups=groups,hash=sha256(clip.read_bytes()).hexdigest())
    write(job/"proof.json",info)
    return audit


if __name__=="__main__":
    print(verify_study(ROOT/".work/motion-study/jobs"/(ROOT/".work/motion-folder").read_text().strip()))
