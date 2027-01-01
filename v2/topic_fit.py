"""Blind audience reading before the script reviewer sees the owner's brief."""
from hashlib import sha256
import json

from agent import ask
from config import ROOT
from contracts import array,obj,text,validate
from jobs import read,write

READING=obj(hooks=array(obj(subject=text(150),question=text(180)),3,3),
            example=text(180),takeaway=text(180),complete={"type":"boolean"},
            fragments=array(obj(id=text(32),reason=text(160)),0,15))
SCOPE=obj(matches=array({"type":"boolean"},3,3),reasons=array(text(180),3,3))


def audience_reading(job,config,script,invoke=ask,*,hook=None):
    middle=script["beats"][1:-1]
    payload=dict(language=script["language"],hooks=script["hooks"],
                 selectedOpening=None if hook is None else script["hooks"][hook],
                 openingId=script["beats"][0]["id"],
                 story=[dict(id=b["id"],line=b["line"]) for b in middle],
                 invitation=script["beats"][-1]["line"])
    def check(answer):
        validate(READING,answer)
        if answer["complete"]==bool(answer["fragments"]):
            raise ValueError("Locate every incomplete thought by its line ID")
        if any(f["id"] not in {b["id"] for b in script["beats"]} for f in answer["fragments"]):
            raise ValueError("Use the supplied line ID for each fragment")
        return answer
    prompt=(ROOT/"topic-fit.txt").read_text()+"\n"+json.dumps(payload,ensure_ascii=False)
    digest=sha256(prompt.encode()).hexdigest()
    path=job/("topic-reading-"+digest[:16]+".json")
    result=(check(read(path)) if path.is_file() else
            invoke(config,"blind audience reader",prompt,READING,check=check))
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
