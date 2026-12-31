import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {stage} from '../motion/presenter.mjs';
import {handoffEnd,entranceSamples,presets} from '../motion/moves.mjs';
import {auditBoxes} from '../motion/layout.mjs';
import {swipe} from '../motion/design.mjs';
import {measureCounts,cases} from '../motion/metrics.mjs';
import {movie} from '../motion/contract.mjs';
import faces from '../art/face.json' with {type:'json'};
import {layerOpacity,plateAt,withinFrame} from '../motion/kinetics.mjs';

test('a state change preserves the common object and matches both review poses',()=>{
  for(const p of [-.1,0,.1,.25,.35,.5,.7,.75,1,1.05]){
    const a=layerOpacity({visible:'before'},p),b=layerOpacity({visible:'after'},p);
    assert.equal(a+b,1);
    assert.equal(layerOpacity({},p),1);
    assert.equal(layerOpacity({visible:'both'},p),1);
    if(p<=.25)assert.equal(a,1);
    if(p>=.75)assert.equal(b,1);
    if(p===.5)assert.equal(a,.5);
  }
  assert.throws(()=>layerOpacity({visible:'maybe'},0));
});

test('review and playback can hold a gesture and return to neutral',()=>{
  const keys=[[0,0],[31,46],[74,46],[100,100]].map(([at,plate],i)=>({at,plate,x:0,y:0,angle:i===1?-5:0,scale:100}));
  assert(withinFrame(keys));
  const legacy=keys.map(({plate,...v})=>v);
  assert(withinFrame(legacy));
  for(let i=0;i<60;i++){
    assert.equal(plateAt(legacy,i/59,48),Math.round(i/59*47));
    if(i>=19&&i<=43)assert.equal(plateAt(keys,i/59,48),22);
  }
  assert.equal(plateAt(keys,1,48),47);
  keys[2].plate=102;
  assert(!withinFrame(keys));
});

test('mouth follows the visor on every plate, including the mirrored performance',()=>{
  for(const [clip,n] of Object.entries({idle:60,'directed-pointup':48,celebrate:60})){
    assert.equal(faces[clip].length,n);
    for(const [i,[x,y,angle]] of faces[clip].entries()){
      assert(Math.abs(x-226)<5 && Math.abs((480-x)-254)<5);
      assert(y>=190 && y<=215 && Math.abs(angle)<7);
      if(i)assert(Math.hypot(x-faces[clip][i-1][0],y-faces[clip][i-1][1])<4);
    }
  }
  assert(faces.celebrate[17][1]<faces.idle[17][1]-10);
  assert(faces['directed-pointup'][18][2]<-3);
});

test('freeze the missed frame until the comparison ends',()=>{
  for(let time=130;time<180;time++){
    const base=swipe(time,50,Infinity,false,102);
    const lag=swipe(time,50,102,false,102);
    assert.equal(lag.distance,56);
    assert(base.distance-lag.distance>400);
    assert.equal(base.target,lag.target);
  }
});

test('fraud grid counts every case once and preserves labels',()=>{
  const {baseline,trial}=JSON.parse(readFileSync('fixtures/classification.json')).diagram;
  const one=cases(baseline),two=cases(trial);
  assert.equal(new Set(one.map(c=>c.row+','+c.col)).size,100);
  assert.deepEqual(one.map(p=>p.positive),two.map(p=>p.positive));
  assert.equal(two.filter(p=>p.positive&&p.alert).length,4);
  assert.equal(two.filter(p=>!p.positive&&p.alert).length,1);
  assert.equal(measureCounts(baseline).precision,'Undefined');
  assert.equal(measureCounts(trial).accuracy,'98%');
});

test('point on the first visual change that reveals the cause',()=>{
  const scene={start:187,layout:'attention',events:[{action:'mix',offset:86}]};
  const actor={id:'bit',position:'right',action:'point'};
  const moment=stage(scene,actor,92);
  assert.equal(moment.clip,'directed-pointup');
  assert.equal(moment.flip,true);
  assert(moment.top+moment.size<1420);
  assert.equal(stage(scene,actor,144).clip,'idle');
});

test('the outgoing stage and an arriving presenter never share a frame',()=>{
  const actor={id:'bit',position:'left',action:'point'};
  for(const preset of ['overlay','crossfade','wipe','morph']){
    const scene={start:120,layout:'compare',duration:180,diagram:{kind:'story'},
      characters:[actor],events:[{action:'result',offset:90}],
      move:{preset,start:0,...presets[preset]}};
    const first=handoffEnd(scene);
    assert.equal(first,presets[preset].duration);
    const samples=entranceSamples(scene);
    assert(samples.includes(scene.start+first-1)&&samples.includes(scene.start+first));
    for(let f=0;f<first;f++)assert.equal(stage(scene,actor,f,first).arrival,0);
    const entry=stage(scene,actor,first,first);
    assert(entry.arrival>0&&entry.arrival<1);
    assert.equal(stage(scene,actor,first+12,first).arrival,1);
    assert.equal(stage(scene,actor,90,first).cue,stage(scene,actor,90).cue);
    assert.equal(handoffEnd(scene,{kind:'capacity'}),0);
    assert.equal(handoffEnd({...scene,start:0}),0);
    assert.equal(handoffEnd({...scene,move:{...scene.move,preset:'build'}}),0);
    if(preset==='morph')assert.equal(handoffEnd({...scene,layout:'scope'}),0);
  }
});

test('a measured presenter conflict can reflow without removing text or changing the cue',()=>{
  for(const position of ['left','right']){
    const actor={id:'engineer',position,action:'point'};
    const scene={start:90,layout:'end',duration:150,events:[{action:'invite',offset:48}]};
    const label={name:'label',left:100,right:970,top:1020,bottom:1080};
    for(const compact of [false,true]){
      const s=stage(scene,actor,48,0,compact);
      const conflicts=[];
      const actorBox={name:'presenter',left:s.left,right:s.left+s.size,top:s.top,bottom:s.top+s.size};
      assert.deepEqual(auditBoxes([label,actorBox],conflicts),[]);
      assert.equal(conflicts.length,compact?0:1);
      assert.equal(s.cue,48);
      assert.equal(s.arrival,1);
      assert.equal(actorBox.bottom,1414);
    }
  }
});
