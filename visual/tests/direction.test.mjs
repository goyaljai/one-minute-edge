import {test} from 'node:test';
import assert from 'node:assert/strict';
import {sceneDirection,stageAt,presenterAt,directV2,canStageProcess,v2Tokens} from '../direction.mjs';
import {plan,MAX_EPISODE_FRAMES} from '../plan.mjs';

const scene={type:'explanation',frames:110,environment:'lab',reason:'Show the change',
  camera:'push',title:'A request and result',character:{id:'bit',position:'left',gesture:'Talk',cue:0},
  words:[{text:'Check',start:0,end:3.6}],diagram:{type:'comparison',labels:['Pending','Pending'],
    after:['Pending','Received'],presses:[32],cue:90}};
const film={version:1,width:1080,height:1920,fps:30,mascot:'blender',scenes:[scene],layers:{lighting:true,parallax:true,captions:true}};

test('v2 keeps recorded action and result boundaries exact',()=>{
  assert.equal(stageAt(scene,31),'setup');assert.equal(stageAt(scene,32),'action');
  assert.equal(stageAt(scene,89),'action');assert.equal(stageAt(scene,90),'result');
  assert.equal(stageAt(scene,100),'hold');
  assert.equal(sceneDirection(scene).hold,20);
});
test('reading holds use existing pause support and never accumulate on retry',()=>{
  const original=structuredClone(film);
  const directed=directV2({...film,productionVersion:2});
  assert.equal(directed.scenes[0].frames,122);
  assert.equal(directed.scenes[0].pauseAfterFrames,12);
  assert.deepEqual(directed.scenes[0].words,scene.words);
  assert.deepEqual(directed.scenes[0].diagram,scene.diagram);
  assert.deepEqual(directV2(directed),directed);
  assert.deepEqual(film,original);assert.deepEqual(directV2(film),film);
  assert.equal(plan.parse(directed).productionVersion,2);
});
test('no word timings or result states are fabricated',()=>{
  const plain={...scene,diagram:{type:'comparison',labels:['A','B']}};
  assert.equal(sceneDirection(plain).result,null);
  assert.equal(stageAt(plain,90),'setup');
  assert.equal(directV2({...film,productionVersion:2,scenes:[plain]}).scenes[0].frames,110);
});
test('natural reading may reach 75 seconds without letting visual holds overflow',()=>{
  const long={...scene,frames:MAX_EPISODE_FRAMES,diagram:{...scene.diagram,cue:MAX_EPISODE_FRAMES-2}};
  assert.equal(directV2({...film,productionVersion:2,scenes:[long]}).scenes[0].frames,MAX_EPISODE_FRAMES);
  assert.equal(plan.parse({...film,scenes:[long]}).scenes[0].frames,MAX_EPISODE_FRAMES);
  assert.throws(()=>plan.parse({...film,scenes:[{...long,frames:MAX_EPISODE_FRAMES+1}]}));
});
test('pointer anticipates an actual cue and mirrors toward the diagram',()=>{
  assert.equal(presenterAt(scene,19,true).gesture,'Talk');
  assert.equal(presenterAt(scene,20,true).gesture,'PointUp');
  assert.equal(presenterAt({...scene,character:{...scene.character,position:'right'}},32,true).gesture,'PointUpLeft');
  assert.equal(presenterAt(scene,90,false).gesture,'Idle');
  assert.equal(presenterAt(scene,100,false).frame,presenterAt(scene,109,false).frame);
});
test('new process presentation excludes questions, backward traces and replacements',()=>{
  const d={type:'flow',connected:true,steps:[{label:'Input',frame:10},{label:'Output',frame:70}]};
  assert.ok(canStageProcess(d));
  assert.ok(!canStageProcess({...d,connected:undefined}));
  for(const changes of [{branch:true},{purpose:'worksheet'},{surface:'console'},
    {steps:[d.steps[0],{label:'Source ←',frame:70}]},
    {steps:[d.steps[0],{label:'Done',frame:70,replacePrevious:true}]}])
    assert.ok(!canStageProcess({...d,...changes}));
});
test('caption band clears the demonstration and portrait presenter',()=>{
  const captionTop=v2Tokens.captionCenter*1920-130;
  assert.ok(captionTop>v2Tokens.diagramTop+v2Tokens.diagramHeight);
  assert.ok(v2Tokens.captionCenter*1920+130<1400);
});
