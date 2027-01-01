"""Publish a verified correction under its stable job link and retire old media."""
from hashlib import sha256
import shutil
from time import time

from critic import needs_attention
from jobs import lock,lookup,read,status,write,render_fingerprint,check_render_approval
from jobs import inherited_ids, require_writable, writable_job


def digest(path):
    if path.is_symlink() or not path.is_file() or path.resolve()!=path:
        raise ValueError("A reviewed video is missing or unsafe")
    return sha256(path.read_bytes()).hexdigest()


def promoted_edition(config,ident):
    original=lookup(config,ident)
    marker=original/"promotion.json"
    if not marker.is_file():
        return None
    saved=read(marker)
    corrected=config.data/"corrections"/"jobs"/ident
    if (corrected.is_symlink() or corrected.resolve()!=corrected or
        not (corrected/"state.json").is_file() or read(corrected/"state.json")["stage"] not in {"ready","complete"} or
        saved.get("original")!=ident or saved.get("correctedHash")!=digest(corrected/"video.mp4") or
        saved.get("originalHash")!=read(corrected/"correction.json").get("hash") or
        read(corrected/"review.json").get("videoHash")!=saved.get("correctedHash")):
        raise ValueError("The published correction no longer matches its approval")
    return corrected


def retire_old_media(original):
    require_writable(original)
    # Keep the source brief, script, approval, reviews and hash provenance.
    # The accepted correction supplies every playback and download artifact.
    for name in ("video.mp4","hook.png","diagnosis.png","result.png"):
        path=original/name
        if path.is_symlink():
            raise ValueError("Unsafe superseded media")
        if path.is_file():
            path.unlink()
    for path in original.glob("web-preview-*.webp"):
        if path.is_symlink():
            raise ValueError("Unsafe superseded preview")
        if path.is_file():path.unlink()
    for name in ("assets","preflight","visual-review","resume-layout","layout-correction",
                 "superseded-fallbacks"):
        folder=original/name
        if folder.is_symlink():
            raise ValueError("Unsafe superseded media")
        if folder.is_dir() and folder.resolve()==folder:
            shutil.rmtree(folder)


def promote_ready(config,corrected):
    ident=corrected.name
    original=lookup(config,ident)
    require_writable(original)
    expected=config.data/"corrections"/"jobs"/ident
    if corrected!=expected or corrected.is_symlink() or corrected.resolve()!=corrected:
        raise ValueError("Unexpected corrected edition")
    from publication import controlled
    if controlled(corrected) or controlled(original):
        return False
    stage=read(corrected/"state.json")["stage"]
    if stage not in {"ready","complete"}:
        return False
    with lock(original/"execution.lock",wait=False),lock(original/"state.lock"):
        marker=original/"promotion.json"
        if marker.is_file():
            promoted_edition(config,ident)
            retire_old_media(original)
            return False
        from corrections import verify_source
        verify_source(config,corrected)
        review=read(corrected/"review.json")
        verdict=read(corrected/"visual-verdict.json")
        if (not (corrected/"verification.json").is_file() or
            review.get("videoHash")!=digest(corrected/"video.mp4") or
            (stage=="ready" and (needs_attention(review["assessment"]) or not verdict.get("passed")))):
            raise ValueError("The corrected video has not passed independent review")
        if verdict.get("digest")!=render_fingerprint(corrected,config):
            raise ValueError("The independent review belongs to a different scene plan")
        source=read(corrected/"correction.json")
        write(marker,dict(original=ident,originalHash=source["hash"],
                          correctedHash=review["videoHash"],promotedAt=time(),
                          qualityPassed=not needs_attention(review["assessment"]) and bool(verdict.get("passed"))))
        retire_old_media(original)
        return True


def reconcile(config):
    """Retry a promotion interrupted after export without repeating the render."""
    root=config.data/"corrections"/"jobs"
    inherited=inherited_ids(config.data)
    for path in root.glob("*/state.json"):
        corrected=path.parent
        if not writable_job(corrected,inherited):
            continue
        from publication import controlled
        if controlled(corrected) or corrected.is_symlink() or read(path)["stage"] not in {"ready","complete","draft"}:
            continue
        try:
            if read(path)["stage"]=="draft":
                # Recover a completed second export after a restart or rollout.
                # This is metadata finalization only, with no model calls.
                with lock(corrected/"execution.lock",wait=False),lock(corrected/"state.lock"):
                    from corrections import verify_source
                    verify_source(config,corrected)
                    check_render_approval(corrected,config)
                    if (not (corrected/"verification.json").is_file() or
                        read(corrected/"review.json").get("videoHash")!=digest(corrected/"video.mp4") or
                        read(corrected/"visual-verdict.json").get("digest")!=render_fingerprint(corrected,config)):
                        raise ValueError("The completed correction has not finished its checks")
                    status(corrected,"complete","Final · correction finished. Review notes remain visible before publishing.")
            promote_ready(config,corrected)
        except (BlockingIOError,OSError,KeyError,ValueError) as error:
            write(corrected/"promotion-error.json",dict(message=str(error)[:300],updated=time()))
