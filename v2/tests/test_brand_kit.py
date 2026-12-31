from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from PIL import Image

from app import create_app
from brand_kit import build,preset_logo,PRESET
from branding import current_logo,save_logo,logo_id
from config import Settings
from fixtures import create


class BrandKit(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.cfg=Settings.load(dict(STUDIO_V2_DATA=str(Path(temp.name)/'data'),
            STUDIO_V2_SECRET='a'*48,STUDIO_V2_ACCESS='b'*48,STUDIO_V2_APP_NAME='Level up with Jai'))
        self.cfg.prepare();self.origin='https://studio.test'
        self.client=create_app(self.cfg).test_client()
        with self.client.session_transaction(base_url=self.origin) as s:s.update(authenticated=True,csrf='test')

    def test_private_prefix_and_explicit_selection_preserve_older_jobs(self):
        older=create(self.cfg)
        self.assertIsNone(current_logo(older))
        self.assertEqual(self.client.get('/v2/brand/kit.zip',base_url=self.origin).status_code,409)
        page=self.client.get('/v2/brand',base_url=self.origin)
        self.assertIn(b'Use refreshed identity',page.data)
        r=self.client.post('/v2/brand',base_url=self.origin,data=dict(operation='designed',version='',csrf='test'))
        self.assertEqual(r.status_code,303)
        self.assertEqual(current_logo(self.cfg.data),preset_logo())
        self.assertIsNone(current_logo(older))
        newer=create(self.cfg);self.assertEqual(current_logo(newer),preset_logo())
        self.assertIn(b'Download brand kit ZIP',self.client.get('/v2/brand',base_url=self.origin).data)
        r=self.client.get('/v2/brand/kit.zip',base_url=self.origin)
        self.assertEqual(r.status_code,200);self.assertEqual(r.mimetype,'application/zip')
        self.assertIn('attachment;',r.headers['Content-Disposition']);r.close()
        self.assertEqual(self.client.post('/v2/brand',base_url=self.origin,data=dict(operation='designed',version='',csrf='test')).status_code,422)
        other=create_app(replace(self.cfg,prefix='/v2/owner')).test_client()
        self.assertEqual(other.get('/v2/owner/brand/kit.zip',base_url=self.origin).status_code,401)
        with other.session_transaction(base_url=self.origin) as s:s.update(authenticated=True,csrf='test')
        self.assertIn(b'/v2/owner/brand/kit.zip',other.get('/v2/owner/brand',base_url=self.origin).data)
        preview=create_app(replace(self.cfg,preview='a'*32)).test_client()
        with preview.session_transaction(base_url=self.origin) as s:s.update(authenticated=True,csrf='test')
        self.assertEqual(preview.get('/v2/brand/kit.zip',base_url=self.origin).status_code,404)
        self.assertEqual(preview.get('/v2/brand/designed.png',base_url=self.origin).status_code,404)

    def test_curated_archive_is_complete_safe_and_matches_manifest(self):
        save_logo(self.cfg.data,preset_logo())
        (self.cfg.data/'.env').write_text('PRIVATE_SECRET_DO_NOT_LEAK')
        target,name=build(self.cfg.data,self.cfg.app['name']);first=target.read_bytes()
        again,_=build(self.cfg.data,self.cfg.app['name']);self.assertEqual(first,again.read_bytes())
        target.write_bytes(b'corrupt incomplete archive')
        repaired,_=build(self.cfg.data,self.cfg.app['name']);self.assertEqual(first,repaired.read_bytes())
        with ZipFile(BytesIO(first)) as z:
            self.assertEqual(len(z.namelist()),len(set(z.namelist())))
            self.assertNotIn(b'PRIVATE_SECRET_DO_NOT_LEAK',b''.join(z.read(n) for n in z.namelist()))
            meta=json.loads(z.read('manifest.json'));self.assertTrue(meta['originalDesignSources'])
            self.assertEqual(meta['displayBrand'],'LevelUp with Jai')
            for row in meta['files']:
                self.assertNotIn('..',row['path'].split('/'))
                self.assertEqual(sha256(z.read(row['path'])).hexdigest(),row['sha256'])
            icon=z.read('play-store/app-icon-512.png');self.assertLessEqual(len(icon),1024*1024)
            with Image.open(BytesIO(icon)) as im:self.assertEqual((im.size,im.mode),((512,512),'RGBA'))
            with Image.open(BytesIO(z.read('play-store/feature-graphic-1024x500.png'))) as im:
                self.assertEqual((im.size,im.mode),((1024,500),'RGB'))
            self.assertIn('<path ',z.read('source/mark.svg').decode())
            self.assertNotIn('<image ',z.read('source/mark.svg').decode())
            self.assertIn('not a complete store listing',z.read('README.md').decode())
            self.assertIn('Level up your career with Jai',z.read('README.md').decode())

    def test_upload_change_invalidates_kit_without_fabricating_vector_sources(self):
        image=BytesIO();Image.new('RGBA',(256,128),'red').save(image,'PNG');save_logo(self.cfg.data,image.getvalue())
        a,_=build(self.cfg.data,'Example')
        with ZipFile(a) as z:
            self.assertEqual(z.read('logo/current-studio-logo.png'),image.getvalue())
            self.assertFalse(json.loads(z.read('manifest.json'))['originalDesignSources'])
            self.assertFalse(any(n.endswith('.svg') for n in z.namelist()))
        image=BytesIO();Image.new('RGBA',(256,128),'blue').save(image,'PNG');save_logo(self.cfg.data,image.getvalue())
        b,_=build(self.cfg.data,'Example');self.assertNotEqual(a,b)
        with self.assertRaises(ValueError):build(self.cfg.data,'bad\nname')

    def test_cache_symlinks_do_not_expose_another_folder(self):
        save_logo(self.cfg.data,preset_logo())
        external=self.cfg.data.parent/'external';external.mkdir()
        (self.cfg.data/'brand-kits').symlink_to(external,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'Unsafe'):build(self.cfg.data,self.cfg.app['name'])
        self.assertEqual(list(external.iterdir()),[])
