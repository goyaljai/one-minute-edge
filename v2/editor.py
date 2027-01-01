"""Owner-only changes, backed by one job revision at a time on the server."""
from hashlib import sha256
from contextlib import nullcontext
import json
import re
from time import time

from branding import current_logo, logo_id, save_logo
from contracts import SOURCE, WRITING, public_url, validate
from jobs import read,write,new_folder,lock,status,fingerprint
from timeline import schedule,token
from critic import DIMENSIONS, needs_attention
from config import validate_app
from jobs import job_app, require_writable, writable_job
from appearance import from_form


def clean(text, length, *, required=False):
    value=" ".join(text.split())
    if len(value)>length or (required and not value):
        raise ValueError(f"Enter between {1 if required else 0} and {length} characters")
    return value


def version(job):
    values=[logo_id(job)]
    for name in ['request','state','writing','selection','direction','approval','rating']:
        path=job/(name+'.json')
        if path.exists():
            values.append(read(path))
    return sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()


def editable(job,form,allowed):
    if read(job/"state.json")["stage"] not in allowed:
        raise ValueError("This stage is locked. Start a revision to make changes.")
    if form.get("version")!=version(job):
        raise ValueError("This draft changed on another device. Reload before editing.")


def request_fields(form):
    values=dict(title=clean(form.get("title",""),180,required=True),
                brief=clean(form.get("brief",""),3000),prompt=clean(form.get("prompt",""),1800),
                language=form.get("language","hinglish"),format=form.get("format","auto"))
    if form.get("appearancePresent") is not None:
        values["appearance"] = from_form(form)
    if values["format"] not in {"auto","A","B"} or values["language"] not in {"hinglish","english"}:
        raise ValueError("Choose a supported format and language")
    return values


def submit(config,form,job=None):
    if job is not None:
        require_writable(job)
    data=request_fields(form)
    defaults=job_app(job,config) if job else config.app
    data["app"]=validate_app(form.get("appName",defaults["name"]).strip(),
                             form.get("storeUrl",defaults["storeUrl"]).strip())
    action=form.get("intent","save")
    if action not in {"save","write","create"}:
        raise ValueError("Choose Create video, Save draft or Edit script first")
    data["automatic"]=action=="create"
    new=job is None
    if new:
        nonce=form.get("nonce","")
        if not re.fullmatch("[a-f0-9]{32}",nonce):
            raise ValueError("Refresh the New video page")
        with lock(config.data/"requests.lock"):
            index=config.data/"requests.json"
            submissions=read(index) if index.exists() else {}
            if nonce in submissions:
                return config.data/"jobs"/submissions[nonce]
            job=new_folder(config)
            write(job/"request.json",data)
            status(job,"brief","Brief saved")
            write(index,{**submissions,nonce:job.name})
    with lock(job/"state.lock"):
        if not new:
            editable(job,form,{"brief"})
        elif read(job/"state.json")["stage"]!="brief":
            raise ValueError("This draft is locked")
        write(job/"request.json",data)
        if action in {"write","create"}:
            status(job,"research_queued","Waiting for the research agent")
        else:
            status(job,"brief","Brief saved")
    return job


def revise(config,source):
    # Inherited sources are immutable. Opening a lock would change the imported tree.
    with lock(source/"state.lock") if writable_job(source) else nullcontext():
        if (source/"request.json").is_file():
            params=read(source/"request.json")
        else:
            brief=read(source/"brief.json")
            writing=read(source/"writing.json")
            params=dict(title=brief["title"],brief=writing["description"],prompt="",
                        language=writing["language"],format=writing["format"])
        target=new_folder(config)
        write(target/"request.json",params)
        write(target/"parent.json",{"id":source.name})
        if (source/"writing.json").exists():
            for key in ("writing","brief","research","outline","selection"):
                path=source/(key+".json")
                if path.is_file():
                    write(target/path.name,read(path))
            if not (target/"selection.json").exists() and (source/"approval.json").is_file():
                write(target/"selection.json",dict(hook=read(source/"approval.json")["hook"]))
            if current_logo(source):
                save_logo(target,current_logo(source))
            status(target,"script","New revision · the previous video is unchanged")
        else:
            status(target,"brief","Review this brief before trying again")
        return target


def phrase_groups(line):
    words=line.split()
    groups=[]
    while words:
        n=min(4,len(words))
        if len(words)==5:
            n=3
        for i,w in enumerate(words[:n]):
            if i and w.endswith((",","?","!",".","…")):
                n=i+1
                break
        groups.append(" ".join(words[:n]))
        words=words[n:]
    return groups


