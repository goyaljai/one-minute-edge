import copy
import io
import re
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from werkzeug.datastructures import MultiDict
from app import MATERIAL
from companions import recording_material
from contracts import validate
from critic import DIMENSIONS
from editor import edit_script, version, submit, revise
from fixtures import pilot,create
from jobs import (ROOT,read,write,check_approval,check_render_approval,
                  render_fingerprint,status)
from production import prepare_script, research_check
from scene_edit import adjust
from storyboard import direct_lesson
from test_phase1 import Workspace
from timeline import validate_diagram,schedule
from worker import work


def form_for(job,hook=0,intent="save"):
    w=read(job/"writing.json")
    f=MultiDict(dict(hook=str(hook),intent=intent,version=version(job)))
    f.update({f"hook{i}":h for i,h in enumerate(w["hooks"])})
    for i,b in enumerate(w["beats"][:-1]):
        for k in ("line","stress","delivery","tag"):
            f[k+str(i)]=b[k]
        f.setlist(f"source{i}",b["claimIds"])
    return f


def mocked_chain(topic):
    # Exercise data flow on any input. These deliberately tiny fixtures never go to the live queue.
    claim=dict(id="example",claim=topic["required"][0],location="Example",url="https://example.org/test")
    research=dict(focus=topic["title"],gap="Read the evidence",avoid=topic["reject"],claims=[claim],
                  mustShow=[dict(concept=c,claimIds=["example"]) for c in topic["required"]])
    left,right="test-evidence","test-result"
    props=[dict(slot=k,subject=k+" "+topic["title"][:80],style="Carved",tags=["test",k]) for k in (left,right)]
    steps=[dict(source=left,target=right,sourceLabel="Input",targetLabel="Output",
                verb="Review",change=c,outcome="Example") for c in ("transfer","reject","recover","inspect")]
    plan=dict(format=topic["format"],rationale="One question",middle=["Example"]*4,
              diagram=dict(kind="story",illustrative=True,props=props,steps=steps))
    hook=topic["hook"]
    words=hook.split()
    lines=[[ " ".join(words[:4]), " ".join(words[4:])],["Consider this example"],["Examine the result"],
           ["Check again"],["Compare both examples"],["Play Store se","app download karo."]]
    copydata=dict(hooks=[hook,"Is this safe?","What happens next?"],description="Example",
                  rationale="Compare the two inputs",beats=[])
    for i,groups in enumerate(lines):
        parts=[p for p in groups if p]
        copydata["beats"].append(dict(id="step-"+str(i),line=" ".join(parts),pause=.4,stress=parts[0].split()[0],
                tag="fact" if i==2 else "fiction",claimIds=["example"] if i==2 else [],delivery="Pause"))
    instructions=[]
    for i,layout in enumerate(["teaser","bench","probe","solve","lesson","end"]):
        instructions.append(dict(code=None,id="step-"+str(i),layout=layout,title="Check the result" if i<5 else "Ready to check?",
            result="Result",detail="Detail",camera="locked",transition="cut",set="office",gesture="point",
            expression="calm",position="right",performer="engineer" if i==1 else "bit",
            move=dict(preset="build",target="subject",reason="Add evidence",cue=lines[i][0],label="")))
    direction=dict(lead=None,instructions=instructions,scenery=dict(subject="Study",style="Wood",tags=["wood","ink"]))
    reading=dict(hooks=[dict(subject=topic["title"],question=h) for h in copydata["hooks"]],
                 example=topic["required"][0],takeaway=topic["title"],complete=True,fragments=[],contextGaps=[])
    results={"researcher":research,"story editor":plan,"writer":copydata,"director":direction,
             "blind audience reader":reading,
             "audience classifier":dict(audience="general"),
             "isolated opening reader":dict(subject="Scope",question="What changed?",clear=True,
                                            curiosity=3,reason="A specific puzzle.",unfamiliar=[]),
             "source verifier":dict(pages=[dict(url=claim["url"],finalUrl=claim["url"],status="available",
                  note="Opened in full",claims=[dict(id="example",passage="Verified the example")])]),
             "source reader":dict(claims=[dict(id="example",supports=True,causality=True,reason="Matches")],wordingIssues=[]),
             "topic scope critic":dict(matches=[True,True,True],reasons=["Matches brief"]*3)}
    def fake(config,role,prompt,schema,check):
        if role=="writer":
            assert schema["properties"]["beats"]["items"]["properties"]["claimIds"]["items"]["enum"]==["example"]
        response=copy.deepcopy(results[role])
        if role=="director" and "observations" in schema["properties"]:
            cells=response.setdefault("observations",{})
            for sid,step in zip(schema["properties"]["observations"]["properties"],response["demonstrations"]):
                note=next(n for n in response["instructions"] if n["id"]==sid)
                ordinary=(step["view"] in ("auto","detail") and not note["code"] and
                          (response.get("diagram") or {}).get("scene")!=sid and response["intent"][sid]["view"]=="native")
                cells.setdefault(sid,dict(kind="static") if ordinary else None)
        return check(validate(schema,response))
    return results,fake


