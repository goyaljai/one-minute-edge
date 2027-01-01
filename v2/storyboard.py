"""Plan a sequence from supported components. The director supplies the visual emphasis."""
from contracts import CATALOG, SHOT, obj, array, text, one
from timeline import schedule, caption_groups, compile_movie
from config import ROOT
from display import LIMITS,copy_safety,check_visible
from quality import check_queue
import outcomes
import rotation
import json
import re

from contracts import CODE_OPTION, ART_BRIEF, ILLUSTRATION, MOVE_BRIEF, PRESETS, TABLEAU, validate

VIEW=one("auto","detail","compare","queue","balance","pivot","resolve","project","compensate")

POSITION = one("left","right")
NOTE = obj(id=text(32),layout=one(*CATALOG),title=text(LIMITS["title"]),result=text(LIMITS["copy.result"]),detail=text(LIMITS["copy.detail"]),
           camera=SHOT["camera"],transition=SHOT["transition"],set=SHOT["set"],
           gesture=one("idle","point","celebrate","type","run","fall","facepalm"),
           expression=one("calm","smug","shocked","angry","sad"),position=POSITION)
def note_schema(family, commissions=False, chart=None):
    layouts=eligible(family)
    code=CODE_OPTION
    if commissions:
        from code_panel import QUANTITY
        code={"anyOf":[*CODE_OPTION["anyOf"],QUANTITY]}
    fields={**NOTE["properties"],"layout":one(*layouts),"move":MOVE_BRIEF,"code":code}
    if family=="story":
        fields["performer"]=one("bit","engineer","student","none")
    props=dict(instructions=array(obj(**fields),4,15),
               scenery=ILLUSTRATION)
    if family=="story":
        props["lead"]={"anyOf":[{"type":"string","pattern":"^[a-z][a-z0-9-]{0,31}$"},{"type":"null"}]}
    if family=="trace":
        props["gallery"]=array(ART_BRIEF,2,2)
    elif family!="story":
        props["cover"]=ILLUSTRATION
    if commissions:
        request=obj(scene=text(32),art=ILLUSTRATION)
        props["performance"]=request
        if family=="story":
            props["diagram"]={"anyOf":[request,{"type":"null"}]}
            if chart is not None:
                slot=one(*(p["slot"] for p in chart["props"]))
                step=obj(**{**TABLEAU["properties"],"source":slot,"target":slot},view=VIEW)
                n=len(chart["steps"])
                props["demonstrations"]=array(step,n,n)
                props["lead"]={"anyOf":[slot,{"type":"null"}]}
    return obj(**props)


def eligible(family):
    choices={"all",family}
    if family!="trace":
        choices.add("explainer")
    if family=="classifier_single":
        choices.add("classifier")
    return {name:item for name,item in CATALOG.items() if item["family"] in choices and
            not (family=="classifier_single" and name in {"triage","verdict"})}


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
    # Land a visible cue on the last paired comparison when the director
    # left the presenter at rest. The action clock uses the final reveal.
    for index in range(len(shots)-1,-1,-1):
        shot=shots[index]
        if shot["layout"] in {"verdict","experiment","receipts","lesson"} and shot["characters"]:
            actor=shot["characters"][0]
            if actor["id"]=="bit" and actor["action"]=="idle" and not (
                    index and shots[index-1]["characters"] and shots[index-1]["characters"][0]["action"]=="point"):
                actor["action"]="point"
            break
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


def resolve_move(move,beat,frames,phrases,layout,previous):
    name=move["preset"]
    cue=move["cue"].casefold()
    quote=beat["line"].casefold()
    if cue not in quote:
        raise ValueError(f"Quote an exact phrase in the line on {beat['id']}")
    if name=="focus_zoom" and previous and previous.get("move",{}).get("preset")==name:
        raise ValueError("Use a different move after a focus zoom")
    if layout=="end" and name not in {"crossfade","build","wipe"}:
        raise ValueError("Use a soft transition or a build on the closing invitation")
    if not previous and name not in {"focus_zoom","build","push_in"}:
        raise ValueError("The opening must start with a visible subject")
    if name=="count_up" and layout not in {"focus","ruler","scan"}:
        raise ValueError("Count-up needs a measured chart")
    if name in {"map_dive","stamp"} and not move["label"].strip():
        raise ValueError("Give a short landing label or verdict")
    if move["target"]=="gesture" and layout!="hero":
        raise ValueError("Use gesture on the swiping device only")
    if move["target"]=="thread" and layout not in {"scope","focus","lanes","replay"}:
        raise ValueError("Thread targets need a trace layout")
    if move["target"] in {"source","destination"} and CATALOG[layout]["family"]!="story":
        raise ValueError("Object pairs belong to story scenes")
    defaults=PRESETS[name]
    word_index=len(quote[:quote.index(cue)].split())
    start=0
    total=0
    for group in phrases:
        total+=len(group["words"])
        if word_index<total:
            start=group["start"]
            break
    if name in {"morph","wipe","crossfade","overlay","build"}:
        start=0
    hold=9
    duration=min(defaults["duration"],frames-defaults["returnFrames"]-hold)
    start=min(start,frames-duration-defaults["returnFrames"]-hold)
    return {**defaults,**move,"start":start,"duration":duration}


