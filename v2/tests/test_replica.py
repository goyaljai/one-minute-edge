"""Exercise V3 deployment boundaries with no installed services or live data."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from itsdangerous import URLSafeTimedSerializer, BadData

from app import create_app, preview_signer
from config import Settings, ROOT
from deploy import boot, preview
from jobs import write
from pairing import ticket


class Replica(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.env = dict(STUDIO_V3_DATA=str(self.root / "new"), STUDIO_V3_ACCESS="a"*40,
                        STUDIO_V3_SECRET="b"*40, STUDIO_V3_PREFIX="/v3/owner")
        self.cfg = Settings.load(self.env)
        self.cfg.prepare()

    def test_rejects_prior_mounts_and_default_services(self):
        old = self.root / "stored"
        for other in (old, old / "jobs", self.root, Path("/var/lib/edge-studio-v2"),
                      Path("/root/Jai-v2/v2/runtime")):
            with self.subTest(other=other), self.assertRaises(ValueError):
                Settings.load(dict(self.env,STUDIO_V2_DATA=str(old),STUDIO_V3_DATA=str(other)))
        for bad in (dict(PORT="8473"), dict(PORT="8474"), dict(PREFIX="/v2/owner"),
                    dict(PREFIX="/v2")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Settings.load({**self.env, **{"STUDIO_V3_"+k:v for k,v in bad.items()}})
        for name in ("corrections", "devices.json", "inherited.json"):
            link = self.root/name
            link.symlink_to(old)
            with self.subTest(link=link), self.assertRaises(ValueError):
                Settings.load(dict(self.env,STUDIO_V3_DATA=str(self.root)))
            link.unlink()

    def test_access_works_only_in_own_installation(self):
        other = replace(self.cfg, data=self.root/"old", secret="x"*40, access="z"*40)
        other.prepare()
        value = ticket(other)
        self.assertFalse(ticket(self.cfg,consume=value))
        self.assertTrue(ticket(other,consume=value))
        self.assertFalse(ticket(other,consume=value))
        identifier = "c"*32
        oldlink = URLSafeTimedSerializer(self.cfg.secret,salt="v2-private-film-preview").dumps(identifier)
        with self.assertRaises(BadData):
            preview_signer(self.cfg.secret).loads(oldlink)
        app = create_app(self.cfg)
        base = "https://studio.test"
        path = "/v3/owner"
        client = app.test_client()
        self.assertEqual(client.get(path+"/health",base_url=base).json,{"service":"studio-v3"})
        self.assertEqual(client.get("/v2/owner/health",base_url=base).status_code,404)
        self.assertEqual(app.config["SESSION_COOKIE_NAME"],"edge_studio_v3_owner")
        self.assertEqual(app.config["SESSION_COOKIE_PATH"],path)
        sign = app.session_interface.get_signing_serializer(app)
        alt = create_app(other)
        oldsign = alt.session_interface.get_signing_serializer(alt)
        for key, data in [("edge_studio_v2_owner",sign.dumps(dict(authenticated=True))),
                          ("edge_studio_v3_owner",oldsign.dumps(dict(authenticated=True)))]:
            client.set_cookie(key,data,domain="studio.test",path=path)
            self.assertEqual(client.get(path+"/videos",base_url=base).status_code,401)

    def test_review_navigation_does_not_open_owner_dispatch(self):
        for cfg,expected in ((self.cfg,"/v3/owner/"),(replace(self.cfg,preview="c"*32,prefix="/v3"),"/v3/review/")):
            client = create_app(cfg).test_client()
            login = client.get(cfg.prefix+"/").get_data(as_text=True)
            self.assertIn(f'<header><a href="{expected}">',login)

    def test_private_review_stages_new_code_around_copied_evidence(self):
        web,env = self.root/"preview-web",self.root/"preview.env"
        ident = "a"*32
        saved = web/"preview/jobs"/ident
        saved.mkdir(parents=True)
        write(saved/"state.json",dict(id=ident,stage="complete"))
        film = saved/"video.mp4"
        film.write_bytes(b"review evidence")
        with patch.object(preview,"WEB",web), patch.object(preview,"ENV",env):
            preview.restage()
            config = dict(line.split("=",1) for line in env.read_text().splitlines())
            self.assertEqual(config["STUDIO_V3_PREVIEW"],ident)
            self.assertEqual(config["STUDIO_V3_DATA"],"/opt/preview")
            self.assertFalse(env.stat().st_mode & 0o077)
            self.assertIn("/v3/session",(web/"static/preview.js").read_text())
            self.assertEqual(film.read_bytes(),b"review evidence")
            self.assertFalse((web/"preview.env").exists())
            preview.restage()
            self.assertEqual(config,dict(line.split("=",1) for line in env.read_text().splitlines()))
            (saved.parent/("b"*32)).mkdir()
            with self.assertRaises(ValueError):
                preview.restage()

    def test_units_and_proxy_keep_private_routes_separate(self):
        rules = (ROOT/"deploy/Caddyfile.fragment").read_text()
        self.assertNotIn("/v2",rules)
        for owner,port in ((True,8484),(False,8483)):
            definition = boot.web(owner,"172.20.0.1","172.20.0.2","/packages")
            self.assertIn(f"--bind 172.20.0.1:{port}",definition)
            self.assertIn(":"+str(port),rules)
            self.assertEqual("/runtime:/opt/data" in definition,owner)
            self.assertIn("ProtectHome=tmpfs",definition)
            self.assertNotIn("auth.json",definition)
        unit = boot.worker("/root/.codex/auth.json",ROOT/".work/bin")
        self.assertIn("ProtectHome=tmpfs",unit)
        self.assertIn("-/root/Jai-v2",unit)
        self.assertIn(f"CODEX_HOME={ROOT}/.work/codex",unit)
        self.assertIn(f"BindReadOnlyPaths=/root/.codex/auth.json:{ROOT}/.work/codex/auth.json",unit)
        self.assertIn(f"EnvironmentFile={ROOT}/.env",unit)
        self.assertIn(f"BindPaths={ROOT}/runtime ",unit)
