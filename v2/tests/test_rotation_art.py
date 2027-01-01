"""Exercise accepted artwork at source and phone resolution, independently of any topic."""
from copy import deepcopy
import unittest

from artwork import (ROTATING_LAYERS, acquire, assemble, render_previews, search,
                     validate_request)
from asset_requests import reconcile_assets
from editor import submit
from jobs import read, status, write
from test_phase1 import Workspace


class RotatingArtwork(Workspace,unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.job=submit(self.settings,dict(title="Which indicator moved?",intent="create",nonce="3"*32))
        status(self.job,"artwork","Private test")
        self.spec=dict(slot="unit",subject="Instrument",style="Painted",tags=["metal","paper"],
                       rotations=[dict(part="pointer",purpose="Show a changing direction")])
        self.base=dict(name="plate",dx=0,dy=0,anchor=None,visible="both",
                       shapes='<rect x="32" y="58" width="340" height="218" fill="#EFE5CA"/>')
        self.moving=dict(name="pointer",dx=0,dy=0,visible="both",
                         anchor=dict(parent="plate",x=122,y=166),
                         shapes='<path d="M122 166L122 84" stroke="#17385F" stroke-width="13"/>')
        self.layers=[self.base,self.moving]

    def assemble(self):
        return assemble(dict(layers=self.layers),prop=True,rotations=self.spec["rotations"])

    def draw(self):
        return render_previews(self.tmp,*self.assemble(),transparent=True)

    def test_rotation_alone_and_identical_endpoints(self):
        svg,parts=self.assemble()
        self.assertNotIn("transform",svg)
        self.assertEqual(parts[1]["anchor"],self.moving["anchor"])
        self.assertIsNone(parts[0]["anchor"])
        full=self.draw()
        self.assertEqual(len(full),8)
        for a,b,c,d in (full[:4],full[4:]):
            self.assertEqual(a.read_bytes(),d.read_bytes())
            self.assertEqual(len({p.read_bytes() for p in (a,b,c)}),3)

    def test_legacy_schema_has_no_optional_executable_content(self):
        with self.assertRaises(ValueError):
            assemble(dict(layers=self.layers),prop=True)
        self.moving["shapes"]='<path d="M122 166L122 84" transform="rotate(30)"/>'
        with self.assertRaisesRegex(ValueError,"Invalid SVG attribute"):
            self.assemble()
        with self.assertRaises(ValueError):
            validate_request(self.spec,"image")
        with self.assertRaises(ValueError):
            validate_request(dict(self.spec,rotations=self.spec["rotations"]*2),"prop")

    def test_missing_detached_or_invalid_parts(self):
        for change in (dict(anchor=None),dict(name="other"),dict(dx=1),dict(visible="after"),
                       dict(anchor=dict(parent="plate",x=0,y=336)),
                       dict(anchor=dict(parent="plate",x=1.5,y=6)),
                       dict(anchor=dict(parent="pointer",x=122,y=166)),
                       dict(anchor=dict(parent="unknown",x=122,y=166)),
                       dict(anchor=dict(parent="plate",x=122,y=166,script="unsafe"))):
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.layers[1]=dict(self.moving,**change)
                self.assemble()
        self.layers=[self.moving,self.base]
        with self.assertRaisesRegex(ValueError,"earlier fixed"):
            self.assemble()
        self.layers=[self.base,self.moving,dict(self.base,name="rim",dy=5)]
        with self.assertRaisesRegex(ValueError,"common offset"):
            self.assemble()

    def test_pivot_cannot_float_off_either_layer(self):
        self.moving["anchor"]["x"]=97
        with self.assertRaisesRegex(ValueError,"solid ink"):
            self.draw()
        self.moving["anchor"]["x"]=122
        self.base["shapes"]='<circle cx="296" cy="166" r="68" fill="#EFE5CA"/>'
        with self.assertRaisesRegex(ValueError,"solid ink"):
            self.draw()

    def test_sweep_clearance_includes_parent_offset(self):
        # Both endpoint images fit, but a rotation to the left could touch the border.
        for reach,shift in [(125,0),(114,-10)]:
            self.base["dx"]=shift
            self.moving["shapes"]=f'<path d="M122 166h{reach}" stroke="#17385F" stroke-width="12"/>'
            with self.subTest(reach=reach),self.assertRaisesRegex(ValueError,"during its sweep"):
                self.draw()

    def test_one_moving_part_must_not_mask_a_second_static_part(self):
        self.spec["rotations"].append(dict(part="second",purpose="A second physical reading"))
        second=dict(self.moving,name="second",anchor=dict(parent="plate",x=286,y=166),
                    shapes='<circle cx="286" cy="166" r="44" fill="#801102"/>')
        self.layers.append(second)
        self.base["dy"]=5
        with self.assertRaisesRegex(ValueError,"second needs a distinct"):
            self.draw()
        second["shapes"]='<path d="M286 166h70" stroke="#801102" stroke-width="11"/>'
        self.draw()
        self.layers.append(dict(self.base,name="cover",shapes='<rect x="200" y="75" width="164" height="170" fill="#EFE5CA"/>'))
        with self.assertRaisesRegex(ValueError,"second needs a distinct"):
            self.draw()

    def test_failed_anchor_review_is_bounded_and_persisted(self):
        calls=[]
        def bad(cfg,role,prompt,schema):
            calls.append(role)
            self.assertEqual(schema,ROTATING_LAYERS)
            return dict(layers=[self.base,dict(self.moving,anchor=None)])
        for _ in range(2):
            with self.assertRaisesRegex(ValueError,"moving parts|pivot artwork"):
                acquire(self.settings,self.job,self.spec,bad,kind="prop")
        self.assertEqual(calls,["illustrator"]*3)
        self.assertEqual(len(read(self.job/"asset-review-unit.json")),3)
        self.assertTrue(read(self.job/"assets/unit/asset.json")["fallback"])
        self.assertFalse(list((self.settings.data/"library").glob("*/asset.json")))

    def test_pin_only_matching_capabilities_and_preserve_prior_version(self):
        calls=[]
        def generate(cfg,role,prompt,schema,images=()):
            calls.append(role)
            if role=="illustrator":
                self.assertIn("pointer",prompt)
                return dict(layers=self.layers)
            self.assertEqual(len(images),8)
            self.assertNotEqual(images[4].read_bytes(),images[5].read_bytes())
            return dict(recognisability=5,phone=5,style=5,decision="approve",feedback="Clear movement")
        saved=acquire(self.settings,self.job,self.spec,generate,kind="prop")
        self.assertEqual(calls,["illustrator","art director"])
        self.assertEqual(search(self.settings,self.spec,kind="prop").name,saved["id"])
        plain={k:v for k,v in self.spec.items() if k!="rotations"}
        alternate=deepcopy(self.spec)
        alternate["rotations"][0]["purpose"]="A different purpose"
        for wrong in (plain,alternate):
            self.assertIsNone(search(self.settings,wrong,kind="prop"))
        self.assertEqual(reconcile_assets(self.job,[dict(self.spec,kind="prop")]),[])
        prior=(self.job/"assets/unit/animation.json").read_bytes()
        archive,=reconcile_assets(self.job,[dict(plain,kind="prop")])
        self.assertEqual((archive/"asset/animation.json").read_bytes(),prior)
        self.assertEqual((self.settings.data/"library"/saved["id"]/"animation.json").read_bytes(),prior)
        self.assertEqual(acquire(self.settings,self.job,self.spec,None,kind="prop"),saved)

    def test_legacy_cached_drawing_is_never_used_as_a_rotation(self):
        old={k:v for k,v in self.spec.items() if k!="rotations"}
        meta=dict(old,enabled=True,kind="prop",hash="old",version=1,review=dict(decision="approve",
                  recognisability=5,style=5,phone=5))
        for folder in (self.settings.data/"library/test",self.job/"assets/unit"):
            folder.mkdir(parents=True)
            write(folder/"asset.json",meta)
        self.assertIsNone(search(self.settings,self.spec,kind="prop"))
        self.assertEqual(search(self.settings,old,kind="prop").name,"test")
        with self.assertRaisesRegex(ValueError,"different approved asset"):
            acquire(self.settings,self.job,self.spec,None,kind="prop")
        archive,=reconcile_assets(self.job,[dict(self.spec,kind="prop")])
        self.assertEqual(read(archive/"asset/asset.json"),meta)

    def test_translucent_layer_without_trackable_pixels_is_redrawn(self):
        self.moving['shapes']=self.moving['shapes'].replace('/>',' opacity="0.6"/>')
        with self.assertRaisesRegex(ValueError,'transparent'):
            self.draw()
