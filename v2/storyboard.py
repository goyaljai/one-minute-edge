"""Plan a sequence from supported components. The director supplies the visual emphasis."""
from contracts import CATALOG, SHOT, obj, array, text, one
from timeline import schedule, caption_groups, compile_movie
from config import ROOT
import json
import re

# A tour of each instrument. Layout selection may also be supplied per beat.
TOURS = {
    "classifier":["teaser","sample","scan","matrix","metrics","triage","ratios","verdict","end"],
    "decoder":["teaser","contexts","tokens","embedding","attention","predict","append","experiment","end"],
}
POSITION = one("left","right")
NOTE = obj(id=text(32),title=text(32),result=text(22),detail=text(25),
           camera=SHOT["camera"],transition=SHOT["transition"],set=SHOT["set"],
           gesture=one("idle","point","celebrate","type","run","fall","facepalm"),
           expression=one("calm","smug","shocked","angry","sad"),position=POSITION)
NOTES = obj(instructions=array(NOTE,4,15))


def stage_notes(shots):
    """Preserve the director's choices while resolving dangling units and gesture loops."""
    last=None
    for shot in shots:
        if CATALOG[shot["layout"]].get("presenter") and not shot["characters"]:
            # The compiler records a presenter explicitly even on tours saved
            # before this layout had a safe slot.
            shot["characters"]=[dict(id="bit",position="left",action="point",emotion="calm")]
        title=shot["title"]
        final=title.split()[-1] if title.split() else ""
        result=shot["copy"]["result"]
        if final.isdigit() and result.startswith(final+" ") and len(title+result[len(final):])<=40:
            shot["title"]=title+result[len(final):]
        if re.search(r"\b(\d+)\s*$",shot["title"]):
            raise ValueError("End the title with a complete idea and the unit of the quantity")
        if shot["characters"]:
            bit=shot["characters"][0]
            if bit["action"]==last and last in {"point","celebrate","type","facepalm"}:
                bit["action"]="idle"
                if bit["emotion"]=="calm" and shot["layout"] in ("metrics","triage","focus","split"):
                    bit["emotion"]="shocked"
            last=bit["action"]
    return shots


def cue_offsets(phrases,n,frames):
    # Anchor each change to the nearest phrase while protecting the final hold.
    times=[0]
    for i in range(1,n):
        target=round(frames*i/n)
        lo=max(times[-1]+13,frames-90*(n-i),target-13)
        hi=min(times[-1]+90,frames-18-(n-1-i)*13,target+13)
        if hi<lo:
            raise ValueError("The line needs more visual events")
        candidates=[p["start"] for p in phrases if lo<=p["start"]<=hi]
        times.append(min(candidates,key=lambda t:abs(t-target),default=min(hi,max(lo,target))))
    return times


def direct_lesson(brief,writing,selection,config,invoke,layouts=None):
    family=writing["diagram"]["kind"]
    layouts=layouts or TOURS[family]
    windows=schedule(writing,selection,config.wps)
    if len(windows)!=len(layouts):
        raise ValueError("Provide a supported layout for each beat")
    notes=[]
    for (beat,frames),layout in zip(windows,layouts,strict=True):
        item=CATALOG[layout]
        notes.append(dict(id=beat["id"],line=beat["line"],layout=layout,
                          visual=item["description"],presenter=item.get("presenter",False)))
    prompt=(ROOT/"lesson-direction.txt").read_text()
    request=dict(language=writing["language"],story=notes,diagram=writing["diagram"])
    def check(result):
        shots=[]
        for (beat,frames),layout,note in zip(windows,layouts,result["instructions"],strict=True):
            if beat["id"]!=note["id"]:
                raise ValueError("Preserve ids in order")
            item=CATALOG[layout]
            groups=caption_groups(beat["groups"],beat["stress"],frames)
            sequence=item["sequence"]
            offsets=cue_offsets(groups,len(sequence),frames)
            events=[dict(at=round(t/frames,6),action=key) for t,key in zip(offsets,sequence,strict=True)]
            actors=[]
            if item.get("presenter") or layout=="end":
                actors=[dict(id="bit",position=note["position"],emotion=note["expression"],
                             action=note["gesture"])]
            shots.append(dict(id=note["id"],layout=layout,preview=item.get("preview"),events=events,
                              title="" if item.get("preview")=="hook" else note["title"],
                              copy=dict(result=note["result"], detail=note["detail"], label="Example"),
                              transition="cut" if not shots else note["transition"],
                              characters=actors,camera=note["camera"],set=note["set"]))
        stage_notes(shots)
        plan=compile_movie(brief,dict(writing,shots=shots),selection,config.wps,config.app["name"])
        return dict(shots=shots),plan
    return invoke(config,"director",prompt+"\n"+json.dumps(request,ensure_ascii=False),NOTES,check=check)