def directed_script(writing,direction):
    """Keep approved speech intact. Reconcile example visuals after any editorial corrections."""
    chart=writing["diagram"]
    if "demonstrations" in direction:
        if chart.get("kind")!="story":
            raise ValueError("An instrument cannot be changed by the director")
        middle=writing["beats"][1:-1]
        steps=validate(array(TABLEAU,len(middle),len(middle)),direction["demonstrations"])
        for beat,row in zip(middle,steps,strict=True):
            # Earlier drafts may still contain numbers the writer subsequently removed.
            for number in re.findall(r"(?<!\w)\d+(?:[.,]\d+)*%?",row["outcome"]):
                if number not in re.findall(r"(?<!\w)\d+(?:[.,]\d+)*%?",beat["line"]):
                    raise ValueError(f"Outcome for {beat['id']} needs wording from the final line. Omit {number}.")
        used={step[key] for step in steps for key in ("source","target")}
        chart=dict(chart,steps=steps,props=[p for p in chart["props"] if p["slot"] in used])
    return dict(writing,shots=direction["shots"],diagram=chart)


def check_opening(scene,selected):
    """The headline uses caption groups. The recording guide uses the spoken line."""
    heading=" ".join(word for cue in scene["captions"] for word in cue["words"])
    if scene["preview"]!="hook" or heading!=selected or scene["line"]!=selected:
        raise ValueError("The opening headline and recording line must preserve the selected wording")


