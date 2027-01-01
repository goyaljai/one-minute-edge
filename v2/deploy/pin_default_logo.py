"""Pin a reviewed owner logo to the default and jobs that have not reached layout.

Run only with the owner's explicit branding instruction. Finished jobs retain their media.
"""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from branding import normalize_logo,save_logo
from config import Settings
from jobs import check_approval,fingerprint,inherited_ids,lock,read,writable_job,write

ELIGIBLE={"research_queued","researching","writing","script","script_check","queued","directing"}


def pin(config,content):
    inherited=inherited_ids(config.data)
    save_logo(config.data,content)
    counts={"pinned":0,"busy":0,"later":0}
    roots=[config.data/"jobs",config.data/"corrections"/"jobs"]
    for root in roots:
        if not root.is_dir():
            continue
        for state_file in root.glob("*/state.json"):
            job=state_file.parent
            if not writable_job(job,inherited) or not (job/"request.json").is_file():
                counts["later"]+=1
                continue
            try:
                with lock(job/"execution.lock",wait=False),lock(job/"state.lock"):
                    state=read(state_file)
                    if (state["stage"] not in ELIGIBLE or (job/"scenes.json").exists()
                            or (job/"stills-approval.json").exists() or (job/"video.mp4").exists()):
                        counts["later"]+=1
                        continue
                    approval_file=job/"approval.json"
                    if approval_file.is_file():
                        check_approval(job,config)
                    save_logo(job,content)
                    if approval_file.is_file():
                        approval=read(approval_file)
                        approval["digest"]=fingerprint(job,approval["hook"],config)
                        write(approval_file,approval)
                        check_approval(job,config)
                    counts["pinned"]+=1
            except BlockingIOError:
                counts["busy"]+=1
    return counts


if __name__=="__main__":
    config=Settings.load()
    if config.preview or not config.app["storeUrl"]:
        raise SystemExit("Configure the existing Play Store listing before setting the logo")
    image=Path(__file__).resolve().parents[1]/"branding_assets"/"level-up-with-jai.png"
    with image.open("rb") as source:
        result=pin(config,normalize_logo(source))
    print("Default logo saved; pending job pins:",result)
