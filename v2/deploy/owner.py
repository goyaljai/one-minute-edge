"""Prepare a small owner-only app with a v2 data mount. No source credentials in the snapshot."""
from pathlib import Path
import os
import secrets
import shlex
import sys
from json import dumps

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from config import Settings
from deploy.preview import publish

def stage(cfg):
    if cfg.preview or cfg.data!=ROOT/"runtime":
        raise ValueError("The owner handoff needs its own local runtime")
    web=ROOT/".work/owner-web"
    (web/"data").mkdir(exist_ok=True,parents=True)
    (web/"deps").mkdir(exist_ok=True)
    for path in ("app.py","editor.py","critic.py","companions.py","artwork.py","agent.py","config.py","contracts.py",
                 "jobs.py","branding.py","pairing.py","queue_view.py","corrections.py","promotion.py","posters.py","allowance.py","timeline.py","motion/catalog.json","motion/moves.json"):
        publish(ROOT/path,web/path)
    for pattern in ("templates/*.html","static/*.css","static/*.js"):
        for path in ROOT.glob(pattern):
            publish(path,web/path.relative_to(ROOT))
    target=web.parent/"owner.env"
    if not target.exists():
        data=dict(DATA="/opt/data",PREFIX="/v2/owner",PORT="8474",SECRET=secrets.token_hex(32),
                  ACCESS=secrets.token_urlsafe(36),WPS=str(cfg.wps),APP_NAME=cfg.app["name"],
                  STORE_URL=cfg.app["storeUrl"],COURSES=dumps(cfg.app["courses"]))
        with os.fdopen(os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as stream:
            for key,value in data.items():
                if "'" in value or "\n" in value:
                    raise ValueError("Supply plain settings for the service")
                stream.write("STUDIO_V2_"+key+"="+shlex.quote(value)+"\n")
    return web

if __name__=="__main__":
    stage(Settings.load())
