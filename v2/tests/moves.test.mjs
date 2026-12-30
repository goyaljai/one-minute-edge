import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {presets,assertMotion,cameraAt,assertTarget,viewport,reading,stableText,movePhase} from '../motion/moves.mjs';
import {measure} from '../motion/layout.mjs';

const input=JSON.parse(readFileSync('fixtures/motion-study.json'));
const sequence=input.beats.map((s,i)=>({...s,duration:s.frames,line:s.groups.join(' '),characters:i===2?[{}]:[],
  preview:i===0?'hook':null,move:{...presets[s.move.preset],...s.move}}));

test('every camera move keeps its whole target inside the measured viewport',()=>{
  for(const name of ['focus_zoom','map_dive','push_in']){
    for(const s of sequence){
      const m={...s,move:{...s.move,...presets[name],start:0,preset:name}};
      assertMotion(m);
      for(let frame=0;frame<m.duration;frame++)assertTarget(cameraAt(m,frame).bounds,viewport(m));
      if(name==='focus_zoom')assert.equal(cameraAt(m,m.duration-1).scale,1);
      if(name==='map_dive'){
        assert(!cameraAt(m,29).landed);
        assert(cameraAt(m,30).landed);
      }
    }
  }
  const view=viewport(sequence[0]);
  for(const edge of ['left','right','top','bottom']){
    assert.throws(()=>assertTarget({...view,[edge]:view[edge]+(['top','left'].includes(edge)?-1:1)},view),/leaves frame/);
  }
});

test('text size is invariant under camera moves even in a scaled preview',()=>{
  for(const scale of [.25,.5,1]){
    const box={width:390*scale,height:110*scale,logicalWidth:390,logicalHeight:110};
    stableText(box,scale);
    assert.throws(()=>stableText({...box,width:box.width*1.8},scale),/changed text size/);
    assert.throws(()=>stableText({...box,height:box.height*1.25},scale),/changed text size/);
  }
});

test('motion contract refuses back to back zooms, fake quotes and timing overrun',()=>{
  sequence.forEach((s,i)=>assertMotion(s,sequence[i-1]));
  const s=sequence[0];
  assert.throws(()=>assertMotion(s,s),/Adjacent/);
  assert.throws(()=>assertMotion({...s,move:{...s.move,cue:'unrelated'}}),/purpose/);
  assert.throws(()=>assertMotion({...s,move:{...s.move,zoom:2}}),/scale/);
  assert.throws(()=>assertMotion({...s,move:{...s.move,start:100}}),/timing/);
  assert.equal(sequence.reduce((n,s)=>n+s.duration,0),360);
  assert.equal(Object.keys(presets).length,10);
});

test('reading and gauge share one eased clock through the final hold',()=>{
  const s=sequence.at(-1);
  for(const layout of ['focus','scan','ruler'])assertMotion({...s,layout});
  assert.throws(()=>assertMotion({...s,layout:'teaser'}),/measured chart/);
  let last=0;
  for(let t=0;t<s.duration;t++){
    const p=movePhase(s,t),r=reading(1000/120,812,p);
    assert(Math.abs(r.number/(1000/120)-r.width/812)<1e-8);
    assert(last<=p);
    last=p;
  }
  assert.equal(last,1);
});
