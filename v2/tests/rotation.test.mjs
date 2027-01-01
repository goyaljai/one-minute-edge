import assert from 'node:assert/strict';
import test from 'node:test';
import {checkLayers,checkRotation,rotationAt,rotationGeometry} from '../motion/rotation.mjs';

const fixed={name:'base',visible:'both',anchor:null,dx:10,dy:-8};
const child={name:'near',visible:'both',anchor:{parent:'base',x:87,y:135},dx:0,dy:0};
const second={...child,name:'far',anchor:{...child.anchor,x:288}};
const row={source:'model',target:'model'};
const scene={move:{preset:'build'},duration:142,events:['setup','act','result','hold']
  .map((action,i)=>({action,offset:[0,36,90,120][i]}))};
const track={part:'near',purpose:'Indicate the new position',direction:'cw',mode:'turn',
  degrees:90,start:'act',end:'result',after:'hold'};
const spin={...track,part:'far',direction:'ccw',mode:'spin',degrees:360,start:'setup',after:'continue'};
const binding={kind:'rotation',slot:'model',tilt:20,tracks:[track,spin]};
const valid=checkLayers([fixed,child,second]);

test('local directions, body translation, end holds and continuing spins are frame-addressable',()=>{
  checkRotation(scene,row,'detail',binding,valid);
  const at=f=>rotationAt(scene,binding,f,fixed);
  const poses=Array.from({length:scene.duration},(_,f)=>at(f));
  for(const frame of [141,70,91,0,36,136,90,63,77,63])assert.deepEqual(at(frame),poses[frame]);
  assert.equal(at(27).angles.get('near'),0);
  const {angles,body,x,y}=at(63);
  assert.equal(angles.get('near'),45);
  assert.ok(Math.abs(angles.get('far')+252)<1e-9);
  assert.deepEqual([body,x,y],[10,5,-4]);
  assert.equal(at(90).angles.get('far'),-360);
  assert.deepEqual(at(135),{angles:new Map([['near',90],['far',-540]]),body:20,x:10,y:-8});
  const one={...binding,tracks:[{...spin,after:'hold',end:'hold'}]};
  checkRotation(scene,row,'auto',one,valid);
  assert.equal(rotationAt(scene,one,132,fixed).angles.get('far'),-360);
  assert.equal(rotationAt(scene,one,63,fixed).angles.has('near'),false);
});

test('pivots are unique and attached to an earlier, visible, coherent base',()=>{
  for(const parts of [[fixed,child,child],[child,fixed],[fixed,child,{...second,dx:2}],
      [fixed,child,{...fixed,name:'other',dy:1}],
      [fixed,{...child,visible:'after'}],[fixed,{...child,anchor:{...child.anchor,parent:'absent'}}],
      [fixed,{...child,anchor:{...child.anchor,x:410}}],[fixed,{...child,anchor:{...child.anchor,y:0.25}}],
      [fixed,{...child,anchor:{...child.anchor,transform:'rotate'}}]])
    assert.throws(()=>checkLayers(parts));
});

test('unsafe speed, missing layers and malformed scene instructions fail before rendering',()=>{
  const check=(change,overrides={})=>checkRotation(scene,row,'auto',
    {...binding,tracks:[{...track,...change}],...overrides},valid);
  check({degrees:360}); // 1.5 * 360 / 54 = 10 degrees/frame at peak.
  for(const change of [{part:'missing'},{degrees:0},{degrees:361},{degrees:NaN},{direction:'left'},
      {after:'continue'},{start:'result'},{mode:'wiggle'},{evaluate:'script'}])assert.throws(()=>check(change));
  for(const change of [{tracks:[track,track]},{tilt:21},{slot:'other'}])assert.throws(()=>check({},change));
  assert.throws(()=>checkRotation(scene,row,'compare',binding,valid));
  const faster={...scene,events:scene.events.map(e=>e.action==='result'?{...e,offset:89}:e)};
  assert.throws(()=>checkRotation(faster,row,'detail',{...binding,tracks:[{...track,degrees:360}]},valid));
});

test('the entire tilted artboard clears labels and stage edges throughout the interval',()=>{
  for(const h of [611,843])for(let tilt=-20;tilt<=20;tilt++){
    const {cy,scale}=rotationGeometry(h,tilt);
    for(let frame=0;frame<scene.duration;frame++){
      const {x,y,body}=rotationAt(scene,{...binding,tilt},frame,fixed);
      const a=body*Math.PI/180;
      for(const u of [-205,205])for(const v of [-168,168]){
        const X=470+scale*(x+u*Math.cos(a)-v*Math.sin(a));
        const Y=cy+scale*(y+u*Math.sin(a)+v*Math.cos(a));
        assert.ok(X>0&&X<940&&Y>0&&Y<h-103);
      }
    }
  }
});

import {reviewFrameBudget} from '../motion/rotation.mjs';
test('independently timed rotations fit the review budget for mixed films',()=>{
  const scenes=Array.from({length:6},(_,id)=>({id}));
  const group={kind:'rotation',tracks:[
    {start:'setup',end:'result'},{start:'act',end:'hold'},{start:'setup',end:'hold'}]};
  assert.equal(reviewFrameBudget(scenes,{}),54);
  assert.equal(reviewFrameBudget(scenes,{observations:{1:group,2:group}}),74);
});

import {entranceFrames} from '../motion/rotation.mjs';
test('long articulated covers have room to settle without changing shorter or archived artwork',()=>{
  assert.equal(entranceFrames([fixed,child],104),52);
  assert.equal(entranceFrames([fixed,child],120),60);
  assert.equal(entranceFrames([fixed,child],90),16);
  assert.equal(entranceFrames([fixed],120),16);
});
