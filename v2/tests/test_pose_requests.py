"""State evidence must survive commissioning, raster review and cache reuse."""
from copy import deepcopy
import unittest

from artwork import PROP_LAYERS, acquire, assemble, search, validate_request
from asset_requests import reconcile_assets
from editor import submit
from jobs import read, status, write
from pose_requests import commission
from test_phase1 import Workspace


class Commission(unittest.TestCase):
    def setUp(self):
        self.intent=dict(initial="Hatch closed",result="Hatch open",evidence="The opening is visible")
        self.forward=dict(kind="subject",slot="unit",state="change")
        self.closed=dict(slot="unit",state="before",condition="Rest",reading="Closed")
        self.open=dict(slot="unit",state="after",condition="Lift",reading="Open")
        self.pair=dict(kind="state",left=self.closed,right=self.open)
        self.prop=dict(kind="prop",slot="unit")

    def bind(self,row,**intent):
        prop=deepcopy(self.prop)
        other=dict(kind="prop",slot="other")
        commission([prop,other],dict(observations=dict(a=row),intent=dict(a=dict(self.intent,**intent))))
        self.assertNotIn("poses",other)
        return prop

    def test_forward_and_reverse_reuse_one_pair_without_mutating_intent(self):
        backward=dict(self.forward,state="reverse")
        intent=dict(self.intent,initial=self.intent["result"],result=self.intent["initial"])
        placements=dict(observations=dict(a=self.forward,b=backward),intent=dict(a=self.intent,b=intent))
        prior=deepcopy(placements)
        commission([self.prop],placements)
        self.assertEqual(placements,prior)
        self.assertEqual(self.prop["poses"],[dict(before="Hatch closed",after="Hatch open",
                                                   evidence=self.intent["evidence"])])

    def test_comparison_uses_bound_endpoint_even_on_swapped_and_animated_sides(self):
        expected=self.bind(self.pair)
        swapped=dict(self.pair,left=dict(self.open,state="change"),right=dict(self.closed,state="reverse"))
        self.assertEqual(self.bind(swapped),expected)
        self.assertEqual(expected["poses"],[dict(before="Rest — Closed",after="Lift — Open",
                                                 evidence=self.intent["evidence"])])

    def test_distinct_evidence_for_one_slot_is_stable_across_scene_order(self):
        rows=dict(a=self.forward,b=self.pair)
        intents=dict(a=self.intent,b=dict(self.intent,evidence="Compare the same hatch"))
        other=deepcopy(self.prop)
        commission([self.prop],dict(observations=rows,intent=intents))
        commission([other],dict(observations=dict(reversed(rows.items())),intent=intents))
        self.assertEqual(other,self.prop)
        self.assertEqual(len(self.prop["poses"]),2)

    def test_incompatible_rotation_or_conflicting_requests_fail_before_art(self):
        self.prop["rotations"]=[dict(part="pin",purpose="Turn pin")]
        with self.assertRaisesRegex(ValueError,"separate prop"):
            self.bind(self.forward)
        del self.prop["rotations"]
        with self.assertRaisesRegex(ValueError,"consistent"):
            commission([self.prop],dict(observations=dict(a=self.forward,b=dict(self.forward,state="reverse")),
                                       intent=dict(a=self.intent,b=self.intent)))

    def test_legacy_external_motion_and_distinct_slots_do_not_request_poses(self):
        for row in [None,dict(kind="static"),dict(kind="handoff"),dict(kind="rotation",slot="unit"),
                    dict(self.pair,kind="distance"),dict(self.pair,kind="displacement"),
                    dict(self.pair,kind="equal"),dict(self.pair,kind="procedure"),
                    dict(self.pair,kind="measured"),dict(self.pair,right=dict(self.open,slot="other"))]:
            with self.subTest(row=row):
                self.assertEqual(self.bind(row),self.prop)
        for placements in [{},dict(observations=dict(a=self.forward)),dict(intent=dict(a=self.intent))]:
            commission([self.prop],placements)
        self.assertNotIn("poses",self.prop)


