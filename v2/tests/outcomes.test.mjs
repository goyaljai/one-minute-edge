import assert from 'node:assert/strict';
import test from 'node:test';
import {carriedPhases,panelAt,poseAt} from '../motion/outcomes.mjs';
import {comparisonTile} from '../motion/moves.mjs';

test('each bound side can show either pose or change in either direction',()=>{
  for(const i of [0,1])for(const [state,values] of Object.entries({
    before:[0,0,0],after:[1,1,1],change:[0,.25,1],reverse:[1,.75,0]})){
    const b={kind:'state',[i?'right':'left']:{state}};
    assert.deepEqual([0,.25,1].map(t=>panelAt(b,i,t,comparisonTile(false,i,null)).phase),values);
  }
  assert.throws(()=>poseAt('unknown',0));
});

test('a reused prop keeps its last explicit pose across static and handoff scenes',()=>{
  const scenes=['a','b','c','d','e'].map(id=>({id}));
  const observations={a:{kind:'subject',slot:'controller',state:'change'},
    b:{kind:'subject',slot:'drone',state:'reverse'},c:{kind:'static'},
    d:{kind:'handoff'},e:{kind:'subject',slot:'controller',state:'before'}};
  assert.deepEqual(carriedPhases(scenes,0,observations),{});
  assert.deepEqual(carriedPhases(scenes,3,observations),{controller:1,drone:0});
  assert.deepEqual(carriedPhases(scenes,5,observations),{controller:0,drone:0});
});

test('either distance panel can remain fixed while the other moves against the same mark',()=>{
  for(const actor of [true,false])for(const nearer of ['left','right']){
    const b={kind:'displacement',nearer,left:{state:'before'},right:{state:'before'}};
    for(const i of [0,1]){
      const tile=comparisonTile(actor,i,null);
      const [a,m,z]=[0,.5,1].map(t=>panelAt(b,i,t,tile));
      assert.equal(a.origin,z.origin);
      assert.equal(a.x===z.x,nearer===(i?'right':'left'));
      assert.equal(m.x,(a.x+z.x)/2);
      assert.ok(a.origin>tile.mid-210 && z.x+z.width<tile.mid+210);
    }
  }
});

test('numeric observations use one zero based scale regardless of order',()=>{
  const b={kind:'measured',left:{state:'after',reading:'8 ms'},right:{state:'before',reading:'2 ms'}};
  const values=()=>[0,1].map(i=>panelAt(b,i,1,comparisonTile(true,i,null)).fraction);
  assert.deepEqual(values(),[1,.25]);
  [b.left,b.right]=[b.right,b.left];
  assert.deepEqual(values(),[.25,1]);
});

test('an established distance never resets to equal during a caption or swap',()=>{
  for(const nearer of ['left','right']){
    const b={kind:'distance',nearer,left:{state:'before'},right:{state:'before'}};
    for(const t of [0,.25,.5,1]){
      const [a,z]=[0,1].map(i=>panelAt(b,i,t,comparisonTile(true,i,null)).gap);
      assert.equal(a<z,nearer==='left');
      assert.equal(Math.abs(a-z),130);
    }
  }
});
