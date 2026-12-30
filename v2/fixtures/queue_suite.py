"""Explicit operator command for the 20 full VPS tests. Never loaded by Studio."""
import argparse
from hashlib import sha256
from pathlib import Path

from config import Settings,ROOT
from editor import submit
from jobs import lookup,read,write


def enqueue(cfg,name,previous=None):
    if cfg.preview or not name or not name.isalnum():
        raise ValueError('Use a private owner spool and an alphanumeric suite ID')
    folder=cfg.data/'tests'/name
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    manifest=folder/'matrix.json'
    entries=read(manifest) if manifest.is_file() else {}
    topics=read(ROOT/'fixtures/topics.json')
    if previous:
        j=lookup(cfg,previous)
        source=read(j/'writing.json')
        title=read(j/'brief.json')['title']
        tid=next(t["id"] for t in topics if t["title"]==title)
        key=str(tid)+'-'+source['language']
        if entries.get(key,previous)!=previous:
            raise ValueError('The existing manifest contains another job')
        entries[key]=previous
        topics.sort(key=lambda t:t["id"]!=tid)
    for case in topics:
        for lang in ['hinglish','english']:
            key=str(case['id'])+'-'+lang
            if key in entries:
                continue
            brief=('Give one concrete, technically honest example. Cover: '+', '.join(case['required'])+
                  '. Avoid this error: '+case['reject']+'.')
            nonce=sha256((name+'|'+key).encode()).hexdigest()[:32]
            j=submit(cfg,dict(nonce=nonce,title=case['title'],brief=brief,format=case["format"],
                        language=lang,intent='create'))
            entries[key]=j.name
            write(manifest,entries)
    if len(set(entries.values()))!=20:
        raise ValueError('Incomplete bilingual suite')
    return entries


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('suite')
    parser.add_argument('--include')
    args=parser.parse_args()
    cfg=Settings.load()
    cfg.prepare()
    print('Registered',len(enqueue(cfg,args.suite,args.include)),'jobs')
