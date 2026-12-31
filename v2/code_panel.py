"""Safe, optional illustrative code. Unsupported snippets keep the normal scene."""
from copy import deepcopy
from calculations import UNITS,check_numeric,storage_panel
from contracts import CODE,validate,integer,one,obj,text,array

# This is a director input only. Compiled and saved scenes still use CODE.
QUANTITY = obj(kind=one("packed_size"), count=integer(1,10**15), bits=integer(1,128),
               unit=one(*UNITS), symbol=text(12), cue=text(96), label=text(22),
               claimIds=array(text(32),1,16))


def prepare_code(value, beat, claims, groups=None, frames=None):
    if isinstance(value,dict) and value.get("kind")=="packed_size":
        validate(QUANTITY,value)
        if not set(value["claimIds"]).issubset(beat["claimIds"]):
            raise ValueError("Use only sources for the current calculation")
        value=storage_panel(**{k:value[k] for k in ("count","bits","unit","symbol","cue","label")},
                            claims=value["claimIds"])
    try:
        validate(CODE,value)
        if value['cue'].casefold() not in beat['line'].casefold():
            return None
        if groups is not None:
            before=beat['line'].casefold().index(value['cue'].casefold())
            word=len(beat['line'][:before].split())
            count=0
            for group in groups:
                count+=len(group['words'])
                if word<count:
                    if frames-group['start']<36:
                        return None
                    break
        known={c['id'] for c in claims}
        if not value['claimIds'] or not set(value['claimIds'])<=known:
            return None
        # No executing, compiling or interpreting author-provided code. This
        # release supports labelled pseudocode only; Kotlin needs separate proof.
        for line in [*value['lines'],*value['result']]:
            if any(ord(c)<32 or ord(c)==127 for c in line) or len(line.expandtabs())>32:
                return None
        panel=deepcopy(value)
    except (ValueError,TypeError,KeyError):
        return None
    check_numeric(panel)
    return panel
