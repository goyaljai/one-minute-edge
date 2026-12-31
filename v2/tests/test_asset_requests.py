import unittest
from unittest.mock import patch

from artwork import acquire
from asset_requests import reconcile_assets
from jobs import read,write,status
from editor import submit
from test_phase1 import Workspace


class AssetRequests(Workspace,unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.job=submit(self.settings,dict(title='Can a queue recover?',intent='create',nonce='f'*32))
        status(self.job,'artwork','Checking artwork')
        self.request=dict(slot='subject',subject='A hinged container',style='Carved',tags=['wood','box'])
        self.saved=dict(self.request,kind='prop',id='saved-1',version=1,requestSubject=self.request['subject'],fallback=False)
        self.dest=self.job/'assets/subject'
        self.dest.mkdir(parents=True)
        write(self.dest/'asset.json',self.saved)
        (self.dest/'art.svg').write_text('<svg/>')
        write(self.job/'asset-review-subject.json',[dict(feedback='Old review')]*3)
        write(self.job/'asset-timeouts-subject.json',dict(count=1))

    def test_unchanged_assets_keep_their_pin_and_review_budget(self):
        self.assertEqual(reconcile_assets(self.job,[dict(self.request,kind='prop')]),[])
        self.assertEqual(read(self.dest/'asset.json'),self.saved)
        self.assertEqual(len(read(self.job/'asset-review-subject.json')),3)
        self.assertFalse((self.job/'asset-history').exists())

    def test_changed_request_archives_old_pin_and_has_independent_review_budget(self):
        request=dict(self.request,subject='A sliding container')
        archive,=reconcile_assets(self.job,[dict(request,kind='prop')])
        self.assertEqual(read(archive/'asset/asset.json'),self.saved)
        self.assertEqual((archive/'asset/art.svg').read_text(),'<svg/>')
        self.assertEqual(read(archive/'revision.json')['request']['subject'],request['subject'])
        self.assertFalse(self.dest.exists())
        self.assertFalse((self.job/'asset-review-subject.json').exists())
        self.assertFalse((self.job/'asset-timeouts-subject.json').exists())
        self.assertEqual(reconcile_assets(self.job,[dict(request,kind='prop')]),[])
        # A reviewed cache match pins the new request without invoking a provider.
        replacement=self.tmp/'reviewed'
        replacement.mkdir()
        write(replacement/'asset.json',dict(self.saved,subject=request['subject'],id='saved-2',version=2))
        (replacement/'art.svg').write_text('<svg/>')
        with patch('artwork.search',return_value=replacement):
            newer=acquire(self.settings,self.job,request,None,kind='prop')
        self.assertEqual(newer['id'],'saved-2')
        self.assertEqual(read(archive/'asset/asset.json')['id'],'saved-1')
        self.assertEqual(reconcile_assets(self.job,[dict(request,kind='prop')]),[])

    def test_new_kind_requires_a_new_pin_and_exported_assets_are_locked(self):
        for filename in ('stills-approval.json','video.mp4','video.partial.mp4'):
            file=self.job/filename;file.touch()
            with self.subTest(file=filename),self.assertRaisesRegex(ValueError,'cannot be replaced'):
                reconcile_assets(self.job,[dict(self.request,kind='diagram')])
            self.assertEqual(read(self.dest/'asset.json'),self.saved)
            file.unlink()
        archive,=reconcile_assets(self.job,[dict(self.request,kind='diagram')])
        self.assertEqual(read(archive/'asset/asset.json')['kind'],'prop')

    def test_invalid_resource_list_cannot_partially_modify_assets(self):
        changed=dict(self.request,subject='Changed',kind='prop')
        for other in (dict(changed),dict(changed,slot='../escape'),dict(changed,slot='other',kind='invalid')):
            with self.subTest(other=other),self.assertRaises(ValueError):
                reconcile_assets(self.job,[changed,other])
            self.assertTrue(self.dest.is_dir())
            self.assertFalse((self.job/'asset-history').exists())
