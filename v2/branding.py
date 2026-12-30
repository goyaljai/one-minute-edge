"""Private logo storage. Accept one static raster and pin a clean PNG to a draft."""
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 2 * 1024 * 1024
MAX_PIXELS = 4096 * 1024
LOGO = "logo.png"


def normalize_logo(stream):
    raw = stream.read(MAX_BYTES+1)
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Choose an image up to 2 MB.")
    try:
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as source:
            w, h = source.size
            if min(w,h) < 48 or w*h > MAX_PIXELS or max(w,h) > min(w,h)*5:
                raise ValueError("Use a logo at least 48 px on each side, up to 4 megapixels and no wider or taller than 5:1.")
            if getattr(source,"n_frames",1) != 1:
                raise ValueError("Choose a still logo. Animated images are unsupported.")
            image = ImageOps.exif_transpose(source).convert("RGBA")
            if image.getchannel("A").getextrema()[1] < 32:
                raise ValueError("The logo looks transparent. Choose a visible image.")
            image.thumbnail((640,640), Image.Resampling.LANCZOS)
            # A fresh raster drops EXIF, thumbnails, comments and colour profiles.
            output = BytesIO()
            clean = Image.new("RGBA", image.size)
            clean.paste(image)
            clean.save(output,format="PNG")
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError, OverflowError) as exc:
        raise ValueError("Upload a valid PNG, JPEG or WebP logo.") from exc


def logo_path(folder: Path):
    path = folder / LOGO
    if path.resolve() != path or (path.exists() and not path.is_file()):
        raise ValueError("Unsafe logo path")
    return path


def save_logo(folder, content):
    target = logo_path(folder)
    if content is None:
        target.unlink(missing_ok=True)
        return
    tmp = None
    try:
        with NamedTemporaryFile(dir=folder,delete=False) as stream:
            tmp = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(target)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


def current_logo(folder):
    path = logo_path(folder)
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def logo_id(folder):
    data = current_logo(folder)
    return sha256(data).hexdigest() if data is not None else None
