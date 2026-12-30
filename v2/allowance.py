"""Private weekly usage snapshot. No account metadata is persisted or sent to the browser."""
import json
import os
import subprocess
import threading
import time
from tempfile import TemporaryDirectory

from jobs import read,write

def public_window(result,now):
    limits=result.get("rateLimits") or {}
    for key in ("primary","secondary"):
        value=limits.get(key)
        if not isinstance(value,dict) or value.get("windowDurationMins")!=7*24*60:
            continue
        used=value.get("usedPercent")
        if type(used) not in (float,int) or not 0<=used<=100:
            continue
        reset=value.get("resetsAt")
        reset=int(reset) if type(reset) in (int,float) and now<reset<=now+8*86400 else None
        return dict(remaining=round(100-used),reset=reset,checked=int(now))
    return None

def latest(config):
    if config.preview:
        return None
    try:
        data=read(config.data/"weekly.json")
        if (type(data["remaining"]) is int and 0<=data["remaining"]<=100 and
              0<=time.time()-data["checked"]<600 and (data["reset"] is None or time.time()<data["reset"])):
            return {k:data[k] for k in ("remaining","reset","checked")}
    except (OSError,KeyError,ValueError,TypeError):
        pass
    return None

def sample(config):
    # Only the worker has CLI access. Use the app server's read-only account RPC.
    env={k:os.environ[k] for k in ("PATH","CODEX_HOME","HOME","LANG","TMPDIR") if k in os.environ}
    with TemporaryDirectory(dir=config.data/"tmp") as scratch:
        messages=[dict(id=1,method="initialize",params=dict(clientInfo=dict(name="studio_v2_meter",version="2"))),
                  dict(method="initialized"),dict(id=2,method="account/rateLimits/read")]
        with subprocess.Popen(["codex","app-server","--listen","stdio://"],cwd=scratch,env=env,
              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True) as proc:
            timer=threading.Timer(10,proc.kill)
            timer.start()
            try:
                proc.stdin.writelines(json.dumps(m)+"\n" for m in messages)
                proc.stdin.flush()
                for line in proc.stdout:
                    reply=json.loads(line)
                    if reply.get("id")==2:
                        usage=public_window(reply.get("result") or {},time.time())
                        if usage:
                            write(config.data/"weekly.json",usage)
                        break
            finally:
                timer.cancel()
                if proc.poll() is None:
                    proc.kill()

def refresh(config):
    while True:
        try:
            window=latest(config)
            if window is None or time.time()-window["checked"]>=180:
                sample(config)
        except (OSError,ValueError,TypeError,AttributeError,subprocess.SubprocessError):
            pass
        time.sleep(60)

if __name__=="__main__":
    from config import Settings
    cfg=Settings.load()
    if cfg.preview:
        raise SystemExit("The read-only portal cannot query account usage")
    sample(cfg)
    print(latest(cfg) or "Weekly usage unavailable")
