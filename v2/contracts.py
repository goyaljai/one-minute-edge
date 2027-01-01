"""Closed contracts for pilot inputs and frame-based scene documents."""
import json
import re
from display import FIELDS
from pathlib import Path
from urllib.parse import urlsplit
from jsonschema import Draft202012Validator

CATALOG = json.loads((Path(__file__).parent / "motion/catalog.json").read_text())
PRESETS = json.loads((Path(__file__).parent / "motion/moves.json").read_text())

FPS = 30
MAX_FRAMES = 75 * FPS
CTA_FRAMES = 5 * FPS


def obj(**properties):
    return {"type": "object", "properties": properties,
            "required": list(properties), "additionalProperties": False}


def one(*choices):
    return {"type": "string", "enum": list(choices)}


def array(item, minimum=0, maximum=24):
    return {"type": "array", "items": item, "minItems": minimum, "maxItems": maximum}


def integer(start=0, stop=MAX_FRAMES):
    return {"type": "integer", "minimum": start, "maximum": stop}


def text(limit=500):
    return {"type": "string", "minLength": 1, "maxLength": limit, "pattern": r"\S"}


class SpokenLine(dict):
    """Validate complete spoken lines locally without forcing a mid-sentence cutoff."""
    def __init__(self,max_words,limit=240):
        self.max_words=max_words
        self.proposal=text(limit)
        super().__init__(self.proposal,pattern=r'^\S+(?: \S+){0,'+str(max_words-1)+r'}$')


def proposal_schema(schema):
    """Only timed speech defers its word count until the response is complete."""
    if isinstance(schema,SpokenLine):
        return schema.proposal
    if isinstance(schema,dict):
        return {k:proposal_schema(v) for k,v in schema.items()}
    if isinstance(schema,list):
        return [proposal_schema(v) for v in schema]
    return schema


def bounded(start, stop):
    return {"type": "number", "minimum": start, "maximum": stop}


