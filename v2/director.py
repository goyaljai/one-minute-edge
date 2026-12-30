"""One director for every new job. Ordered clips are selected from the layout contracts."""
from agent import ask
from jobs import read
from storyboard import direct_lesson


def direct(job,brief,writing,selection,config):
    notes=read(job/"request.json").get("prompt","") if (job/"request.json").exists() else ""
    if (job/"approval.json").is_file():
        for note in read(job/"approval.json").get("visualNotes",[]):
            notes+="\nCorrect this visual before illustration. Restate concisely within the label limit: "+note
    if (job/"final-editor.json").is_file():
        notes+="\nSource and illustration guidance: "+read(job/"final-editor.json")["direction"]
    return direct_lesson(brief,writing,selection,config,ask,notes,commissions=(job/"request.json").exists())
