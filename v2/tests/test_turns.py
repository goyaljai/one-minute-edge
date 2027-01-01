from copy import deepcopy
from math import sin,cos,radians
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image,ImageDraw
from jobs import write
from outcomes import check
from rotation import angle,commission,evidence
from turn_pixels import measure


class Turns(unittest.TestCase):
    def setUp(self):
        self.cues=dict(setup=0,act=15,result=55,hold=70)
        self.scene=dict(start=0,id="show",duration=90,events=[dict(action=k,offset=v) for k,v in self.cues.items()],
                        diagram=dict(steps=[dict(source="g",target="g",change="inspect")]),move=dict(preset="build"))
        self.track=dict(part="beam",purpose="visible indicator",mode="spin",direction="ccw",
                        start="act",end="result",after="hold",degrees=360)
        self.row=dict(kind="rotation",slot="g",tilt=0,tracks=[self.track])
        self.p=dict(observations=dict(show=self.row))
        self.parts=[dict(name="base"),dict(name="beam",anchor=dict(parent="base",x=150,y=170))]

    def test_contract_rejects_wrong_subject_unsupported_speed_and_duplicate_parts(self):
        check(self.scene,1,self.p,"")
        for field,value in (("part","../bad"),("direction","left"),("mode","turn"),("degrees",361)):
            p=deepcopy(self.p)
            p["observations"]["show"]["tracks"][0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                check(self.scene,1,p,"")
        self.row["slot"]="other"
        with self.assertRaises(ValueError):
            check(self.scene,1,self.p,"")
        self.row["slot"]="g"
        self.row["tracks"].append(self.track)
        with self.assertRaises(ValueError):
            check(self.scene,1,self.p,"")

    def test_commission_one_asset_for_different_scene_requests(self):
        resources=[dict(slot="g"),dict(slot="unrelated")]
        extra=dict(self.row,tracks=[dict(self.track,part="handle")])
        commission(resources,dict(one=self.row,two=extra))
        self.assertEqual([p["part"] for p in resources[0]["rotations"]],["beam","handle"])
        self.assertEqual(resources[1],dict(slot="unrelated"))
        extra["tracks"][0].update(part="beam",purpose="something else")
        with self.assertRaises(ValueError):
            commission(resources,dict(one=self.row,two=extra))

    def test_timing_and_directions(self):
        self.assertEqual([angle(self.track,self.cues,t) for t in (10,15,25,35,55,80)],[0,0,-90,-180,-360,-360])
        self.track.update(direction="cw",after="continue")
        self.assertEqual(angle(self.track,self.cues,65),450)
        self.track.update(mode="turn",after="hold",degrees=90)
        self.assertAlmostEqual(angle(self.track,self.cues,25),90*.15625)
        self.assertEqual(angle(self.track,self.cues,35),45)

    def samples(self):
        for f in range(self.scene["duration"]):
            a=angle(self.track,self.cues,f)
            x,y=450+f,720
            basis=dict(pivot=[x,y],parentPivot=[x,y],angle=a,body=0,scale=1.5,
                       tip=[x+75*cos(radians(a)),y+75*sin(radians(a))])
            yield dict(frame=f,rotations=dict(beam=basis))

    def test_parent_basis_and_required_intermediate_samples(self):
        rows=list(self.samples())
        def issues(data):return list(evidence(self.scene,self.row,data,self.parts))
        self.assertFalse(issues(rows))
        self.assertTrue(issues(rows[:16]+rows[55:]))
        for name,value in (("angle",0),("body",-90),("parentPivot",[360,720]),("scale",.01)):
            damaged=deepcopy(rows)
            damaged[25]["rotations"]["beam"][name]=value
            self.assertTrue(issues(damaged))
        self.parts[1]["anchor"]["parent"]="wrong"
        self.assertTrue(issues(rows))

    def test_pixels_reject_camera_only_and_reversed_motion_on_a_moving_parent(self):
        rows=list(self.samples())
        movie=dict(frames=len(rows),scenes=[self.scene])
        with TemporaryDirectory() as folder:
            job=Path(folder)
            slot=job/"assets/g"
            slot.mkdir(parents=True)
            write(slot/"animation.json",self.parts)
            layer=Image.new("RGBA",(410,336))
            ImageDraw.Draw(layer).rectangle((150,162,254,178),fill="#4be5b2")
            layer.save(slot/"1.png")
            def frames(factor):
                for row in rows:
                    v=row["rotations"]["beam"]
                    x,y=[p/3 for p in v["pivot"]]
                    a=radians(factor*v["angle"])
                    im=Image.new("RGB",(360,640),"#202332")
                    ImageDraw.Draw(im).line((x,y,x+52*cos(a),y+52*sin(a)),fill="#4be5b2",width=9)
                    yield im
            for factor in (1,0,-1):
                result=measure(job,movie,rows,frames(factor),self.p["observations"])
                self.assertEqual(bool(result["failures"]),factor!=1,result)

    def test_repeated_spokes_cannot_alias_to_a_slower_reverse_spin(self):
        from turn_pixels import ambiguous_period
        spokes=Image.new("RGBA",(410,336))
        draw=ImageDraw.Draw(spokes)
        for a in range(0,360,15):
            draw.line((205,168,205+133*cos(radians(a)),168+133*sin(radians(a))),
                      width=8,fill="#efae32")
        center=dict(x=205,y=168)
        self.assertIsNotNone(ambiguous_period(spokes,center,10))
        self.assertIsNone(ambiguous_period(spokes,center,4))

    def test_hold_is_measured_after_the_actual_last_turn(self):
        self.track.update(end="hold")
        self.p["requirements"]=dict(show=dict(holdFrames=21))
        with self.assertRaisesRegex(ValueError,"completed rotation"):
            check(self.scene,1,self.p,"")
        self.track.update(end="result")
        check(self.scene,1,self.p,"")
