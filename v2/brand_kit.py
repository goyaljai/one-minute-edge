"""Private, versioned brand downloads from an allowlist, never a runtime folder ZIP."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED,BadZipFile

from PIL import Image,ImageOps
from branding import current_logo,normalize_logo
from config import ROOT

VERSION=2
PRESET=ROOT/'branding_assets/identity-v2'
PRIMARY='LevelUp with Jai'
TAGLINE='Level up your career with Jai'
CREAM='#FFFDF7'
FOREST='#173D35'


def preset_logo():
    path=PRESET/'logo/wordmark-light-2000.png'
    if path.resolve()!=path:
        raise ValueError('Unsafe preset logo path')
    with path.open('rb') as f:
        return normalize_logo(f)


def curated_files(content):
    """Only the matching owner-selected identity gets its original design sources."""
    if content!=preset_logo():
        return None
    meta_path=PRESET/'manifest.json'
    if meta_path.resolve()!=meta_path:
        raise ValueError('Unsafe brand manifest')
    meta=json.loads(meta_path.read_text())
    files={}
    for entry in meta['files']:
        name=entry['path']
        if (not isinstance(name,str) or len(name)>160 or name.startswith(('/', '.'))
                or '\\' in name or any(part in {'','..','.'} for part in name.split('/'))):
            raise ValueError('Unsafe brand asset entry')
        source=PRESET/name
        if source.resolve()!=source or not source.is_file() or source.stat().st_size>12*1024*1024:
            raise ValueError('Unavailable brand asset')
        blob=source.read_bytes()
        if sha256(blob).hexdigest()!=entry['sha256']:
            raise ValueError('Brand asset changed without a new manifest')
        files[name]=blob
    files['identity.json']=json.dumps(meta,indent=2,ensure_ascii=False).encode()
    return files


def png(image):
    output=BytesIO();image.save(output,'PNG',optimize=True)
    return output.getvalue()


def simple_exports(content):
    """Honest prepared sizes for an uploaded logo; never fabricate new identity art."""
    with Image.open(BytesIO(content)) as im:
        im=im.convert('RGBA');im.load()
    def canvas(size,*,alpha=False,padding=.14):
        out=Image.new('RGBA' if alpha else 'RGB',size,(0,0,0,0) if alpha else CREAM)
        fit=ImageOps.contain(im,(int(size[0]*(1-padding*2)),int(size[1]*(1-padding*2))),Image.Resampling.LANCZOS)
        pos=((size[0]-fit.width)//2,(size[1]-fit.height)//2)
        if alpha:out.alpha_composite(fit,pos)
        else:out.paste(fit,pos,fit)
        return out
    icon=canvas((512,512)).convert('RGBA')
    return {'logo/current-logo.png':content,
            'logo/transparent-canvas-1024.png':png(canvas((1024,1024),alpha=True)),
            'play-store/app-icon-512.png':png(icon),
            'play-store/feature-graphic-1024x500.png':png(canvas((1024,500),padding=.16)),
            'social/profile-1080.png':png(canvas((1080,1080)))}


def build(folder,app_name):
    content=current_logo(folder)
    if content is None:
        raise ValueError('Choose a logo before downloading the brand kit')
    if not isinstance(app_name,str) or len(app_name)>36 or any(ord(c)<32 for c in app_name):
        raise ValueError('Invalid configured app name')
    files=curated_files(content)
    designed=files is not None
    if files is None:files=simple_exports(content)
    files['logo/current-studio-logo.png']=content
    guide=f'''# {PRIMARY if designed else app_name or 'Studio'} — brand assets

Configured app name: {app_name or '(not configured)'}
Identity wording: {PRIMARY if designed else 'Your uploaded logo, unchanged'}
{('Tagline: '+TAGLINE) if designed else ''}

The pack follows the logo selected in Studio. Replacing that default creates a
new version; existing video jobs keep their own pinned logo. This ZIP contains
only brand assets and this guide, never jobs, account keys or private settings.

## Files and use
- logo/: original or high-resolution logo files. Transparency is genuine where
  the source has it; a transparent canvas cannot remove an uploaded background.
  The light wordmark is transparent and intended for ivory/light surfaces.
  The dark wordmark already has a forest background. Use the transparent ivory
  mark on a dark surface; the forest mark belongs on a light surface.
- play-store/app-icon-512.png: 512 x 512 32-bit PNG, full square, no external mask.
- play-store/feature-graphic-1024x500.png: 1024 x 500 RGB PNG, no alpha.
- social/profile-1080.png: square social avatar. Check the circular crop in-app.
{('- source/: original editable SVG geometry and typeset layouts with bundled Nunito fonts. SVG text remains editable, not outlined.\n- android/: adaptive foreground/wiring and legacy launcher sizes. Review in Android Studio before shipping.\n- social/: square and portrait brand introduction images.\n- fonts/: local WOFF2 files and SIL Open Font License.\n') if designed else '- Upload exports are adaptations of your current image, not newly drawn vector artwork. Review small-icon readability before publishing.'}

## Design
{('Forest #173D35; burnt orange #E66B35; warm ivory #FFFDF7. Nunito 900/1000. Keep clear space around the mark; use the mark alone for small avatars. Do not stretch or add a glow. The original stepped-J/rising-corner mark represents deliberate progress through learning, not financial returns.') if designed else 'Your source artwork is preserved. No new colour palette, font or brand claim is inferred.'}

## What still needs your app
This is a branding pack, not a complete store listing. Real app screenshots,
accurate listing copy, accessibility review and release metadata still need
owner review. No screenshots, courses, reviews or app features were invented.

Google Play requirements checked on 2026-12-31:
https://support.google.com/googleplay/android-developer/answer/9866151?hl=en
https://developer.android.com/distribute/google-play/resources/icon-design-specifications
The store icon is distinct from Android launcher resources. Instagram exports
are practical square/portrait assets, not a claim about every platform's rules.
'''
    files['README.md']=guide.encode()
    entries=[]
    for name,blob in sorted(files.items()):
        entry=dict(path=name,bytes=len(blob),sha256=sha256(blob).hexdigest())
        if name.endswith('.png'):
            with Image.open(BytesIO(blob)) as im:
                entry.update(width=im.width,height=im.height,mode=im.mode)
        entries.append(entry)
    manifest=dict(version=VERSION,appName=app_name,displayBrand=PRIMARY if designed else app_name,
                  logoHash=sha256(content).hexdigest(),originalDesignSources=designed,files=entries)
    files['manifest.json']=json.dumps(manifest,indent=2,ensure_ascii=False).encode()
    key=sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    cache=folder/'brand-kits'
    if cache.resolve()!=cache:
        raise ValueError('Unsafe brand kit directory')
    cache.mkdir(mode=0o700,exist_ok=True)
    target=cache/(key+'.zip')
    if target.resolve()!=target or (target.exists() and not target.is_file()):
        raise ValueError('Unsafe brand kit file')
    if target.exists():
        try:
            with ZipFile(target) as previous:
                valid=(sorted(previous.namelist())==sorted(files) and
                       all(previous.getinfo(name).file_size==len(blob) and
                           sha256(previous.read(name)).digest()==sha256(blob).digest()
                           for name,blob in files.items()))
        except (BadZipFile,OSError,RuntimeError,KeyError):
            valid=False
        if not valid:target.unlink()
    if not target.exists():
        temp=None
        try:
            with NamedTemporaryFile(dir=cache,delete=False) as f:
                temp=Path(f.name)
                with ZipFile(f,'w',compression=ZIP_DEFLATED,compresslevel=6) as archive:
                    for name,blob in sorted(files.items()):
                        info=ZipInfo(name,date_time=(2026,1,1,0,0,0));info.compress_type=ZIP_DEFLATED
                        info.external_attr=0o100600<<16;archive.writestr(info,blob)
                f.flush();os.fsync(f.fileno())
            temp.replace(target)
        finally:
            if temp:temp.unlink(missing_ok=True)
    slug=re.sub('[^a-z0-9]+','-',app_name.casefold()).strip('-') or 'studio'
    return target,f'{slug}-brand-kit-{key[:8]}.zip'
