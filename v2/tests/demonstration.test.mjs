import test from 'node:test';
import assert from 'node:assert/strict';
import {positions,displaySteps,projectedAngle,flatten,levels,peak,loadAt,base,normalizedCurve} from '../motion/demonstration.mjs';
import {collides} from '../motion/layout.mjs';

const s={duration:236,events:['setup','act','result','hold'].map((action,i)=>({action,offset:i*55}))};
const visible=angle=>{
  const r=projectedAngle(angle)*Math.PI/180;
  return Math.atan2(Math.sin(r)*flatten,Math.cos(r))*180/Math.PI;
};
const delta=(n,prior)=>((n-prior+540)%360)-180;
test('30 fps rotation stays ordered with mirrored inputs, camera motion cannot change local signs',()=>{
  for(const direction of ['left','right']){
    for(const view of ['common','saturation','feedback','demand','distribute','error','contrast','headroom']){
      const per=positions(s,{direction:view==='common'?'none':direction,view},24);
      for(let i=1;i<per.length;i++){
        const q=per[i],p=per[i-1];
        const local=q.turns.map((v,j)=>delta(visible(v),visible(p.turns[j]))*([0,3].includes(j)?1:-1));
        for(const [j,step] of local.entries()){
          assert.ok(step>=9.999&&step<35);
          assert.ok(Math.abs(step-displaySteps(q.left,q.right)[j%2])<.0001);
        }
        const gap=local[0]-local[1];
        if(q.left===q.right)assert.ok(Math.abs(gap)<.0001);
        else assert.ok(gap*Math.sign(q.left-q.right)>9.99);
        if(q.bank)assert.ok((q.left-q.right)*q.bank>=0);
      }
    }
  }
});
test('storage peak, temporary release, late sample and threshold use identical units',()=>{
  assert.ok(base<levels.budget&&peak>levels.budget);
  assert.equal(loadAt(.50),peak);
  assert.equal(loadAt(.98),base);
  assert.equal(Math.max(...normalizedCurve(1).map(([x,y])=>y)),peak);
});
test('an outgoing glyph and presenter must be disjoint even if they are fading',()=>{
  const b={top:1000,bottom:1330,left:70,right:390};
  assert.ok(collides(b,{...b,right:75,left:7,opacity:.01}));
  assert.ok(!collides(b,{...b,top:1331,bottom:1342}));
});