def public_url(value):
    """Check the same public reference format in the web editor and the worker."""
    if not value or len(value)>2048 or re.search(r"[\s\x00-\x1f\x7f\\]",value):
        return False
    try:
        url=urlsplit(value)
        if (url.scheme!="https" or url.username is not None or url.port not in {None,443}
                or not url.hostname):
            return False
        labels=url.hostname.encode("idna").decode().lower().split(".")
    except ValueError:
        return False
    return (len(labels)>1 and re.fullmatch(r"[a-z][a-z0-9-]*",labels[-1]) is not None
            and labels[-1] not in {"local","localhost","internal","lan","home","arpa","onion"}
            and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",s) for s in labels))


def validate(schema, data):
    error = next(Draft202012Validator(schema).iter_errors(data), None)
    if error:
        if isinstance(error.schema,SpokenLine) and error.validator=="pattern":
            path=".".join(str(k) for k in error.absolute_path) or "line"
            raise ValueError(f"{path} needs a complete sentence of at most {error.schema.max_words} words. "
                             "Use single spaces and express one shorter idea without merging words.")
        # An optional object otherwise reports "not valid under any of the given
        # schemas" even when the only mistake is one over-length string.
        def precise(e):
            if e.validator=="maxLength":
                return e
            for child in e.context:
                found=precise(child)
                if found is not None:
                    return found
        limit=precise(error)
        if limit is not None:
            path=".".join(str(k) for k in limit.absolute_path) or "document"
            raise ValueError(f"{path} has {len(limit.instance)} characters, maximum {limit.validator_value}. Rewrite it in full")
        field = ".".join(str(k) for k in error.absolute_path) or "document"
        raise ValueError(f"{field}: {error.message}")
    return data


FORMAT = one("A", "B")
LANGUAGE = one("hinglish", "english")
TOPIC = obj(id=integer(1, 2147483647), title=text(), format=FORMAT, hook=text(70),
            required=array(text(), 2), reject=text())
SOURCE = obj(id=text(32), claim=text(), url={"type": "string", "pattern": "^https://[^/ ]+/.+"},
             location=text())
LINE = dict(id=text(32), line=text(300), tag=one("fact", "opinion", "fiction"),
            claimIds=array(text(32)), stress=text(36), delivery=text(180))
BEAT = obj(**LINE, pause=bounded(0, 2), groups=array(text(100), 1))
# Only shipped components may be requested. Extend these when a new asset is reviewed.
ACTOR = obj(id=one("bit", "engineer", "student"), position=one("left", "right"),
            action=one("idle", "point", "celebrate", "type", "run", "fall", "facepalm"),
            emotion=one("calm","smug","shocked","angry","sad"))
ACTION = one(*sorted({a for item in CATALOG.values() for a in item["sequence"]}))
SHORT = {"type": "string", "maxLength": 38}
MOVE_BRIEF = obj(preset=one(*PRESETS),target=one("gesture","thread","source","destination","reading","subject","evidence"),
                 reason=text(220),cue=text(96),label={"type":"string","maxLength":22})
MOVE=obj(**MOVE_BRIEF["properties"],start=integer(),duration=integer(1),returnFrames=integer(),zoom=bounded(1,1.8))
SHOT = dict(copy=obj(label=SHORT, result=dict(SHORT,maxLength=FIELDS["copy.result"]["savedMax"]), detail=dict(SHORT,maxLength=FIELDS["copy.detail"]["savedMax"])),
            preview={"anyOf": [one("hook","diagnosis","result"), {"type": "null"}]},
            layout=one(*CATALOG),
            set=one("phone","office","terminal","classroom","street","server"), camera=one("push", "locked"),
            transition=one("cut", "focus", "match", "wipe"),
            title={"type": "string", "maxLength": FIELDS["title"]["savedMax"]}, characters=array(ACTOR, 0, 1))
MEASUREMENT = obj(rates=array(integer(24, 480), 2, 2), workMs=bounded(.1, 100), uiMs=bounded(.1, 100),
                  task=text(18), lanes=array(text(16), 2, 2), illustrative={"const": True, "type": "boolean"})
TRACE = obj(**MEASUREMENT["properties"], presentation=obj(target=integer(1,10),
            before=integer(1,15), after=integer(1,15)))
COUNTS = obj(**{k: integer(0,100) for k in ("tp","fp","fn","tn")})
CLASSIFIER = obj(kind=one("classifier"),positive=text(12),negative=text(12),item=text(16),
                 baseline=COUNTS,trial=COUNTS,illustrative={"const":True,"type":"boolean"})
SINGLE_COUNTS = obj(**{k: integer(0,10000) for k in ("tp","fp","fn","tn")})
CLASSIFIER_SINGLE = obj(kind=one("classifier_single"),positive=text(12),negative=text(12),item=text(16),
                        counts=SINGLE_COUNTS,illustrative={"const":True,"type":"boolean"})
DECODER = obj(kind=one("decoder"),prefixes=array(text(10),2,2),token=text(10),
              continuations=array(array(text(11),2,2),2,2),weights=array(array(integer(0,100),3,3),2,2),
              illustrative={"const":True,"type":"boolean"})
SLOT = {"type":"string","pattern":"^[a-z][a-z0-9-]{0,31}$"}
ART_BRIEF = obj(slot=SLOT, subject=text(160),style=text(180),tags=array(text(32),2,8))
TABLEAU = obj(source=SLOT,target=SLOT,sourceLabel=text(16),targetLabel=text(16),
              verb=text(18),change=one("transfer","reject","inspect","recover","contrast","overload"),
              outcome=text(26))
STORY = obj(kind=one("story"),props=array(ART_BRIEF,1,6),steps=array(TABLEAU,4,9),
            illustrative={"const":True,"type":"boolean"})
DIAGRAM = {"anyOf":[MEASUREMENT,TRACE,CLASSIFIER,CLASSIFIER_SINGLE,DECODER,STORY]}
ILLUSTRATION = obj(subject=text(), style=text(), tags=array(text(40),2,12))
CODE = obj(language=one("pseudocode"), lines=array(text(32),2,3),
           resultLabel=text(22), result=array(text(32),1,2), cue=text(96),
           claimIds=array(text(32)), illustrative={"const":True,"type":"boolean"})
CODE_OPTION = {"anyOf":[CODE,{"type":"null"}]}

def movable(fields):
    # Old saved configurations remain valid; new optional panels are data only.
    return {"anyOf":[obj(**fields),obj(**fields,move=MOVE),
                     obj(**fields,code=CODE),obj(**fields,move=MOVE,code=CODE)]}


SHOTS = array(movable(dict(id=text(32), **SHOT, events=array(obj(
    at=bounded(0,.99), action=ACTION), 1, 12))), 4)
WRITING = obj(topicId=integer(1, 2147483647), language=LANGUAGE, format=FORMAT, rationale=text(),
             hooks=array(text(64), 3, 3), description=text(), claims=array(SOURCE, 1),
             diagram=DIAGRAM, beats=array(BEAT, 4))
SCRIPT = obj(**WRITING["properties"], shots=SHOTS)
CAPTION = obj(words=array(text(42), 1, 4), highlight=integer(0, 3),
              start=integer(), duration=integer(1))
SCENE = movable(dict(**LINE, **SHOT, format=FORMAT, start=integer(), duration=integer(1),
            captions=array(CAPTION, 1), events=array(obj(offset=integer(), action=ACTION), 1, 12),
            diagram=DIAGRAM))
MOVIE = obj(version={"type": "integer", "const": 1}, language=LANGUAGE, topic=text(),
            fps=integer(FPS, FPS), frames=integer(1), scenes=array(SCENE, 4),
            appName={"type": "string", "maxLength": 36}, draft={"type": "boolean", "const": True})
