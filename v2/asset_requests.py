"""Reconcile a new direction with an unfinished job's pinned asset versions."""
from pathlib import Path
from tempfile import mkdtemp
import re

from artwork import compatible_parts,validate_request
from jobs import read,write


def reconcile_assets(job,resources):
    """Called under the job execution lock, before generating any replacement."""
    changes=[]
    slots=set()
    for spec in resources:
        request={k:v for k,v in spec.items() if k!='kind'}
        validate_request(request,spec["kind"])
        slot=request['slot']
        if not re.fullmatch(r'[a-z][a-z0-9-]{0,39}',slot) or slot in slots:
            raise ValueError('Use distinct valid asset slots')
        slots.add(slot)
        if spec['kind'] not in {'image','prop','scenery','diagram','action'}:
            raise ValueError('Unknown asset role')
        target=job/'assets'/slot
        if not (target/'asset.json').is_file():
            continue
        saved=read(target/'asset.json')
        if (saved.get('kind','image')==spec['kind'] and compatible_parts(saved,request) and
                saved.get('requestSubject',saved.get('subject')) in (None,request['subject'])):
            continue
        changes.append((slot,target,saved,spec))
    if not changes:
        return []
    if (read(job/'state.json')['stage']!='artwork' or
            any((job/name).exists() for name in ('stills-approval.json','video.mp4','video.partial.mp4'))):
        raise ValueError('Pinned artwork in an approved render or export cannot be replaced')
    history=job/'asset-history'
    history.mkdir(mode=0o700,exist_ok=True)
    archives=[]
    for slot,target,saved,spec in changes:
        archive=Path(mkdtemp(prefix=slot+'-',dir=history))
        write(archive/'revision.json',dict(previous=saved,request=spec,
            reason='The uncommitted visual plan requested a different asset'))
        # Move the old review budget with the old request. A new request must be
        # searched, generated and independently reviewed on its own merits.
        for stem in ('asset-review-','asset-timeouts-'):
            path=job/(stem+slot+'.json')
            if path.exists():
                path.rename(archive/path.name)
        target.rename(archive/'asset')
        archives.append(archive)
    return archives
