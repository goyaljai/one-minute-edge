"""Write a timed draft from a researched brief. Owner approval is a separate step."""
import json
from copy import deepcopy
from agent import ask
from config import ROOT
from contracts import BEAT, array, obj, text, validate, bounded, one
from timeline import schedule

PHRASES = obj(**{key:item for key,item in BEAT["properties"].items() if key!="line"})
PHRASES["properties"]["pause"] = bounded(0.25,0.65)
COPY = obj(hooks=array(text(64),3,3), rationale=text(), description=text(), beats=array(PHRASES,4,15))
CTA = {"hinglish":"Play Store se app download karo.", "english":"Download the app from the Play Store."}


def draft(config, brief, research, purposes, invoke=ask):
    prompt = (ROOT / "writer.txt").read_text()
    params = dict(brief=brief, research=research, purposes=purposes, wps=config.wps,
                  cta=CTA[research["language"]])
    chart=research["diagram"]
    schema=deepcopy(COPY)
    beat_fields=schema["properties"]["beats"]["items"]["properties"]
    ids=[c["id"] for c in research["claims"]]
    if not ids or len(set(ids))!=len(ids):
        raise ValueError("The writer needs unique source IDs")
    beat_fields["claimIds"]=array(one(*ids),0,len(ids))
    schema["properties"]["beats"]["minItems"]=len(purposes)
    schema["properties"]["beats"]["maxItems"]=len(purposes)
    if chart.get("kind")=="classifier":
        params["computed"]={side:scorecard(chart[side]) for side in ("baseline","trial")}
    def check(proposal):
        validate(schema, proposal)
        script = {k:research[k] for k in ("topicId","format","language","claims","diagram")}
        script.update(proposal)
        script["beats"]=[dict(b,line=" ".join(b["groups"])) for b in proposal["beats"]]
        if len(script["beats"])!=len(purposes):
            raise ValueError("One beat per supplied purpose, including hook and CTA")
        if len(set(b["id"] for b in script["beats"])) != len(purposes):
            raise ValueError("Every beat needs a distinct id")
        if script["beats"][0]["line"]!=script["hooks"][0]:
            raise ValueError("Opening groups must reconstruct the first hook exactly")
        for selection in range(3):
            schedule(script,selection,config.wps)
        return script
    return invoke(config,"writer",prompt+"\n"+json.dumps(params,ensure_ascii=False),schema,check=check)


def scorecard(d):
    total=sum(d.values())
    def percent(n,den):
        return None if den==0 else round(100*n/den,2)
    return dict(total=total, missed=d["fn"],alerts=d["tp"]+d["fp"],
                accuracy=percent(d["tp"]+d["tn"],total),
                precision=percent(d["tp"],d["tp"]+d["fp"]), recall=percent(d["tp"],d["tp"]+d["fn"]))
