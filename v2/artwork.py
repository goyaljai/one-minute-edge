"""Versioned v2 illustration cache with a private, immutable copy for each job."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from agent import ask
from config import ROOT
from contracts import array, integer, obj, text, validate
from jobs import lock, read, write

SCORES = ("recognisability", "style", "phone")
REVIEW = obj(**{k: integer(1,5) for k in SCORES}, feedback=text(1200))
PART = obj(name=text(32), dx=integer(-10,10), dy=integer(-10,10))
DRAW = obj(svg=text(40000), parts=array(PART,2,6))
REQUEST = obj(slot=text(40), subject=text(), style=text(), tags=array(text(40),2,12))
NS = "{http://www.w3.org/2000/svg}"
ET.register_namespace("", NS[1:-1])
SHAPES = {"path":"d","rect":"x y width height rx ry","circle":"cx cy r",
          "ellipse":"cx cy rx ry","polygon":"points","polyline":"points","line":"x1 x2 y1 y2"}
COMMON = {
    "fill": r"#[0-9a-fA-F]{6}|none", "stroke": r"#[0-9a-fA-F]{6}|none",
    "stroke-linecap": "round|square|butt", "stroke-linejoin": "round|miter|bevel",
    "opacity": r"0|1|0?\.[0-9]+", "stroke-width": r"\d{1,2}(\.\d+)?",
    "d": r"[mMlLhHvVcCsSqQtTaAzZ0-9.,+\s-]+", "points": r"[0-9.,+\s-]+",
}
HEADER = {"width":"410", "height":"336", "viewBox":"0 0 410 336"}


def sanitize(drawing):
    validate(DRAW, drawing)
    raw = drawing["svg"]
    if "<!" in raw or "<?" in raw or "&" in raw:
        raise ValueError("SVG declarations and entities are forbidden")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        raise ValueError("Invalid SVG markup") from e
    if root.tag != NS+"svg" or root.attrib != HEADER or len(root) != len(drawing["parts"]):
        raise ValueError("Invalid SVG artboard or group count")
    nodes = list(root.iter())
    if len(nodes)>350 or any((node.text or "").strip() or (node.tail or "").strip() for node in nodes):
        raise ValueError("SVG may contain only shapes, up to 350 nodes")
    names = set()
    for group, part in zip(root, drawing["parts"], strict=True):
        name = part["name"]
        if (group.tag!=NS+"g" or group.attrib!={"id":name} or name in names
                or not re.fullmatch(r"[a-z][a-z0-9-]{0,31}", name) or not len(group)):
            raise ValueError("Named top-level SVG parts must match the motion spec in order")
        names.add(name)
        for node in group:
            tag = node.tag.removeprefix(NS)
            if tag not in SHAPES or node.tag != NS+tag or len(node):
                raise ValueError("Unsupported SVG element")
            for key, val in node.attrib.items():
                allowed = SHAPES[tag].split() + ["fill","stroke","stroke-width","opacity",
                                                  "stroke-linecap","stroke-linejoin"]
                if key not in allowed or not re.fullmatch(COMMON.get(key,r"-?\d{1,4}(\.\d+)?"),val):
                    raise ValueError("Invalid SVG attribute " + key)
    if not any(p["dx"] or p["dy"] for p in drawing["parts"]):
        raise ValueError("At least one part should move")
    return ET.tostring(root,encoding="unicode")


def render_previews(folder, svg, parts, *, transparent=False):
    """Rasterize on a padded canvas so the original viewport cannot hide overflow."""
    root = ET.fromstring(svg)
    images = []
    for i, part in enumerate(parts):
        item = ET.Element(NS+"svg", width="450",height="376",viewBox="-20 -20 450 376")
        item.append(root[i])
        images.append(ET.tostring(item,encoding="unicode"))
    result = subprocess.run(["node","art/check.mjs",str(folder)],cwd=ROOT,
                            input=json.dumps({"parts":parts,"images":images,"transparent":transparent}),text=True,
                            capture_output=True,timeout=25)
    if result.returncode:
        raise ValueError("Raster check failed. Verify paths, part visibility and motion staying in bounds.")
    return [folder / name for name in ("preview.png","end.png","phone.png","phone-end.png")]


def search(config, request, excluded=(), *, kind="image"):
    tags = {s.casefold() for s in request["tags"]}
    options = []
    for path in (config.data / "library").glob("*/asset.json"):
        if path.parent.is_symlink() or path.is_symlink():
            continue
        meta = read(path)
        if (not meta["enabled"] or meta["hash"] in excluded or meta.get("kind","image")!=kind
                or any(meta["review"].get(k,0)<4 for k in SCORES)):
            continue
        prior = {s.casefold() for s in meta["tags"]}
        similarity = len(prior & tags)/len(prior | tags)
        if meta["subject"].strip().casefold()==request["subject"].strip().casefold() or similarity>=.8:
            options.append((similarity,meta["version"],path.parent))
    return max(options)[-1] if options else None


def pin(source, destination):
    """Never expose a half-copied version after a worker interruption."""
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as directory:
        staging = Path(directory) / "snapshot"
        shutil.copytree(source, staging)
        staging.rename(destination)
    return read(destination / "asset.json")


def acquire(config, job, request, invoke=ask, *, kind="image"):
    validate(REQUEST, request)
    if kind not in {"image","prop","scenery"}:
        raise ValueError("Unknown asset role")
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}",request["slot"]):
        raise ValueError("Invalid asset slot")
    library = config.data / "library"
    destination = job / "assets" / request["slot"]
    if (destination / "asset.json").is_file():
        saved=read(destination/"asset.json")
        if saved.get("kind","image")!=kind or saved.get("requestSubject",saved.get("subject")) not in (None, request["subject"]):
            raise ValueError("This slot already contains a different approved asset. Use a new slot.")
        return saved
    used = {read(path).get("hash") for path in (job / "assets").glob("*/asset.json")}
    with lock(config.data / "library.lock"):
        match = search(config, request, used,kind=kind)
        if match:
            return pin_request(match,destination,request)
    role = ("Draw a free-standing prop, transparent around the silhouette, with a generous outer margin. "
            "No backdrop, no enclosing panel. The motion should move a meaningful named part."
            if kind=="prop" else "Draw an edge-to-edge illustration with a still background.")
    brief = role + "\n" + json.dumps(request)
    draw_prompt = (ROOT / "art/draw.txt").read_text() + "\n" + brief
    judge_prompt = (ROOT / "art/review.txt").read_text() + "\n" + brief
    history_file = job / ("asset-review-"+request["slot"]+".json")
    history = read(history_file) if history_file.exists() else []
    for attempt in range(len(history), 3):
        prompt = draw_prompt + ("\nFeedback: "+history[-1]["feedback"] if history else "")
        with TemporaryDirectory(dir=config.data / "tmp") as scratch:
            staging = Path(scratch)
            try:
                drawing = invoke(config, "illustrator", prompt, DRAW)
                svg = sanitize(drawing)
                digest = hashlib.sha256((svg+json.dumps(drawing["parts"], sort_keys=True)).encode()).hexdigest()
                if digest in used:
                    raise ValueError("An adjacent post already uses this drawing. Change the subject and silhouette.")
                previews = render_previews(staging, svg, drawing["parts"],transparent=kind=="prop")
            except (ValueError, TimeoutError, subprocess.TimeoutExpired) as error:
                review = {"feedback": str(error)[:500]}
            else:
                try:
                    review = validate(REVIEW, invoke(config, "art director", judge_prompt, REVIEW, images=previews))
                except (ValueError, TimeoutError) as error:
                    review = {"feedback": str(error)[:500]}
            history.append(review)
            write(history_file, history)
            if any(review.get(k,0)<4 for k in SCORES):
                continue
            with lock(config.data / "library.lock"):
                library.mkdir(mode=0o700,exist_ok=True)
                match = search(config,request,used,kind=kind)
                if match is None:
                    counter = config.data / "asset-versions.json"
                    versions = read(counter) if counter.exists() else {}
                    key = request["subject"].strip().casefold()
                    for path in library.glob("*/asset.json"):
                        stored = read(path)
                        name = stored["subject"].strip().casefold()
                        versions[name] = max(versions.get(name, 0), stored["version"])
                    version = versions.get(key, 0)+1
                    while (library / (digest[:20]+"-"+str(version))).exists():
                        version += 1
                    versions[key] = version
                    write(counter, versions)
                    ident = digest[:20] + "-" + str(version)
                    match = library / ident
                    (staging / "art.svg").write_text(svg)
                    (staging / "prompt.txt").write_text(prompt)
                    write(staging / "animation.json",drawing["parts"])
                    write(staging / "asset.json",{**request,"id":ident,"version":version,"kind":kind,
                          "hash":digest,"enabled":True,"review":review,"fallback":False})
                    staging.rename(match)
                return pin_request(match,destination,request)
    destination.mkdir(parents=True,exist_ok=True)
    fallback = {"slot":request["slot"],"fallback":True,"kind":kind,"requestSubject":request["subject"],
                "label":"Draft · Artwork unavailable"}
    write(destination / "asset.json",fallback)
    return fallback


def pin_request(source,destination,request):
    saved=pin(source,destination)
    saved.update(slot=request["slot"],requestSubject=request["subject"])
    write(destination/"asset.json",saved)
    return saved


def change_asset(config, ident, operation):
    if not re.fullmatch(r"[a-f0-9]{20}-[0-9]+",ident):
        raise KeyError("Unknown asset")
    with lock(config.data / "library.lock"):
        folder = config.data / "library" / ident
        if folder.resolve()!=folder or not (folder/"asset.json").is_file():
            raise KeyError("Unknown asset")
        if operation=="delete":
            shutil.rmtree(folder)
        elif operation in ("disable","enable"):
            info = read(folder/"asset.json")
            write(folder/"asset.json",dict(info,enabled=operation=="enable"))
        else:
            raise ValueError("Unknown operation")
