import {strict as assert} from 'node:assert';
import {execFileSync} from 'node:child_process';
import {test} from 'node:test';
import {movie, chooseFrames, encoding} from '../motion/contract.mjs';
import {at, interval, spacing, swipe} from '../motion/design.mjs';
import {auditBoxes} from '../motion/layout.mjs';
import {exampleChoice} from '../motion/metrics.mjs';

test('completion follows each row of named options, never the remainder',()=>{
  const d={continuations:[[' opens',' moves'],[' opens',' moves']],weights:[[20,4,76],[0,14,86]]};
  assert.deepEqual(exampleChoice(d,0),{index:0,token:'opens'});
  assert.deepEqual(exampleChoice(d,1),{index:1,token:'moves'});
  d.weights[0]=[5,5,90];
  assert.equal(exampleChoice(d,0).index,0);
});

const sample = JSON.parse(execFileSync('.venv/bin/python',['-B','-c',[
  'import json',
  'from fixtures import pilot,read,ROOT',
  'from timeline import compile_movie',
  'topic,script=pilot()',
  'script.update(read(ROOT/"fixtures/sample-direction.json"))',
  'print(json.dumps(compile_movie(topic,script,0,2.3,"")))'
].join('\n')]));

test('renderer accepts the compiler output, previews follow the cues',()=>{
  const plan=movie.parse(sample);
  const picks=chooseFrames(plan);
  assert.deepEqual(picks.map(p=>p.role),['hook','diagnosis','result']);
  assert.equal(picks[0].frame,15);
  for(const p of picks.slice(1)){
    const s=plan.scenes.find(s=>s.id===p.scene);
    assert(p.frame>=s.start+at(s,p.role==='result'?'compare':'late'));
    assert(p.frame<s.start+s.duration);
  }
  assert(spacing.top>=200 && spacing.caption+80<=1600);
  assert.equal(plan.scenes.at(-1).duration,150);
});

test('bad event order, time gaps, unapproved fields and caption drift are rejected',()=>{
  for(const mutate of [
    m=>m.frames++,
    m=>m.scenes[1].start++,
    m=>m.scenes[2].events[1].offset=91,
    m=>m.scenes[0].events.reverse(),
    m=>m.scenes[0].captions[0].highlight=8,
    m=>m.scenes[0].captions[0].words[0]='changed',
    m=>m.scenes[1].preview='result',
    m=>m.scenes[0].executable='unknown',
  ]){
    const bad=structuredClone(sample);
    mutate(bad);
    assert.equal(movie.safeParse(bad).success,false);
  }
});

test('timings use the selected rate, never a fixed frame budget',()=>{
  assert.equal(interval(60).toFixed(1),'16.7');
  assert.equal(interval(120).toFixed(1),'8.3');
  assert.equal(interval(90).toFixed(1),'11.1');
  assert.equal(interval(144).toFixed(1),'6.9');
});

test('silent single-worker encoding settings',()=>{
  assert.equal(encoding.codec,'h264');
  assert.equal(encoding.pixelFormat,'yuv420p');
  assert.equal(encoding.colorSpace,'bt709');
  assert(encoding.muted && !encoding.enforceAudioTrack);
  assert.equal(encoding.concurrency,1);
});

test('swipe stalls while the fingertip travels and then catches up',()=>{
  const s=sample.scenes.find(s=>s.layout==='split');
  const start=at(s,'swipe');
  const stall=at(s,'stall');
  const slow=swipe(stall+19,start,stall,false);
  const fast=swipe(stall+19,start,Infinity,false);
  assert.equal(slow.target,fast.target);
  assert(fast.distance-slow.distance>50);
  assert.equal(swipe(stall+40,start,stall,false).distance,swipe(stall+40,start,Infinity,false).distance);
});

test('layout rejects overlap and reserved phone insets',()=>{
  const a={name:'diagram',left:20,right:400,top:200,bottom:600};
  const b={name:'presenter',left:400,right:1000,top:200,bottom:1600};
  assert.deepEqual(auditBoxes([a,b]),[]);
  assert.equal(auditBoxes([a,{...b,left:350}]).length,1);
  assert.equal(auditBoxes([{...a,top:199},{...b,bottom:1601}]).length,2);
});
