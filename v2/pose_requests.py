"""Describe the two physical poses a reusable prop must supply."""
from contracts import array, obj, text, validate


POSES=array(obj(before=text(160),after=text(160),evidence=text(160)),1,24)


def _uses(placements):
    """Map playback directions and columns back to the artist's two endpoints."""
    requested={}
    for sid,row in placements.get("observations",{}).items():
        intent=placements.get("intent",{}).get(sid)
        if not row or not intent or not intent.get("evidence"):
            continue
        if row["kind"]=="subject" and row["state"] in ("change","reverse"):
            slot=row["slot"]
            before,after=intent["initial"],intent["result"]
            if row["state"]=="reverse":
                before,after=after,before
        elif row["kind"]=="state" and row["left"]["slot"]==row["right"]["slot"]:
            slot=row["left"]["slot"]
            ends={}
            for cell in (row["left"],row["right"]):
                end="after" if cell["state"] in ("after","change") else "before"
                ends[end]=cell["condition"]+" — "+cell["reading"]
            if len(ends)!=2:
                raise ValueError(f"{sid}: bind distinct poses to the two conditions")
            before,after=ends["before"],ends["after"]
        else:
            continue
        requested.setdefault(slot,{})[sid]=(before,after,intent["evidence"])
    return requested


def commission(resources,placements,*,previous=None,redraw=()):
    """Only re-evaluate a pinned prop when its uses change or a redraw is requested."""
    requested=_uses(placements)
    prior=_uses(previous.get("placements",{})) if previous else {}
    pinned={r["slot"]:r for r in previous.get("resources",[])} if previous else {}
    for item in resources:
        if item.get("kind")!="prop":
            continue
        slot=item["slot"]
        uses=requested.pop(slot,None)
        old=pinned.get(slot)
        if (old and slot not in redraw and prior.get(slot)==uses
                and old.get("rotations")==item.get("rotations")):
            # A pre-upgrade drawing has no pose contract. Keep that absence too.
            if "poses" in old:
                item["poses"]=old["poses"]
            continue
        if not uses:
            continue
        if item.get("rotations"):
            raise ValueError(f"{item['slot']}: use separate prop slots for rotation and changes of pose")
        # Equivalent scenes and a different panel order need no new drawing.
        poses=[dict(before=a,after=b,evidence=e) for a,b,e in sorted(set(uses.values()))]
        validate_poses(poses)
        item["poses"]=poses
    if requested:
        raise ValueError("A change of pose needs a commissioned prop")


def validate_poses(poses):
    validate(POSES,poses)
    before={p["before"].strip().casefold() for p in poses}
    after={p["after"].strip().casefold() for p in poses}
    if before & after:
        raise ValueError("Keep the before and after poses distinct and consistent across scenes")


def check_main(folder,parts):
    """Apply the film's grouping test before approving the prop in the library."""
    from PIL import Image, ImageChops, ImageFilter
    from mechanics import pinned

    art=pinned(folder)
    if not art or not art["groups"] or not art["groups"][0]["changed"]:
        raise ValueError("Change the main subject itself. A separate badge cannot show its new pose.")
    main=art["groups"][0]["parts"]
    # Freeze every translation. The change of layers alone must read on a phone.
    images={state:Image.new("RGBA",(410,336),"#282e37") for state in ("before","after")}
    for i,part in enumerate(parts):
        if part["name"] not in main:
            continue
        with Image.open(folder/f"{i}.png") as layer:
            for state,canvas in images.items():
                if part["visible"] in ("both",state):
                    canvas.alpha_composite(layer.convert("RGBA"))
    first,last=[im.convert("RGB").resize((156,128),Image.Resampling.LANCZOS)
                .filter(ImageFilter.GaussianBlur(.65)) for im in images.values()]
    # Use the same contrast and pixel floor as the phone-size pivot check.
    red,green,blue=ImageChops.difference(first,last).split()
    delta=ImageChops.lighter(ImageChops.lighter(red,green),blue)
    if sum(delta.histogram()[36:])<18:
        raise ValueError("Make the main subject's before and after layers clearly different at phone size.")
