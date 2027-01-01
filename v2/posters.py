"""Small cached previews for the private phone UI; full stills stay downloadable."""
from hashlib import sha256
from io import BytesIO
import os
from tempfile import NamedTemporaryFile
from PIL import Image


def _archived_preview(target):
    """Validate the small cached bytes without modifying a read-only job."""
    try:
        if target.stat().st_size > 1024 * 1024:
            return None
        saved=BytesIO(target.read_bytes())
        with Image.open(saved, formats=["WEBP"]) as image:
            if image.width>360 or image.height>640 or image.is_animated:
                return None
            image.load()
        saved.seek(0)
        return saved
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


def preview(job,role,*,cache=True):
    """A read-only job may reuse its own source-keyed poster, never write one."""
    if role not in {"hook","diagnosis","result"}:
        raise ValueError("Unknown preview role")
    source=job/(role+".png")
    if not source.is_file() or source.resolve()!=source:
        raise FileNotFoundError("Preview is unavailable")
    content=source.read_bytes()
    key=sha256(content).hexdigest()[:20]
    target=job/("web-preview-"+role+"-"+key+".webp")
    if target.is_symlink():
        raise ValueError("Unsafe preview cache")
    if target.is_file():
        if cache:
            return target
        saved=_archived_preview(target)
        if saved is not None:
            return saved
    with Image.open(BytesIO(content)) as image:
        if image.width>4096 or image.height>4096:
            raise ValueError("Unexpected preview dimensions")
        image=image.convert("RGB")
        image.thumbnail((360,640),Image.Resampling.LANCZOS)
        if not cache:
            output=BytesIO()
            image.save(output,format="WEBP",quality=70,method=4)
            output.seek(0)
            return output
        with NamedTemporaryFile(dir=job,suffix=".webp",delete=False) as temporary:
            try:
                image.save(temporary,format="WEBP",quality=70,method=4)
                temporary.flush()
                os.fsync(temporary.fileno())
                os.replace(temporary.name,target)
            finally:
                if os.path.exists(temporary.name):os.unlink(temporary.name)
    return target
