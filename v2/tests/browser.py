"""Local browser tests. The temporary app has no worker or real user data."""
from pathlib import Path
import os
import secrets
import subprocess
import tempfile
import threading
import logging
from werkzeug.serving import make_server

from app import create_app
from config import ROOT,Settings


def check():
    logging.getLogger('werkzeug').setLevel(logging.WARNING)
    with tempfile.TemporaryDirectory(dir=ROOT/".work") as temp:
        cfg=Settings.load(dict(STUDIO_V2_SECRET=secrets.token_hex(32),STUDIO_V2_DATA=temp,
                STUDIO_V2_ACCESS=secrets.token_hex(32),STUDIO_V2_APP_NAME="Test app"))
        app=create_app(cfg)
        server=make_server("127.0.0.1",0,app,threaded=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            subprocess.run(["node","tests/browser.mjs"],cwd=ROOT,timeout=65,check=True,
                env=dict(os.environ,TEST_ORIGIN=f"http://127.0.0.1:{server.server_port}/v2/",
                         TEST_LOGIN=cfg.access,TMPDIR=temp))
        finally:
            server.shutdown()
            thread.join()
            server.server_close()


if __name__=="__main__":
    check()
