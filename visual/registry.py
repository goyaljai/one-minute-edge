"""Validate versioned, approved local assets before bundling a new build."""
import hashlib
import json
from pathlib import Path
from PIL import Image
from xml.etree import ElementTree

ROOT=Path(__file__).parent
MANIFEST=ROOT/'assets'/'manifest.json'


def validate():
    assets=json.loads(MANIFEST.read_text())['assets']
    ids={item['id'] for item in assets}
    if len(ids)!=len(assets): raise ValueError('Duplicate asset identifier')
    for item in assets:
        name=item['file']
        if name!=Path(name).name or item['status']!='approved' or any(dep not in ids for dep in item['dependencies']):
            raise ValueError('Invalid asset metadata: '+name)
        path=MANIFEST.parent/name
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=item['sha256']:
            raise ValueError('Asset changed without a new revision: '+name)
        if item['type']=='rig':
            if not data.startswith(b'RIVE'): raise ValueError('Invalid Rive header')
            tree=ElementTree.parse(ROOT/'bit'/'scene.rml')
            animations={clip.get('name') for clip in tree.iter('LinearAnimation')}
            if not set(item['animations'])<=animations: raise ValueError('Missing animation')
            continue
        with Image.open(path) as image:
            image.load()
            if list(image.size)!=item['dimensions']: raise ValueError('Incorrect size: '+name)
            if item['type']!='environment' and ('A' not in image.getbands() or image.getchannel('A').getextrema()[0]>0):
                raise ValueError('Missing transparency: '+name)
    return len(assets)

if __name__=='__main__':
    print('Verified assets:',validate())