def compile_notes(brief,writing,selection,config,result,proposal_ids=None,*,prior_direction=None,redraw=()):
    windows=schedule(writing,selection,config.wps)
    # Repairs also recompile locked shots. Keep their existing handoff behavior.
    if proposal_ids is None:
        proposal_ids={beat["id"] for beat,_ in windows}
    queues={beat["id"] for (beat,_),step in zip(windows[1:-1],result.get("demonstrations",[]))
            if step["view"]=="queue"}
    shots=[]
    for (beat,frames),note in zip(windows,result["instructions"],strict=True):
        if beat["id"]!=note["id"]:
            raise ValueError("Preserve ids in order")
        layout=note["layout"]
        item=CATALOG[layout]
        groups=caption_groups(beat["groups"],beat["stress"],frames)
        sequence=item["sequence"]
        offsets=cue_offsets(groups,len(sequence),frames)
        events=[dict(at=round(t/frames,6),action=key) for t,key in zip(offsets,sequence,strict=True)]
        actors=[]
        if item.get("presenter") or layout=="end" or layout=="replay":
            actors=[dict(id="bit",position=note["position"],emotion=note["expression"],
                         action=note["gesture"])]
        elif item["actor"] and note.get("performer","none")!="none":
            actors=[dict(id=note["performer"],position=note["position"],emotion=note["expression"],
                         action=note["gesture"])]
        shots.append(dict(id=note["id"],layout=layout,preview=item.get("preview"),events=events,
                          title="" if item.get("preview")=="hook" else note["title"],
                          copy=dict(result=note["result"],detail=note["detail"],
                                    label="Illustrative trace" if item["family"]=="trace" else "Example"),
                          transition="cut" if not shots else note["transition"],
                          characters=actors,camera=note["camera"],set=note["set"]))
        if beat["id"] in queues:
            intent=result.get("intent",{}).get(beat["id"],{})
            if (item["family"]!="story" or note.get("code") is not None
                    or intent.get("view","native")!="native" or (result.get("diagram") or {}).get("scene")==beat["id"]):
                raise ValueError(f"{beat['id']}: queue needs a native story shot without code, instrument or schematic")
            note={**note,"move":dict(preset="build",target="subject",cue=beat["line"].split()[0],
                                       reason="Keep every arrival and the waiting line visible",label="")}
        if note.get("code") is not None:
            from code_panel import prepare_code
            panel=prepare_code(note["code"],beat,writing["claims"],groups,frames)
            if panel and shots and len(shots)>1 and layout!="end":
                shots[-1]["code"]=panel
                # A code panel has fixed readable framing; never zoom or stamp it.
                note={**note,"move":dict(preset="build",target="subject",reason="Read code then inspect its illustrative result",cue=beat["line"].split()[0],label="")}
        kind=(result.get("observations",{}).get(beat["id"]) or {}).get("kind")
        if (result.get("intent",{}).get(beat["id"],{}).get("view","native")!="native"
                or kind in {"state","equal","distance","displacement","measured","procedure","subject","rotation"}
                or (kind=="handoff" and beat["id"] in proposal_ids)):
            # The component owns its camera, cues and result hold. A second
            # diagram camera would crop or stamp over the demonstration.
            note={**note,"move":dict(preset="build",target="subject",
                  reason="Keep the demonstration and its reference visible together",
                  cue=beat["line"].split()[0],label="")}
        if "move" in note:
            previous=shots[-2] if len(shots)>1 else None
            shots[-1]["move"]=resolve_move(note["move"],beat,frames,groups,layout,previous)
            shots[-1]["camera"]="locked"
    stage_notes(shots)
    direction=dict(shots=shots)
    views={}
    if "demonstrations" in result:
        direction["demonstrations"]=[]
        confirmed=set()
        def numbers(line):
            return set(re.findall(r"(?<!\w)\d+(?:[.,]\d+)*%?",line))
        for shot,step,(beat,_) in zip(shots[1:-1],result["demonstrations"],windows[1:-1],strict=True):
            confirmed.update(numbers(beat["line"]))
            view=validate(VIEW,step["view"])
            if view in {"balance","pivot","resolve","project","compensate"} and step["source"]!=step["target"]:
                # In a force view arrows are generated annotations on one body.
                # An explicit main object resolves older arrow-endpoint drafts
                # without keyword guessing or a topic-specific prop selection.
                body=result.get("lead")
                if body not in {p["slot"] for p in writing["diagram"].get("props",[])}:
                    raise ValueError(f"{view} on {shot['id']} needs one physical subject: declare lead or use the same prop slot for source and target. The view draws the force arrows.")
                step=dict(step,source=body,target=body)
            if view=="compare":
                left,right=shot["copy"]["detail"],shot["copy"]["result"]
                if (left.strip().casefold()==right.strip().casefold() and
                        (result.get("observations",{}).get(shot["id"]) or {}).get("kind")!="equal"):
                    raise ValueError(f"Show the different observations on {shot['id']} in detail and result")
                if not (numbers(left)|numbers(right))<=confirmed:
                    raise ValueError(f"Only compare quantities already established by this point on {shot['id']}")
            direction["demonstrations"].append({k:v for k,v in step.items() if k!="view"})
            if view!="auto":
                views[shot["id"]]=view
    plan=compile_movie(brief,directed_script(writing,direction),selection,config.wps,config.app["name"])
    check_opening(plan["scenes"][0],writing["hooks"][selection])
    gallery=result.get("gallery",[])
    if len({p["slot"] for p in gallery})!=len(gallery) or len({p["subject"].casefold() for p in gallery})!=len(gallery):
        raise ValueError("Phone posts must be visually different with unique slot IDs")
    needed={p["slot"] for p in plan["scenes"][0]["diagram"].get("props",[])}
    if result.get("lead"):needed.add(result["lead"])
    resources=[dict(p,kind="prop") for p in writing["diagram"].get("props",[]) if p["slot"] in needed]
    resources.extend(dict(p,kind="image") for p in gallery)
    for name,kind in [("cover","prop"),("scenery","scenery")]:
        if result.get(name):
            resources.append(dict(result[name],slot="scene-"+name,kind=kind))
    if len({r["slot"] for r in resources})!=len(resources):
        raise ValueError("Each resource requires its own slot")
    placements={"gallery":[p["slot"] for p in gallery],"scenery":"scene-scenery"}
    lead=result.get("lead")
    if lead is not None:
        if lead not in {p["slot"] for p in writing["diagram"].get("props",[])}:
            raise ValueError("Choose the opening subject from the existing prop slots")
        placements["cover"]=lead
    if views:
        placements["views"]=views
    if "cover" in result:
        placements["cover"]="scene-cover"
    by_id={s["id"]:s for s in shots}
    for key,kind in (("performance","action"),("diagram","diagram")):
        if not result.get(key):
            continue
        request=result[key]
        scene=by_id.get(request["scene"])
        if not scene or scene["preview"]=="hook" or scene["layout"]=="end":
            raise ValueError(f"Select a middle beat for {key}")
        if key=="performance" and not any(c["id"]=="bit" for c in scene["characters"]):
            raise ValueError("Choose the performance scene where Bit is the presenter")
        if key=="diagram" and scene.get("code"):
            raise ValueError("Commission the schematic on a different beat from the code/result panel")
        if key=="diagram" and CATALOG[scene["layout"]]["family"]!="story":
            raise ValueError("A new diagram belongs on a general story beat")
        slot="scene-"+kind
        if any(p["slot"]==slot for p in resources):
            raise ValueError("Use distinct asset IDs")
        resources.append(dict(request["art"],slot=slot,kind=kind))
        placements[key]=dict(scene=scene["id"],slot=slot)
    if "intent" in result:
        from action_plan import assigned
        placements=assigned(placements,plan,result["intent"])
    if "observations" in result:
        observations=validate(outcomes.schema(writing["beats"]),result["observations"])
        placements["observations"]={k:v for k,v in observations.items() if v is not None}
    for i,s in enumerate(plan["scenes"]):
        outcomes.check(s,i,placements," ".join(r["line"] for r in plan["scenes"][:i+1]),
                       proposal=s["id"] in proposal_ids)
        check_queue(s,i,placements)
        copy_safety(s,i,placements)
        check_visible(s,placements)
    rotation.commission(resources,placements.get("observations",{}))
    import pose_requests
    pose_requests.commission(resources,placements,previous=prior_direction,redraw=redraw)
    return dict(direction,resources=resources,placements=placements),plan


