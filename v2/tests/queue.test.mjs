import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import test from 'node:test';
import {queuePose,queueTiming} from '../motion/queue.mjs';

const shot=(gap,actor=false)=>({
  id:'sample',start:157,duration:gap+70,characters:actor?[{}]:[],
  events:['setup','act','result','hold'].map((action,i)=>({action,offset:[0,25,25+gap,47+gap][i]}))
});

test('waiting line arrives in order, has no overlaps, and never drains during the result hold',()=>{
  for(const actor of [false,true])for(let gap=18;gap<=90;gap++){
    const scene=shot(gap,actor);
    const {act,result,settles}=queueTiming(scene);
    assert(settles.length>=2 && settles.length<=4);
    assert.equal(settles.at(-1),result);
    let previous=[];
    for(let f=0;f<scene.duration;f++){
      const {items,size,gate,y}=queuePose(scene,f);
      assert(size>=120);
      assert(y-size/2>(actor?325:437) && y+size/2<(actor?580:813));
      assert.equal(items.filter(item=>item.settled).length,settles.filter(t=>f>=t).length);
      assert(items.length>=previous.length && items.length<=previous.length+1);
      if(f<=act)assert.deepEqual(items,[]);
      if(f>result)assert.deepEqual(items,previous);
      for(const [i,item] of items.entries()){
        assert(item.x-size/2>22 && item.x+size/2<=gate);
        assert(item.opacity>0 && item.opacity<=1);
        if(i)assert(items[i-1].settled && items[i-1].x-item.x>=size+15);
        if(previous[i]?.settled)assert.deepEqual(item,previous[i]);
        else if(previous[i])assert(item.x>previous[i].x);
      }
      previous=items;
    }
  }
});

test('queue preflight and encoded reviewer sample every arrival on the actual renderer clock',()=>{
  const scenes=Array.from({length:73},(_,i)=>shot(i+18));
  const frames=JSON.parse(execFileSync('.venv/bin/python',['-B','-c',
    'import sys,json; from evidence import events; print(json.dumps([events(s,{"views":{"sample":"queue"}}) for s in json.loads(sys.argv[1])]))'
  ,JSON.stringify(scenes)]));
  for(const [i,s] of scenes.entries()){
    const {act,settles}=queueTiming(s);
    assert(frames[i].length<=9);
    for(const tick of [0,act-1,...settles,s.events.at(-1).offset,s.duration-1]){
      assert(frames[i].includes(tick+s.start));
    }
  }
});

test('unsupported clocks fail before a partial arrival or expired result can be shown',()=>{
  assert.throws(()=>queueTiming(shot(17)),/distinct arrivals/);
  assert.throws(()=>queueTiming({...shot(32),duration:62}),/hold/);
  assert.throws(()=>queueTiming({...shot(27),events:[]}),/distinct arrivals/);
});
