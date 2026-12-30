"""Small cached previews for the private phone UI; full stills stay downloadable."""
from hashlib import sha256
from io import BytesIO
import os
from tempfile import NamedTemporaryFile
from PIL import Image


def preview(job,role,*,cache=True):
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
    if cache and target.is_file():
        return target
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
