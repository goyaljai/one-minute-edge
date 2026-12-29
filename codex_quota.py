"""Read the signed-in Codex account's rolling weekly allowance via its CLI."""
import json
import selectors
import shutil
import subprocess
import threading
import time
from pathlib import Path


_lock=threading.Lock()
_cached=None
_cached_until=0


def weekly_window(response,now=None):
    """Return only the weekly window, never account or authentication details."""
    now=time.time() if now is None else now
    limits=response.get('rateLimits') or {}
    for window in (limits.get('primary'),limits.get('secondary')):
        if not isinstance(window,dict) or not 9000<=window.get('windowDurationMins',0)<=12000:
            continue
        used=window.get('usedPercent')
        reset=window.get('resetsAt')
        if isinstance(used,bool) or not isinstance(used,(int,float)) or not 0<=used<=100:
            break
        return {'status':'ready','remainingPercent':round(100-used),
                'resetsAt':reset if isinstance(reset,(int,float)) and reset>now else None,
                'checkedAt':round(now)}
    return {'status':'unavailable'}


def read_weekly(timeout=8):
    cli=Path(__file__).resolve().parent/'cli/bin/codex'
    command=str(cli) if cli.is_file() else shutil.which('codex')
    if not command:return {'status':'unavailable'}
    process=subprocess.Popen([command,'app-server','--listen','stdio://'],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
        text=True,bufsize=1)
    try:
        for message in ({'id':1,'method':'initialize','params':{'clientInfo':{'name':'edge-studio','version':'1.0.0'}}},
                        {'method':'initialized'},
                        {'id':2,'method':'account/rateLimits/read'}):
            process.stdin.write(json.dumps(message)+'\n')
        process.stdin.flush()
        selector=selectors.DefaultSelector()
        selector.register(process.stdout,selectors.EVENT_READ)
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if not selector.select(end-time.monotonic()):break
            line=process.stdout.readline()
            if not line:break
            try:reply=json.loads(line)
            except json.JSONDecodeError:continue
            if reply.get('id')==2:
                return weekly_window(reply.get('result') or {}) if 'error' not in reply else {'status':'unavailable'}
        return {'status':'unavailable'}
    finally:
        if process.poll() is None:process.terminate()
        try:process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)


def current():
    """A short cache avoids starting a Codex process on every page refresh."""
    global _cached,_cached_until
    with _lock:
        if _cached is not None and time.monotonic()<_cached_until:return _cached
        try:_cached=read_weekly()
        except (OSError,ValueError,TypeError,subprocess.SubprocessError):_cached={'status':'unavailable'}
        _cached_until=time.monotonic()+(120 if _cached['status']=='ready' else 30)
        return _cached
