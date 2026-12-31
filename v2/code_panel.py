"""Safe, optional illustrative code. Unsupported snippets keep the normal scene."""
from copy import deepcopy
from contracts import CODE,validate


def prepare_code(value, beat, claims, groups=None, frames=None):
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
        return deepcopy(value)
    except (ValueError,TypeError,KeyError):
        return None