def edit_sources(claims,form):
    """Keep claim IDs and wording fixed. Older forms omit the reference fields."""
    for i,claim in enumerate(claims):
        url=form.get(f"sourceUrl{i}",claim["url"])
        location=form.get(f"sourceLocation{i}",claim["location"]).replace("\r\n","\n")
        if not public_url(url) or not re.fullmatch(SOURCE["properties"]["url"]["pattern"],url):
            raise ValueError(f"Source {i+1} needs a public HTTPS page URL without login details")
        if (not location.strip() or len(location)>SOURCE["properties"]["location"]["maxLength"]
                or re.search(r"[\x00-\x08\x0b-\x1f\x7f]",location)):
            raise ValueError(f"Give a page, section or passage for source {i+1} in up to 500 characters")
        claim.update(url=url,location=location)


def edit_script(job,form,config):
    require_writable(job)
    with lock(job/"state.lock"):
        editable(job,form,{"script"})
        writing=read(job/"writing.json")
        selected=int(form.get("hook",""))
        if selected not in range(3):
            raise ValueError("Choose an opening")
        edit_sources(writing["claims"],form)
        writing["hooks"]=[clean(form.get(f"hook{i}",""),64,required=True) for i in range(3)]
        for i,b in enumerate(writing["beats"][:-1]):
            line=writing["hooks"][selected] if i==0 else clean(form.get(f"line{i}",""),300,required=True)
            if line!=b["line"]:
                b["line"]=line
                b["groups"]=phrase_groups(line)
            stress=clean(form.get(f"stress{i}",""),36)
            if not i and token(stress) not in map(token,line.split()):
                stress=max(line.split(),key=len)
            if token(stress) not in map(token,line.split()):
                raise ValueError(f"Choose a word from line {i+1} to stress")
            b["stress"]=stress
            b["delivery"]=clean(form.get(f"delivery{i}",""),180,required=True)
            b["tag"]=form.get(f"tag{i}",b["tag"])
            b["claimIds"]=form.getlist(f"source{i}")
        validate(WRITING,writing)
        intent=form.get("intent")
        if intent not in {"save","approve","preview"}:
            raise ValueError("Select a script action")
        schedule(writing,selected,config.wps)
        write(job/"writing.json",writing)
        write(job/"selection.json",{"hook":selected})
        if intent=="save":
            status(job,"script","Edits saved on this device and your other signed-in devices")
            return
        write(job/"approval.json",dict(hook=selected,timestamp=time(),reviewedBy="owner",
            previewFirst=intent=="preview",digest=fingerprint(job,selected,config)))
        status(job,"queued","Preparing the visual plan")


def scene_request(job,form):
    require_writable(job)
    with lock(job/"state.lock"):
        editable(job,form,{"scene_review"})
        if (job/"video.mp4").exists():
            raise ValueError("This video already has an export")
        if form.get("intent")=="render":
            status(job,"approved_render","Verified scenes queued for a single render")
            return
        if form.get("intent")!="regenerate":
            raise ValueError("Unknown scene action")
        index=int(form.get("scene",""))
        if not 0<=index<len(read(job/"scenes.json")["scenes"]):
            raise ValueError("Choose a scene")
        write(job/"scene-request.json",dict(index=index,notes=clean(form.get("notes",""),500)))
        status(job,"scene_queued","Revising the selected scene only")


def rating(job,form,config):
    require_writable(job)
    with lock(job/"state.lock"):
        editable(job,form,{"draft","ready"})
        scores={k:int(form.get(k,0)) for k in DIMENSIONS}
        if not all(1<=v<=5 for v in scores.values()):
            raise ValueError("Score all seven categories from 1 to 5")
        if not all((job/f).is_file() for f in ("video.mp4","review.json","verification.json","post.txt")):
            raise ValueError("The export and review must be complete")
        problems=[]
        app=job_app(job,config)
        if not current_logo(job) or not app["name"] or not app["storeUrl"]:
            problems.append("app details or logo missing")
        if any(read(p).get("fallback") for p in (job/"assets").glob("*/asset.json")):
            problems.append("unapproved artwork")
        from publication import controlled, blockers
        if controlled(job):
            problems.extend(blockers(job))
        elif needs_attention(read(job/"review.json")["assessment"]):
            problems.append("critic findings")
        if min(scores.values())<4:
            problems.append("a human score below four")
        if not problems:
            from jobs import check_render_approval
            check_render_approval(job,config)
        write(job/"rating.json",dict(scores=scores,timestamp=time(),issues=problems))
        status(job,"draft" if problems else "ready",
               "Draft · "+", ".join(problems) if problems else "Approved for publishing")


def jobs_for_owner(config):
    rows=[]
    for p in (config.data/"jobs").iterdir():
        if not re.fullmatch("[a-f0-9]{32}",p.name) or p.is_symlink() or not (p/"state.json").is_file():
            continue
        path=p/("request.json" if (p/"request.json").is_file() else "brief.json")
        if path.is_file():
            data=read(path)
            language=data.get("language") or (read(p/"writing.json")["language"] if (p/"writing.json").exists() else "")
            rows.append({**read(p/"state.json"),"title":data["title"],"language":language})
    return sorted(rows,key=lambda row:-row["updated"])
