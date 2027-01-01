"""One operator-authorized visual correction, preserving the original job and script."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from time import time

from critic import assess,samples
from branding import current_logo,save_logo
from jobs import check_approval,fingerprint,job_app,lock,lookup,read,status,write
from jobs import inherited_ids, require_writable, writable_job
from queue_view import ACTIVE


def edition_settings(config):
    root=config.data/"corrections"
    if config.preview or root.resolve()!=root or (root/"jobs").resolve()!=root/"jobs":
        raise ValueError("No private correction workspace")
    return replace(config,data=root)


def edition(config,ident):
    lookup(config,ident)
    return lookup(edition_settings(config),ident)


def pending_editions(config):
    """Never claim a correction until the ordinary queue has drained."""
    settings=edition_settings(config)
    inherited=inherited_ids(config.data)
    for path in (settings.data/"jobs").glob("*/state.json"):
        if not writable_job(path.parent,inherited):
            continue
        try:
            folder=edition(config,path.parent.name)
        except KeyError:
            continue
        row=read(folder/"state.json")
        if row["stage"] in ACTIVE and row.get("retryAfter",0)<=time():
            yield (row["stage"]=="queued",row["updated"],folder)


def withdraw_unstarted(config,ident):
    folder=edition(config,ident)
    require_writable(folder)
    with lock(folder/"execution.lock",wait=False),lock(folder/"state.lock"):
        if read(folder/"state.json")["stage"]!="queued" or any((folder/f).exists() for f in ("scenes.json","video.mp4","video.partial.mp4")):
            raise ValueError("The correction has already started")
        shutil.rmtree(folder)


def verify_source(config,job):
    original=lookup(config,job.name)
    if job!=edition(config,job.name):
        raise ValueError("Unexpected correction directory")
    source=read(job/"correction.json")
    movie=original/"video.mp4"
    if movie.is_file():
        source_hash=sha256(movie.read_bytes()).hexdigest()
    else:
        marker=original/"promotion.json"
        source_hash=read(marker).get("originalHash") if marker.is_file() else None
        if (not marker.is_file() or read(marker).get("correctedHash")!=
            sha256((job/"video.mp4").read_bytes()).hexdigest()):
            raise ValueError("The initial export has changed")
    if source["original"]!=job.name or source["hash"]!=source_hash:
        raise ValueError("The initial export has changed")
    if (check_approval(original,config)!=check_approval(job,config)
            or read(original/"brief.json")!=read(job/"brief.json")
            or read(original/"writing.json")!=read(job/"writing.json")
            or job_app(original,config)!=job_app(job,config)):
        raise ValueError("A visual correction cannot change the approved script")


def queue_correction(config,ident,*,all_drafts=False):
    """Only for confirmed defects in a verified original. No automatic chain of exports."""
    settings=edition_settings(config)
    job=lookup(config,ident)
    require_writable(job)
    if (job/"superseded.json").is_file():
        raise ValueError("This export has already been superseded")
    target=settings.data/"jobs"/ident
    with lock(job/"execution.lock",wait=False),lock(job/"state.lock"):
        if target.exists() or target.is_symlink():
            raise ValueError("This job already has a correction")
        if read(job/"state.json")["stage"]!="draft" or not (job/"verification.json").is_file():
            raise ValueError("Only a verified draft may have a correction")
        check_approval(job,config)
        reviewed=read(job/"review.json")
        if reviewed["videoHash"]!=sha256((job/"video.mp4").read_bytes()).hexdigest():
            raise ValueError("The assessment belongs to a different original")
        movie=read(job/"scenes.json")
        modern=reviewed.get("evidenceVersion")==1
        if modern:
            from evidence import index_for
            placements=read(job/"placements.json") if (job/"placements.json").is_file() else {}
            index=index_for(movie,placements)
        else:
            index=samples(movie)
        verdict=assess(reviewed["assessment"],index,strict_fields=not modern)
        findings=[item for item in verdict["findings"] if item["severity"] in ("major","critical")]
        if not findings and not all_drafts:
            raise ValueError("No material defect was identified")
        target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with TemporaryDirectory(dir=settings.data) as scratch:
            folder=Path(scratch)/ident
            folder.mkdir(mode=0o700)
            for file in ("brief.json","writing.json","logo.png","research.json","outline.json","final-editor.json"):
                src=job/file
                if src.resolve()!=src:
                    raise ValueError("Unexpected link in the source job")
                if src.is_file():
                    shutil.copyfile(src,folder/file)
            # Keep the exact reviewed prop revisions, including repaired states.
            # Regenerating the plan must not select an older matching cache entry.
            from artwork import pin
            for meta in (job/"assets").glob("*/asset.json"):
                saved=read(meta)
                asset_ident=saved.get("id","")
                current=config.data/"library"/asset_ident/"asset.json"
                usable=(asset_ident and current.resolve()==current and current.is_file() and read(current).get("enabled",False))
                if saved.get("kind")=="prop" and not saved.get("fallback") and usable:
                    if meta.parent.resolve()!=meta.parent or meta.resolve()!=meta:
                        raise ValueError("Unexpected link in the source artwork")
                    pin(meta.parent,folder/"assets"/meta.parent.name)
            request=read(job/"request.json") if (job/"request.json").exists() else dict(
                title=read(job/"brief.json")["title"],language=read(job/"writing.json")["language"],prompt="")
            write(folder/"request.json",dict(request,automatic=True))
            approval=read(job/"approval.json")
            if not (folder/"logo.png").is_file() and current_logo(config.data):
                save_logo(folder,current_logo(config.data))
                approval["digest"]=fingerprint(folder,approval["hook"],config)
            write(folder/"approval.json",dict(approval,previewFirst=False))
            check_approval(folder,config)
            write(folder/"correction.json",dict(original=ident,hash=reviewed["videoHash"],findings=verdict["findings"]))
            status(folder,"queued","One visual correction queued after the original videos")
            folder.rename(target)
    return target


def queue_reviewed_drafts(config,owned):
    """Queue one correction for each verified draft after originals finish."""
    count=0
    inherited=inherited_ids(config.data)
    for path in sorted((config.data/"jobs").glob("*/state.json")):
        if not writable_job(path.parent,inherited):
            continue
        row=read(path)
        ident=row["id"]
        from publication import controlled
        if (controlled(path.parent) or (path.parent/"superseded.json").is_file() or row["stage"]!="draft" or not (path.parent/"verification.json").is_file()
                or not (path.parent/"review.json").is_file() or not (path.parent/"video.mp4").is_file()
                or not (ident in owned or (path.parent/"request.json").is_file())
                or (edition_settings(config).data/"jobs"/ident).exists()):
            continue
        queue_correction(config,ident,all_drafts=True)
        count+=1
    return count
