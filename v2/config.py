"""Studio v3 settings. Only the v3 installation can supply defaults."""
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
import re
import shlex
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent


def local_settings():
    settings = {}
    local = ROOT / ".env"
    if local.is_file():
        for line in local.read_text().splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, value = line.split("=", 1)
            if not re.fullmatch(r"STUDIO_V3_[A-Z_]+", key):
                raise ValueError("Only STUDIO_V3 settings are allowed in .env")
            parts = shlex.split(value)
            if len(parts) > 1:
                raise ValueError(f"Quote the value of {key}")
            settings[key] = parts[0] if parts else ""
    return {**settings, **os.environ}


def private_root(env):
    raw = Path(env.get("STUDIO_V3_DATA", ""))
    if not raw.is_absolute():
        raise ValueError("STUDIO_V3_DATA must be an absolute path")
    root = raw.resolve()
    # Reject an accidentally reused store even when the older service is
    # offline. The web service sees only its own /opt/data bind mount.
    protected = {Path("/var/lib/edge-studio"), ROOT.parent / "data",
                 Path("/root/Jai-v2"), Path("/var/lib/edge-studio-v2")}
    for key in ("STUDIO_DATA", "STUDIO_V2_DATA"):
        if env.get(key):
            protected.add(Path(env[key]).resolve())
    for other in protected:
        if other.is_relative_to(root) or root.is_relative_to(other):
            raise ValueError("STUDIO_V3_DATA overlaps an earlier installation")
    if root != raw or any((root / child).is_symlink() for child in (
            "jobs", "worker.lock", "tmp", "library", "library.lock", "asset-versions.json",
            "requests.lock","requests.json","logo.png","logo.lock","devices.json",
            "devices.lock","corrections","inherited.json","inherited.lock",
            "palettes","palettes.lock")):
        raise ValueError("Use a canonical, non-symlinked v3 data directory")
    return root


def validate_app(name,url):
    if len(name)>36 or any(ord(c)<32 for c in name):
        raise ValueError("Use an app name of up to 36 characters")
    if url:
        parts=urlsplit(url)
        ids=parse_qs(parts.query,keep_blank_values=True).get("id",[])
        if (len(url)>2048 or parts.scheme!="https" or parts.netloc!="play.google.com"
                or parts.path!="/store/apps/details" or len(ids)!=1 or parts.fragment
                or not re.fullmatch(r"\w+(\.\w+)+",ids[0],re.ASCII)
                or any(c.isspace() or ord(c)<32 for c in url)):
            raise ValueError("Use an HTTPS Google Play app listing with one package ID")
    return dict(name=name,storeUrl=url)


@dataclass(frozen=True)
class Settings:
    data: Path
    secret: str
    access: str
    port: int
    wps: float
    app: dict
    preview: str = ""
    prefix: str = "/v3"

    @classmethod
    def load(cls, env=None):
        env = local_settings() if env is None else env
        data = private_root(env)
        def get(name, default=""):
            return env.get("STUDIO_V3_" + name, default).strip()
        port = int(get("PORT", "8483"))
        if port in (8472,8473,8474) or not 1024 <= port <= 65535:
            raise ValueError("Configure a distinct v3 port")
        secret, access = get("SECRET"), get("ACCESS")
        if min(len(secret), len(access)) < 32 or secret == access:
            raise ValueError("Use independent v3 session and access secrets of at least 32 characters")
        wps = float(get("WPS", "2.3"))
        if not math.isfinite(wps) or not 0 < wps <= 2.5:
            raise ValueError("Reading rate must be positive and at most 2.5 words per second")
        url = get("STORE_URL")
        validate_app(get("APP_NAME"),url)
        # Keep empty legacy fields in the signed approval of the first pilot.
        app = dict(name=get("APP_NAME"), storeUrl=url, icon="", screenshots=[],
                   courses=json.loads(get("COURSES", "[]")))
        if not isinstance(app["courses"], list) or not all(isinstance(v, str) and v for v in app["courses"]):
            raise ValueError("Invalid courses in v3 configuration")
        preview=get("PREVIEW")
        if preview and not re.fullmatch(r"[0-9a-f]{32}",preview):
            raise ValueError("Preview access must be limited to one job ID")
        prefix=get("PREFIX","/v3")
        if prefix not in {"/v3","/v3/owner"} or (preview and prefix!="/v3"):
            raise ValueError("Invalid Studio v3 mount")
        return cls(data, secret, access, port, wps, app, preview, prefix)

    def prepare(self):
        for path in (self.data, self.data / "jobs", self.data / "tmp", self.data / "library"):
            if path.is_symlink() or path.resolve() != path:
                raise ValueError("Unsafe v3 storage path")
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.preview:
            from jobs import prepare_inheritance
            prepare_inheritance(self.data)
