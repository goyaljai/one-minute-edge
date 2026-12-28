import {test} from 'node:test';
import {selectedMascot} from '../mascot-policy.mjs';
import {strict as assert} from 'node:assert';
import {bit3dFrame,bitGuideCue} from '../blender/timeline.mjs';
import {bitGround} from '../backdrop-ground.mjs';
import {backdrops,directBlenderPresenter} from '../plan.mjs';

test('one-shot 3D gestures return to a moving neutral pose',()=>{
  assert.deepEqual(bit3dFrame('Greet',59),{action:'Greet',index:59,flip:false});
  assert.deepEqual(bit3dFrame('Greet',60),{action:'Idle',index:0,flip:false});
  assert.deepEqual(bit3dFrame('Greet',60,true),{action:'Talk',index:0,flip:false});
  assert.deepEqual(bit3dFrame('Greet',90),{action:'Idle',index:30,flip:false});
  assert.deepEqual(bit3dFrame('Celebrate',60),{action:'Idle',index:0,flip:false});
  assert.deepEqual(bit3dFrame('PointLeft',48),{action:'Idle',index:48,flip:true});
  assert.deepEqual(bit3dFrame('PointUpLeft',20),{action:'PointUp',index:20,flip:true});
  assert.deepEqual(bit3dFrame('PointUp',48),{action:'Idle',index:48,flip:false});
  assert.deepEqual(bit3dFrame('Talk',61),{action:'Talk',index:1,flip:false});
});

test('a 3D diagram guide points at an actual reveal with room to hold the pose',()=>{
  const guide={guide:true};
  assert.equal(bitGuideCue(guide,{steps:[{frame:19},{frame:77},{frame:115}]},163),77);
  assert.equal(bitGuideCue(guide,{steps:[{frame:70},{frame:103},{frame:147}]},157),103);
  assert.equal(bitGuideCue({guide:false},{steps:[{frame:20},{frame:60}]},90),null);
  assert.equal(bitGuideCue(guide,{type:'comparison',beforeCue:26,cue:73,finalCue:116},145),73);
  assert.equal(bitGuideCue(guide,{type:'comparison',cue:63,finalCue:86},130),63);
  assert.equal(bitGuideCue(guide,{type:'comparison',states:[{frame:10},{frame:52},{frame:105}]},133),52);
  assert.equal(bitGuideCue(guide,{type:'comparison',steps:[],cue:47},100),47);
  assert.equal(bitGuideCue(guide,{type:'comparison',cue:85},100),null);
});

test('3D rollout applies to new plans and preserves recorded mascot choices',()=>{
  assert.equal(selectedMascot({mascot:'blender'},{run_id:'next'},false),'blender');
  assert.equal(selectedMascot({mascot:'blender'},{run_id:'next'},true),undefined);
  assert.equal(selectedMascot({mascot:'blender'},{run_id:'next',refresh_mascot:'next'},true),'blender');
  assert.equal(selectedMascot({mascot:'rive',refreshMascot:'blender'},
    {run_id:'revision',refresh_mascot:'revision'},true),'blender');
  assert.equal(selectedMascot({mascot:'rive',mascotPilot:'pilot',pilotMascot:'blender'},
    {run_id:'pilot'},false),'blender');
  assert.equal(selectedMascot({mascot:'blender',rivePilot:'legacy'},
    {run_id:'legacy'},false),'rive');
  assert.equal(selectedMascot({mascot:'other'},{run_id:'next'},false),undefined);
});

test('every registered portrait backdrop has a 3D contact line',()=>{
  assert.deepEqual(Object.keys(bitGround).sort(),Object.keys(backdrops).sort());
  for(const ground of Object.values(bitGround))assert.ok(ground>1400&&ground<1800);
});

test('a tabletop presenter does not point laterally at a diagram above it',()=>{
  const source={version:1,width:1080,height:1920,fps:30,mascot:'blender',layers:{lighting:true,parallax:true,captions:true},
    scenes:[{type:'explanation',frames:90,environment:'lab',reason:'Technical diagram',camera:'locked',title:'A rule',
      character:{id:'bit',position:'left',gesture:'PointRight',cue:20},diagram:{type:'comparison',labels:['Input','Output']},words:[]}]};
  const result=directBlenderPresenter(source);
  assert.equal(result.scenes[0].character.gesture,'Talk');
  assert.equal(result.scenes[0].character.cue,0);
  assert.equal(source.scenes[0].character.gesture,'PointRight');
  assert.equal(directBlenderPresenter({...source,mascot:'rive'}).scenes[0].character.gesture,'PointRight');
  const flight=structuredClone(source);
  flight.scenes[0].diagram={type:'rotors',labels:['Before','After'],flight:'assembly',afterFlight:'spin',cue:20};
  flight.scenes[0].character.gesture='Talk';
  assert.equal(directBlenderPresenter(flight).scenes[0].character.guide,true);
});
