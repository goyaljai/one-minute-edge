"""Offline fixtures for regression tests. Not used by the owner workflow."""
from config import ROOT
from contracts import WRITING,validate
from jobs import read,write,new_folder,status
from timeline import validate_brief


def pilot():
    writing = validate(WRITING, read(ROOT / "fixtures/android.json"))
    briefs = read(ROOT / "fixtures/topics.json")
    brief = next(row for row in briefs if row["id"] == writing["topicId"])
    return validate_brief(brief), writing


def create(config, *, prepared=None):
    """Prepare a regression job locally with reviewed fixture data."""
    brief, writing = prepared if prepared else pilot()
    validate_brief(brief)
    validate(WRITING, writing)
    if brief["id"] != writing["topicId"]:
        raise ValueError("Writing must belong to the chosen topic")
    job = new_folder(config)
    write(job / "brief.json", brief)
    write(job / "writing.json", writing)
    status(job, "script", "Choose a hook and approve the script")
    return job
