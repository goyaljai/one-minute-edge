from io import BytesIO
import unittest
from unittest.mock import patch
from PIL import Image
from test_phase1 import Workspace
from fixtures import create
from jobs import status,write
from posters import preview


class PhonePreviews(Workspace,unittest.TestCase):
    def test_inherited_poster_reuses_matching_bytes_without_regenerating(self):
        job=create(self.settings)
        status(job,"draft","Draft")
        Image.new("RGB",(1080,1920),"#173D35").save(job/"hook.png")
        cached=preview(job,"hook")
        expected=cached.read_bytes()
        write(self.settings.data/"inherited.json",{"version":1,"jobs":[job.name]})
        self.login()
        url="/v3/jobs/"+job.name+"/previews/hook.webp"
        before={p:p.stat().st_mtime_ns for p in job.iterdir()}
        with patch.object(Image.Image,"thumbnail",side_effect=AssertionError("re-encoded cached poster")):
            with self.client.get(url,base_url=self.base) as response:
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.data,expected)
                self.assertIn("private",response.headers["Cache-Control"])
        self.assertEqual(before,{p:p.stat().st_mtime_ns for p in job.iterdir()})

        Image.new("RGB",(1080,1920),"#F5A77E").save(job/"hook.png")
        with self.client.get(url,base_url=self.base) as response:
            self.assertEqual(response.status_code,200)
            self.assertNotEqual(response.data,expected)
        self.assertEqual(list(job.glob("web-preview-*.webp")),[cached])
        self.assertEqual(cached.read_bytes(),expected)

    def test_read_only_bad_cache_falls_back_in_memory_and_rejects_symlinks(self):
        job=create(self.settings)
        Image.new("RGB",(1080,1920),"gold").save(job/"result.png")
        cached=preview(job,"result")
        expected=cached.read_bytes()
        oversize=BytesIO()
        Image.new("RGB",(361,640),"red").save(oversize,format="WEBP")
        for invalid in (b"corrupt",expected[:32],oversize.getvalue()):
            cached.write_bytes(invalid)
            self.assertEqual(preview(job,"result",cache=False).read(),expected)
            self.assertEqual(cached.read_bytes(),invalid)
        cached.unlink()
        cached.symlink_to(job/"result.png")
        with self.assertRaisesRegex(ValueError,"Unsafe preview cache"):
            preview(job,"result",cache=False)

    def test_small_authenticated_preview_and_cache_invalidation(self):
        job=create(self.settings)
        write(job/"request.json",{"title":"Phone preview"})
        write(job/"previews.json",[])
        Image.new("RGB",(1080,1920),"#173D35").save(job/"hook.png")
        cached=preview(job,"hook")
        self.assertLess(cached.stat().st_size,50000)
        with Image.open(cached) as image:self.assertEqual(image.size,(360,640))
        self.assertEqual(preview(job,"hook"),cached)
        before=set(job.iterdir())
        memory=preview(job,"hook",cache=False)
        self.assertEqual(set(job.iterdir()),before)
        with Image.open(memory) as image:self.assertEqual(image.format,"WEBP")
        Image.new("RGB",(1080,1920),"#F5A77E").save(job/"hook.png")
        self.assertNotEqual(preview(job,"hook"),cached)
        self.login()
        status(job,"draft","Draft")
        url="/v3/jobs/"+job.name+"/previews/hook.webp"
        with self.client.get(url,base_url=self.base) as response:
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.mimetype,"image/webp")
            self.assertIn("private",response.headers["Cache-Control"])
            self.assertIn("max-age",response.headers["Cache-Control"])
            with Image.open(BytesIO(response.data)) as image:self.assertEqual(image.size,(360,640))
        other=self.client.application.test_client()
        self.assertEqual(other.get(url,base_url=self.base).status_code,401)
        self.assertEqual(self.client.get(url.replace("hook.webp","invalid.webp"),base_url=self.base).status_code,404)
        page=self.client.get("/v3/videos",base_url=self.base).text
        self.assertIn("/previews/hook.webp",page)
