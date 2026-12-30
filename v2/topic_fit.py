"""Blind audience reading before the script reviewer sees the owner's brief."""
from hashlib import sha256
import json

from agent import ask
from config import ROOT
from contracts import array,obj,text,validate
from jobs import read,write

READING=obj(hooks=array(obj(subject=text(150),question=text(180)),3,3),
            example=text(180),takeaway=text(180))
SCOPE=obj(matches=array({"type":"boolean"},3,3),reasons=array(text(180),3,3))


def audience_reading(job,config,script,invoke=ask):
    middle=script["beats"][1:-1]
    first=middle[:2]
    last=middle[-1:]
    payload=dict(language=script["language"],hooks=script["hooks"],
                 opening=[b["line"] for b in first],
                 example=[b["line"] for b in middle[2:-1]],
                 takeaway=[b["line"] for b in last])
    prompt=(ROOT/"topic-fit.txt").read_text()+"\n"+json.dumps(payload,ensure_ascii=False)
    digest=sha256(prompt.encode()).hexdigest()
    path=job/("topic-reading-"+digest[:16]+".json")
    result=(validate(READING,read(path)) if path.is_file() else
            invoke(config,"blind audience reader",prompt,READING,check=lambda value:validate(READING,value)))
    if not path.is_file():write(path,result)
    return result


def compare_scope(job,config,request,reading,invoke=ask):
    payload=dict(owner=dict(title=request["title"],brief=request["brief"],prompt=request["prompt"]),
                 viewer=reading)
    prompt=(ROOT/"topic-scope.txt").read_text()+"\n"+json.dumps(payload,ensure_ascii=False)
    digest=sha256(prompt.encode()).hexdigest()
    path=job/("topic-scope-"+digest[:16]+".json")
    result=(validate(SCOPE,read(path)) if path.is_file() else
            invoke(config,"topic scope critic",prompt,SCOPE,check=lambda value:validate(SCOPE,value)))
    if not path.is_file():write(path,result)
    return result
