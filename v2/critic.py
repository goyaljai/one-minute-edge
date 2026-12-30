"""Independent read-only review of one encoded film using its actual frames."""
from hashlib import sha256
import json
import subprocess

from agent import ask
from config import ROOT
from contracts import FPS, array, integer, obj, one, text, validate
from jobs import read, write

DIMENSIONS = ("hook", "curiosity", "fun", "accuracy", "mutedClarity", "sleekness", "cta")
PATCH = obj(field=one("title","copy.label","copy.result","copy.detail"), value=text(38))
FINDING = obj(sceneId=text(32), frame=integer(), severity=one("minor","major","critical"),
              observation=text(450), suggestion=text(450),
              patch={"anyOf":[PATCH,{"type":"null"}]})
REVIEW = obj(scores=obj(**{k:integer(1,5) for k in DIMENSIONS}), verdict=text(640),
             limits=text(500), findings=array(FINDING,0,14))


def samples(movie):
    index=[]
    for scene in movie["scenes"]:
        start=scene["start"]
        n=scene["duration"]
        frames=[start+min(FPS//2,n//4),start+n//2,start+n-FPS//2]
        index.append(dict(sceneId=scene["id"],frames=frames,line=scene["line"],
                          tag=scene["tag"],layout=scene["layout"],claimIds=scene["claimIds"]))
    return index


def contact_sheets(job, index):
    folder=job/"review"
    folder.mkdir(mode=0o700,exist_ok=True)
    offsets=[n for row in index for n in row["frames"]]
    select="+".join(f"eq(n\\,{n})" for n in offsets)
    graph=(f"select={select},scale=360:640:flags=lanczos,setsar=1,"
           "tile=3x3:nb_frames=9:padding=5:margin=5:color=0xDDD7CE")
    result=subprocess.run(["ffmpeg","-nostdin","-y","-v","error","-xerror","-threads","1",
                           "-filter_threads","1","-i",str(job/"video.mp4"),"-map","0:v:0",
                           "-vf",graph,"-fps_mode","passthrough","-threads","1",str(folder/"page-%02d.png")],
                          capture_output=True,timeout=180)
    if result.returncode:
        raise ValueError("Could not decode the critic's review frames")
    pages=[folder/f"page-{i+1:02}.png" for i in range((len(index)+2)//3)]
    if any(not p.is_file() for p in pages):
        raise ValueError("Incomplete review contact sheets")
    write(folder/"index.json",index)
    return pages


def assess(response, index):
    validate(REVIEW,response)
    by_id={row["sceneId"]:row for row in index}
    for issue in response["findings"]:
        row=by_id.get(issue["sceneId"])
        if not row or issue["frame"] not in row["frames"]:
            raise ValueError("Cite a supplied frame of the affected scene")
        if issue["patch"] is not None and row["layout"] in {"hero","teaser","end"}:
            raise ValueError("No patch allowed to the approved opening or closing")
    if min(response["scores"].values())<4 and not response["findings"]:
        raise ValueError("Low scores need a specific finding")
    return response


def review_export(job,config,invoke=ask):
    movie=read(job/"scenes.json")
    digest=sha256((job/"video.mp4").read_bytes()).hexdigest()
    target=job/"review.json"
    index=samples(movie)
    if target.is_file():
        existing=read(target)
        if existing["videoHash"]!=digest:
            raise ValueError("This review belongs to a different export")
        return assess(existing["assessment"],index)
    pages=contact_sheets(job,index)
    brief = read(job/"brief.json")
    evidence=dict(topic={k:brief[k] for k in ("title","format","required","reject")}, rows=index,
                  claims=read(job/"sources.json")["claims"], fps=FPS,
                  timing=read(job/"frames.json"))
    prompt=(ROOT/"reviewer.txt").read_text()+"\n"+json.dumps(evidence,ensure_ascii=False)
    review=invoke(config,"film critic",prompt,REVIEW,images=pages,check=lambda r:assess(r,index))
    write(target,dict(videoHash=digest,assessment=assess(review,index)))
    return review


def needs_attention(review):
    return (min(review["scores"].values())<4 or
            any(item["severity"]!="minor" for item in review["findings"]))
