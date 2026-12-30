import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {presets,assertMotion,cameraAt,assertTarget,viewport,reading,stableText,movePhase} from '../motion/moves.mjs';
import {measure} from '../motion/layout.mjs';
import {objectLens,stageBounds,panelCamera,comparisonShot,comparisonTile,quotedPair,coverSlot} from '../motion/moves.mjs';

test('use approved opening artwork before a placeholder, never pull an unrelated later prop',()=>{
  const d={steps:[{source:'a',target:'b'},{source:'z',target:'c'}]};
  const art={parts:[{}]};
  assert.equal(coverSlot(d,undefined,{a:{label:'Draft'},b:art,z:art}),'b');
  assert.equal(coverSlot(d,'hero',{hero:art,a:art,b:art}),'hero');
  assert.equal(coverSlot(d,undefined,{z:art}),'a');
});

test('the wordless art fallback can show a pair of actual examples without inventing a third',()=>{
  const phrases=['North side','South side'];
  assert.deepEqual(quotedPair('“North side” and “South side”'),phrases);
  assert.deepEqual(quotedPair('"North side" aur "South side".'),phrases);
  for(const s of ['Only “North side”','“A” “B” “C”','“” “B”','“A” and “A”','“A” or “'+'a'.repeat(41)+'”']){
    assert.equal(quotedPair(s),null);
  }
});

test('a contrast never becomes a transfer or hides the other reading at full zoom',()=>{
  const row={source:'before',target:'after',change:'contrast'};
  assert(comparisonShot(row,'auto'));
  assert(!comparisonShot({...row,change:'inspect'},'auto'));
  assert(!comparisonShot({...row,target:'before'},'balance'));
  assert(comparisonShot({...row,target:'before'},'compare'));
  for(const actor of [true,false])for(const target of [-1,0,1]){
    for(let i=0;i<=30;i++){
      const [left,right]=[0,1].map(k=>comparisonTile(actor,k,{phase:i/30,target}));
      assert(left.x+left.width<right.x);
      for(const pos of [left,right]){
        assert(pos.y>90&&pos.y+pos.width*336/410<pos.label);
        assert(pos.label+58<pos.reading&&pos.reading+65<(actor?542:800));
        assert(pos.mid-210>0&&pos.mid+210<940);
      }
    }
  }
});

test('a diagram close-up preserves both ends of every row, including the far unit',()=>{
  for(const kind of ['trace','classifier','decoder'])for(const target of ['reading','subject','evidence']){
    for(const preset of ['focus_zoom','map_dive','push_in']){
      const s={layout:'focus',diagram:{kind},characters:[{}],duration:161,
        move:{...presets[preset],start:23,preset,target}};
      for(let f=0;f<s.duration;f++){
        const a=panelCamera(s,f);
        assert(a.x>=0&&a.x+1080*a.scale<=1080);
        assert(a.y+200*a.scale>=200&&a.y+1600*a.scale<=1600);
        if(a.landed)assert.equal(a.scale,1);
      }
      assert.equal(panelCamera({...s,preview:'hook'},60),null);
      assert.equal(panelCamera({...s,diagram:{kind:'story'}},60),null);
    }
  }
});

test('an object focus keeps the artwork and label inside the presentation board',()=>{
  for(const [layout,actor] of [['probe',true],['detail',false],['handoff',false],['lesson',true],['bench',true]]){
    for(const preset of ['focus_zoom','map_dive','push_in'])for(const target of ['source','destination','evidence']){
      const scene={layout,characters:actor?[{}]:[],duration:218,diagram:{kind:'story'},
        move:{...presets[preset],start:21,preset,target}};
      for(let frame=0;frame<scene.duration;frame++){
        const lens=objectLens(scene,frame);
        for(const i of [0,1]){
          const {x,y,width}=stageBounds(layout,actor,i,lens);
          assert(x>=0&&x+width<=940&&y>=80&&y+width*336/410+70<=(actor?611:843));
        }
      }
    }
  }
});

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
