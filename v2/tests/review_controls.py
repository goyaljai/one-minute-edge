"""Test controls for relative motion and pair order."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from evidence import sheets
from mechanics import local_failures,repeated

DEFECT={"observation":"The moving head never touches the material; compression is absent.",
        "suggestion":"Show the head come into contact and the stock become visibly shorter against the fixed base."}


def sequence(root,works):
    root.mkdir(exist_ok=True,parents=True)
    files={}
    records=[]
    for n in (0,8,23,42,58,71,80):
        k=max(0,min(1,(n-8)/50)) if works else 0
        # Identical camera translation and LED in both versions.
        shift=round(n*.35)
        im=Image.new("RGB",(360,640),"#1c242c")
        pen=ImageDraw.Draw(im)
        def box(coords,color,r=6):
            x,y,u,v=coords
            pen.rounded_rectangle((x+shift,y,u+shift,v),r,color)
        pen.text((38,86),"Can it compress?",fill="white",font=ImageFont.load_default(size=32))
        box((23,155,304,425),"#3d5260")
        box((52,180,275,402),"#131920")
        box((136,180,195,219+int(k*130)),"#768f98")
        box((78,203+int(k*130),257,237+int(k*130)),"#c9e7ec")
        box((113,max(303,237+int(k*130)),220,392),"#ffac53")
        box((63,392,261,405),"#b4c5d2")
        box((250,164,262,176),"#6bf3be" if n>=20 else "#989a9e")
        pen.text((67,499),"Compress the block",fill="#f1f0e5",font=ImageFont.load_default(size=24))
        path=root/f"{n}.png"
        im.save(path)
        files[n]=path
        records.append(dict(frame=n,parts=[dict(name="platen",visible=True,matrix=[1,0,0,1,0,130*k])],
                            camera=[1,0,0,1,shift,0]))
    index=[dict(sceneId="press",frames=list(files),line="Compress the block against the stationary bed.")]
    pages,_=sheets(index,files,root)
    return (index,pages),records


def controls(dest):
    bad,before=sequence(dest/"one",False)
    good,after=sequence(dest/"two",True)
    needs={"parts":[dict(name="platen",motion="translate")]}
    a=dict(id="first",concept="compression",action="move",states=["open","closed"])
    replay=dict(a,id="recap")
    checks=dict(locked_detected=bool(local_failures(needs,before)),
                travel_valid=not local_failures(needs,after),
                still_bed_valid=not local_failures({"parts":[]},before),
                recap_valid=not repeated([a,replay]),
                different_claim_flagged=bool(repeated([a,dict(replay,concept="unload")])),
                reset_valid=not repeated([a,dict(replay,concept="unload",states=["closed","open"])]))
    return checks,bad,good
