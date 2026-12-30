"""One CLI call for creative direction, with one validation retry."""
import json
from agent import ask

from config import ROOT
from contracts import CATALOG, DIRECTION, FPS
from timeline import compile_movie, schedule, caption_groups
from storyboard import direct_lesson


def direct(job, brief, writing, selection, config):
    if writing["diagram"].get("kind"):
        return direct_lesson(brief,writing,selection,config,ask)
    prompt = (ROOT / 'direction.txt').read_text()
    lines=[]
    for beat, frames in schedule(writing,selection,config.wps):
        groups=caption_groups(beat["groups"],beat["stress"],frames)
        lines.append(dict(id=beat["id"],line=beat["line"],frames=frames,
                          cues=[[" ".join(g["words"]),round(g["start"]/frames,4)] for g in groups]))
    request = dict(topic=brief["title"], format=writing["format"],
                   language=writing["language"], decision=writing["rationale"],
                   lines=lines, maxGapFrames=3*FPS, fps=FPS,
                   measurements=writing["diagram"], catalog={k:v for k,v in CATALOG.items()
                                                          if v["family"] in {"trace","all"}})
    def check(proposal):
        artwork = proposal["illustrations"]
        subjects = {art["subject"].strip().casefold() for art in artwork.values()}
        if len(subjects) != len(artwork):
            raise ValueError("Choose distinct subjects for adjacent illustrations")
        return proposal, compile_movie(brief, {**writing, "shots": proposal["shots"]},
                                       selection, config.wps, config.app["name"])

    return ask(config, "director", prompt + "\n" + json.dumps(request, ensure_ascii=False),
               DIRECTION, check=check)