class PoseArtwork(Workspace,unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.job=submit(self.settings,dict(title="What changed?",intent="create",nonce="d"*32))
        status(self.job,"artwork","Private test")
        self.plain=dict(slot="unit",subject="A hinged container",style="Painted",tags=["wood","metal"])
        self.request=dict(self.plain,poses=[dict(before="Empty recess",after="Square placed in recess",
                                                 evidence="A solid block fits the opening")])
        self.base=dict(name="case",visible="both",dx=0,dy=0,
                       shapes='<rect x="45" y="42" width="230" height="220" fill="#EFCA80"/>')
        self.inset=dict(name="square",visible="after",dx=0,dy=0,
                        shapes='<rect x="102" y="94" width="104" height="104" fill="#265350"/>')
        self.calls=[]

    def draw(self,cfg,role,prompt,schema,images=()):
        self.calls.append(role)
        for detail in self.request["poses"][0].values():
            self.assertIn(detail,prompt)
        if role=="illustrator":
            self.assertEqual(schema,PROP_LAYERS)
            return dict(layers=[self.base,self.inset])
        self.assertEqual(role,"art director")
        self.assertEqual(len(images),4)
        self.assertNotEqual(images[2].read_bytes(),images[3].read_bytes())
        return dict(recognisability=5,style=5,phone=5,decision="approve",feedback="Clear shape")

    def test_closed_prop_contract_and_legacy_gesture(self):
        validate_request(self.request,"prop")
        for spec,kind in [(self.request,"diagram"),(dict(self.request,poses=[]),"prop"),
                          (dict(self.request,rotations=[dict(part="pin",purpose="Spin")]),"prop"),
                          (dict(self.request,poses=[dict(self.request["poses"][0],code="bad")]),"prop")]:
            with self.subTest(spec=spec),self.assertRaises(ValueError):
                validate_request(spec,kind)
        legacy=dict(layers=[self.base,dict(self.inset,visible="both",dx=1)])
        assemble(legacy,prop=True)
        with self.assertRaisesRegex(ValueError,"shared layer"):
            assemble(legacy,prop=True,poses=self.request["poses"])

    def test_both_prompts_receive_poses_and_cache_requires_exact_identity(self):
        saved=acquire(self.settings,self.job,self.request,self.draw,kind="prop")
        self.assertEqual(self.calls,["illustrator","art director"])
        self.assertEqual(saved["poses"],self.request["poses"])
        self.assertEqual(search(self.settings,self.request,kind="prop").name,saved["id"])
        self.assertIsNone(search(self.settings,self.plain,kind="prop"))
        self.assertEqual(acquire(self.settings,self.job,self.request,self.fail,kind="prop"),saved)
        changed=deepcopy(self.request)
        changed["poses"][0]["after"]="Round plug instead"
        self.assertIsNone(search(self.settings,changed,kind="prop"))
        with self.assertRaisesRegex(ValueError,"different approved asset"):
            acquire(self.settings,self.job,changed,self.fail,kind="prop")
        archive,=reconcile_assets(self.job,[dict(changed,kind="prop")])
        self.assertEqual(read(archive/"asset/asset.json"),saved)
        self.assertEqual(acquire(self.settings,self.job,self.request,self.fail,kind="prop"),saved)

    def test_ordinary_pin_is_preserved_but_does_not_supply_a_pose_request(self):
        old=dict(self.plain,kind="prop",version=1,enabled=True,hash="old",fallback=False,
                 review=dict(decision="approve",style=5,recognisability=5,phone=5))
        for folder in [self.job/"assets/unit",self.settings.data/"library/old"]:
            folder.mkdir(parents=True)
            write(folder/"asset.json",old)
        self.assertEqual(search(self.settings,self.plain,kind="prop").name,"old")
        self.assertIsNone(search(self.settings,self.request,kind="prop"))
        archive,=reconcile_assets(self.job,[dict(self.request,kind="prop")])
        self.assertEqual(read(archive/"asset/asset.json"),old)
        self.assertEqual(read(self.settings.data/"library/old/asset.json"),old)

    def test_detached_or_tiny_state_cannot_hide_behind_a_moving_body(self):
        # A large shared-layer shift would otherwise satisfy the old pixel test.
        self.base["dx"]=9
        bad=[dict(self.inset,shapes='<rect x="310" y="132" width="48" height="48" fill="#265350"/>'),
             dict(self.inset,shapes='<rect x="120" y="130" width="4" height="4" fill="#265350"/>'),
             dict(self.inset,visible="both")]
        def flawed(*args,**kwargs):
            candidate=self.draw(*args,**kwargs)
            candidate["layers"][1]=bad.pop(0)
            return candidate
        result=acquire(self.settings,self.job,self.request,flawed,kind="prop")
        self.assertTrue(result["fallback"])
        self.assertEqual(result["poses"],self.request["poses"])
        self.assertEqual(self.calls,["illustrator"]*3)
        self.assertEqual(len(read(self.job/"asset-review-unit.json")),3)
        self.assertEqual(acquire(self.settings,self.job,self.request,self.fail,kind="prop"),result)
        self.assertFalse(list((self.settings.data/"library").glob("*/asset.json")))

    def test_unchanged_main_subject_rejected_before_review_then_redrawn(self):
        def redraw(*args,**kwargs):
            candidate=self.draw(*args,**kwargs)
            if self.calls==["illustrator"]:
                candidate["layers"][1]=dict(self.inset,shapes=self.inset["shapes"].replace('x="102"','x="292"'))
            return candidate
        saved=acquire(self.settings,self.job,self.request,redraw,kind="prop")
        self.assertFalse(saved["fallback"])
        self.assertEqual(self.calls,["illustrator","illustrator","art director"])
        self.assertIn("main subject",read(self.job/"asset-review-unit.json")[0]["feedback"])
