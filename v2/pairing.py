"""Short-lived, single-use device pairing for the private owner service only."""
from hashlib import sha256
from time import time
import re
import secrets

from jobs import lock,read,write

LIFE=24*3600


def ticket(config, consume=""):
    if config.preview:
        raise ValueError("A preview cannot grant owner access")
    if consume and not re.fullmatch(r"[A-Za-z0-9_-]{43}",consume):
        return False
    directory=config.data
    path=directory/"devices.json"
    mutex=directory/"devices.lock"
    if path.is_symlink() or mutex.is_symlink():
        raise ValueError("Unexpected device store")
    with lock(mutex):
        now=int(time())
        active={k:v for k,v in (read(path) if path.exists() else {}).items() if v>now}
        value=consume or secrets.token_urlsafe(32)
        digest=sha256(value.encode()).hexdigest()
        if consume:
            if not active.pop(digest,None):
                return False
            write(path,active)
            return True
        if len(active)>=12:
            # Keep only the most recent outstanding invitations per owner.
            del active[min(active,key=active.get)]
        write(path,{**active,digest:now+LIFE})
        return value


if __name__=="__main__":
    from config import Settings
    cfg=Settings.load()
    cfg.prepare()
    print(cfg.prefix+"/#pair="+ticket(cfg))
