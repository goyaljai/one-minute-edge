from fixtures import create, pilot
import io
from pathlib import Path
import tempfile
import unittest
from dataclasses import replace

from PIL import Image, PngImagePlugin
from app import create_app
from config import Settings
from branding import MAX_BYTES, current_logo, logo_id, normalize_logo
from jobs import approve,check_approval


def graphic(colour="gold",size=(256,128)):
    data=io.BytesIO()
    meta=PngImagePlugin.PngInfo()
    meta.add_text("private","not to expose")
    Image.new("RGBA",size,colour).save(data,"PNG",pnginfo=meta)
    data.seek(0)
    return data


class Branding(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cfg=Settings.load(dict(STUDIO_V3_DATA=str(Path(folder.name)/"data"),
                STUDIO_V3_SECRET="a"*48,STUDIO_V3_ACCESS="b"*48))
        self.client=create_app(self.cfg).test_client()
        self.origin="https://studio.test"
        with self.client.session_transaction(base_url=self.origin) as s:
            s.update(authenticated=True,csrf="test")

    def upload(self,path="/v3/brand",colour="gold",version="",operation="upload",csrf="test"):
        return self.client.post(path,base_url=self.origin,
            data=dict(version=version,operation=operation,csrf=csrf,logo=(graphic(colour),"../../logo.png")))

    def test_pin_and_scope(self):
        older=create(self.cfg)
        self.assertEqual(self.upload().status_code,303)
        first=create(self.cfg)
        self.assertEqual(logo_id(first),logo_id(self.cfg.data))
        old=logo_id(first)
        self.assertIsNone(current_logo(older))
        self.assertNotIn(b"not to expose",current_logo(first))
        self.assertEqual(self.upload(colour="brown",version=old).status_code,303)
        self.assertEqual(old,logo_id(first))
        self.assertNotEqual(old,logo_id(self.cfg.data))
        url=f"/v3/jobs/{first.name}/brand"
        self.assertEqual(self.upload(url,"red",old).status_code,303)
        self.assertNotEqual(old,logo_id(first))
        self.assertEqual(self.upload(url,"red",old).status_code,422)
        self.assertEqual(self.upload(url,operation="reset",version=logo_id(first)).status_code,303)
        self.assertEqual(logo_id(first),logo_id(self.cfg.data))
        approve(first,1,self.cfg)
        self.assertEqual(self.upload(url,"red",logo_id(first)).status_code,409)
        self.assertEqual(self.upload(version=logo_id(self.cfg.data),operation="remove").status_code,303)
        self.assertIsNone(logo_id(self.cfg.data))
        self.assertEqual(check_approval(first,self.cfg),1)
        (first/"logo.png").write_bytes(graphic().getvalue())
        with self.assertRaisesRegex(ValueError,"changed"):
            check_approval(first,self.cfg)

    def test_image_and_preview_boundary(self):
        for data in [graphic(size=(1,1)),graphic(colour=(0,0,0,0)),io.BytesIO(b"<svg/>"),
                     io.BytesIO(b"x"*(MAX_BYTES+1)),graphic(size=(100,901))]:
            with self.assertRaises(ValueError):
                normalize_logo(data)
        self.assertEqual(self.upload(csrf="bad").status_code,403)
        self.assertEqual(self.upload().status_code,303)
        with self.client.get("/v3/brand/logo.png",base_url=self.origin) as response:
            self.assertEqual(response.data,current_logo(self.cfg.data))
        self.client=create_app(replace(self.cfg,preview="a"*32)).test_client()
        with self.client.session_transaction(base_url=self.origin) as s:
            s.update(authenticated=True,csrf="test")
        for path in ("/v3/brand","/v3/brand/logo.png"):
            self.assertEqual(self.client.get(path,base_url=self.origin).status_code,404)
        self.assertEqual(self.upload().status_code,403)