class Owner(Workspace,unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.login()

    def post(self,path,data):
        data=MultiDict(data)
        data["csrf"]=self.csrf
        return self.client.post(path,data=data,base_url=self.base)

    def test_ten_contracts_from_owner_input_to_scheduled_movie(self):
        for topic in read(ROOT/"fixtures/topics.json"):
            with self.subTest(topic=topic["id"]):
                data=dict(intent="write",title=topic["title"],nonce=f"{topic['id']:032x}")
                j=submit(self.settings,data)
                response,invoke=mocked_chain(topic)
                prepare_script(j,self.settings,invoke)
                self.assertEqual(read(j/"state.json")["stage"],"script")
                self.assertFalse((j/"approval.json").exists())
                with patch("worker.direct") as director:
                    work(self.settings,True)
                    director.assert_not_called()
                edit_script(j,form_for(j,intent="preview"),self.settings)
                approved=check_approval(j,self.settings)
                brief=read(j/"brief.json")
                script=read(j/"writing.json")
                direction,movie=direct_lesson(brief,script,approved,self.settings,invoke)
                self.assertEqual(movie["topic"],topic["title"])
                self.assertEqual(movie["scenes"][0]["line"],topic["hook"])
                self.assertEqual(movie["scenes"][1]["characters"][0]["id"],"engineer")
                self.assertEqual(movie["scenes"][2]["characters"][0]["id"],"bit")
                self.assertEqual(len(direction["resources"]),3)
                self.assertLessEqual(movie["frames"],2250)
                self.assertEqual(movie["scenes"][-1]["duration"],150)
                write(j/"scenes.json",movie)
                recording_material(j,self.settings)
                self.assertTrue(all((j/file).is_file() for file in MATERIAL))
                status(j,"draft","Offline contract")
                response["researcher"]["mustShow"][0]["claimIds"]=["unknown"]
                with self.assertRaisesRegex(ValueError,"existing claim"):
                    research_check(response["researcher"])
                chart=script["diagram"]
                chart["steps"][0]["source"]="missing"
                with self.assertRaisesRegex(ValueError,"prop"):
                    validate_diagram(chart)

    def test_brief_replay_stale_edit_and_script_approval(self):
        base="/v3/jobs"
        home=self.client.get("/v3/",base_url=self.base)
        nonce=re.search('name="nonce" value="([^"]+)"',home.text)[1]
        params=dict(nonce=nonce,title="A new question",brief="Short",prompt="A test")
        url=self.post(base,params).location
        self.assertEqual(self.post(base,params).location,url)
        self.assertIn("A new question",self.client.get(url,base_url=self.base).text)
        self.assertEqual(self.post(url+"/brief",params).status_code,409)
        j=self.settings.data/"jobs"/url.split("/")[-1]
        self.assertEqual(self.post(url+"/brief",dict(params,version=version(j),intent="write")).status_code,303)
        self.assertIn("research_queued",self.client.get(url,base_url=self.base).text)
        topic=read(ROOT/"fixtures/topics.json")[0]
        prepare_script(j,self.settings,mocked_chain(topic)[1])
        first=form_for(j,1)
        first["line1"]="Consider this small example"
        self.assertEqual(self.post(url+"/approve",first).status_code,303)
        self.assertEqual(self.post(url+"/approve",first).status_code,409)
        f=form_for(j,1,"approve")
        f.setlist("source2",[])
        self.assertEqual(self.post(url+"/approve",f).status_code,409)
        self.assertFalse((j/"approval.json").exists())
        self.assertEqual(self.post(url+"/approve",form_for(j,1,"approve")).status_code,303)
        self.assertEqual(check_approval(j,self.settings),1)
        fresh=revise(self.settings,j)
        self.assertNotEqual(fresh,j)
        self.assertFalse((fresh/"approval.json").exists())
        self.assertEqual(read(fresh/"writing.json"),read(j/"writing.json"))
        self.assertEqual(read(j/"approval.json")["reviewedBy"],"owner")

    def test_scene_revision_preserves_others_and_rolls_back_bad_layout(self):
        topic=read(ROOT/"fixtures/topics.json")[1]
        j=submit(self.settings,dict(nonce="c"*32,title=topic["title"],intent="write"))
        _,invoke=mocked_chain(topic)
        prepare_script(j,self.settings,invoke)
        edit_script(j,form_for(j,intent="preview"),self.settings)
        direction,movie=direct_lesson(read(j/"brief.json"),read(j/"writing.json"),0,self.settings,invoke)
        write(j/"direction.json",direction)
        write(j/"scenes.json",movie)
        write(j/"previews.json",[])
        for role in ("hook","diagnosis","result"):
            (j/(role+".png")).write_bytes(b"unchanged")
        (j/"preflight").mkdir()
        (j/"preflight/1.png").write_bytes(b"previous")
        write(j/"preflight/scenes.json",[dict(file="1.png",frame=s["start"]) for s in movie["scenes"]])
        write(j/"scene-check.json",dict(digest=render_fingerprint(j,self.settings)))
        status(j,"scene_review","Preview")
        url="/v3/jobs/"+j.name
        self.assertIn("Revise this scene",self.client.get(url,base_url=self.base).text)
        self.assertEqual(self.post(url+"/scenes",dict(version=version(j),scene=1,notes="Closer",
                intent="regenerate")).status_code,303)
        def direct(c,role,prompt,schema,images,check):
            return check(dict(title="New emphasis",result=movie["scenes"][1]["copy"]["result"],
                              detail=movie["scenes"][1]["copy"]["detail"],transition="focus",
                              camera="push",gesture="type",expression="smug",position="right"))
        def render(job,c,mode):
            self.assertEqual(mode,"scene")
            (job/"preflight/1.png").write_bytes(b"new")
        def reject(job,c):
            raise ValueError("bad layout")
        with self.assertRaisesRegex(ValueError,"bad layout"):
            adjust(j,self.settings,render,reject,direct)
        self.assertEqual((j/"preflight/1.png").read_bytes(),b"previous")
        self.assertEqual(read(j/"scenes.json"),movie)
        def ok(job,c):
            write(job/"scene-check.json",dict(digest=render_fingerprint(job,c)))
            status(job,"scene_review","Revised")
        adjust(j,self.settings,render,ok,direct)
        updated=read(j/"scenes.json")
        self.assertEqual(updated["scenes"][1]["title"],"New emphasis")
        updated["scenes"][1]=movie["scenes"][1]
        self.assertEqual(updated,movie)
        self.assertEqual(self.post(url+"/scenes",dict(version=version(j),intent="render")).status_code,303)
        from script_check import check_resume
        check_resume(j,self.settings,0,invoke)
        with patch("worker.finish") as finish:
            work(self.settings,once=True)
            finish.assert_called_once()
        check_render_approval(j,self.settings)

    def test_download_all_and_human_gate(self):
        j=create(self.settings)
        url="/v3/jobs/"+j.name
        self.assertEqual(self.client.get(url+"/all.zip",base_url=self.base).status_code,404)
        for f in ["video.mp4",*MATERIAL]:
            (j/f).write_bytes(b"original")
        write(j/"review.json",dict(assessment=dict(scores=dict.fromkeys(DIMENSIONS,5),findings=[])))
        write(j/"verification.json",dict(frames=120))
        status(j,"draft","Awaiting assessment")
        folder=j/"assets"/"replacement"
        folder.mkdir(parents=True)
        write(folder/"asset.json",dict(fallback=True,kind="prop",requestSubject="Device <one>"))
        page=self.client.get(url,base_url=self.base).text
        self.assertIn("Check 1 artwork substitution",page)
        self.assertIn("Device &lt;one&gt;",page)
        with self.client.get(url+"/video.mp4?download=1",base_url=self.base) as single:
            self.assertEqual(single.data,b"original")
            self.assertIn("attachment",single.headers["Content-Disposition"])
        with self.client.get(url+"/all.zip",base_url=self.base) as download:
            self.assertEqual(download.status_code,200)
            with ZipFile(io.BytesIO(download.data)) as files:
                self.assertEqual(set(files.namelist()),{"video.mp4",*MATERIAL})
        self.assertEqual(self.post(url+"/rating",dict(version=version(j),**dict.fromkeys(DIMENSIONS,5))).status_code,303)
        self.assertEqual(read(j/"state.json")["stage"],"draft")
        self.assertIn("missing",read(j/"rating.json")["issues"][0])

    def test_forbid_invented_observations(self):
        _,script=pilot()
        for hook in ("120 Hz deadline?", "60 Hz pe 14 ms?", "What about 90 Hz?","Achha क्या hua?"):
            with self.subTest(hook=hook), self.assertRaises(ValueError):
                schedule(dict(script,hooks=[hook,*script["hooks"][1:]]),0,2.3)