def direct_lesson(brief,writing,selection,config,invoke,notes="",commissions=False):
    family=writing["diagram"].get("kind","trace")
    prompt=(ROOT/"lesson-direction.txt").read_text()
    if commissions:
        prompt+="\n"+(ROOT/"commission.txt").read_text()
    lines=[dict(id=beat["id"],line=beat["line"],delivery=beat["delivery"],frames=frames,claimIds=beat["claimIds"],
                codeCues=[" ".join(g["words"]) for g in caption_groups(beat["groups"],beat["stress"],frames) if frames-g["start"]>=36],
                allowedOutcomeNumbers=re.findall(r"(?<!\w)\d+(?:[.,]\d+)*%?",beat["line"]))
           for beat,frames in schedule(writing,selection,config.wps)]
    request=dict(language=writing["language"],format=writing["format"],topic=brief["title"],
                 lines=lines,claims=writing["claims"],diagram=writing["diagram"],layouts=eligible(family),moves=PRESETS,preferences=notes)
    required="[code-result-required]" in notes
    if required:
        prompt+="\nAt least one middle beat MUST contain a short code/result panel. Use nullable code on every instruction. Preserve approved speech; choose a line that already explains the result. Use the supplied claimIds and a phrase from codeCues, which leave room to read the result."
    contract=note_schema(family,commissions,writing["diagram"])
    if commissions:
        from action_plan import LIBRARY, GUIDANCE, schema_for
        contract=obj(**contract["properties"],intent=schema_for(writing["beats"]))
        if family=="story":
            contract=obj(**contract["properties"],observations=outcomes.schema(writing["beats"]))
            prompt+="\n"+outcomes.GUIDANCE
            # Make the distinction visible beside the supplied outline, whose
            # preliminary steps predate the director's choice of presentation.
            request["waitingLine"]={
                "useWhen":"Repeated arrivals stay waiting together and the line grows. Reserve this beat before assigning the schematic.",
                "demonstration":{"view":"queue","change":"inspect"},
                "intent":{"view":"native","tags":[],"direction":"none"},
                "endpoints":"A single incoming item and a distinct destination",
                "avoid":"One delayed item, a fixed count, a full resource alone, processing, or a failure. Overload shows a failure mark."
            }
        request["supportedActions"]=LIBRARY
        prompt+="\n"+GUIDANCE
    def check(result):
        compiled=compile_notes(brief,writing,selection,config,result)
        if required and not any(s.get("code") for s in compiled[1]["scenes"]):
            raise ValueError("Include at least one valid, sourced, mobile-readable pseudocode/result panel in a middle beat")
        return compiled
    return invoke(config,"director",prompt+"\n"+json.dumps(request,ensure_ascii=False),
                  contract,check=check)
