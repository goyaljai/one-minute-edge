import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {codeClock,usableCode,codeSpec} from '../motion/code.mjs';
const code={language:'pseudocode',lines:['task = "summarize"','family = choose(task)','...'],
  resultLabel:'Selected family',result:['Small language model'],cue:'result',claimIds:['source'],illustrative:true};
const scene={line:'Check the result now',duration:150,code,
  events:[{offset:0},{offset:40},{offset:80}],captions:[{start:0,words:['Check','the']},{start:60,words:['result','now']}]};

test('normal scenes and unsupported snippets retain normal visuals',()=>{
  for(const code of [undefined,null,{}, {...scene.code,language:'kotlin'}, {...scene.code,lines:['x'.repeat(33),'...']}])
    assert.equal(usableCode({...scene,code}),false);
  assert.equal(usableCode(scene),true);
  assert.equal(codeSpec.safeParse({...code,execute:true}).success,false);
});
test('code and result use deterministic phrase cues with a protected reading hold',()=>{
  assert.deepEqual(codeClock(scene,0),{reveal:60,progress:0,shown:1,active:0});
  assert.equal(codeClock(scene,65).progress,.5);
  assert.equal(codeClock(scene,90).shown,3);
  assert.equal(codeClock(scene,90).active,1);
  assert.equal(codeClock(scene,149).progress,1);
  for(let frame=0;frame<150;frame++)assert.deepEqual(codeClock(scene,frame),codeClock(scene,frame));
  assert.equal(codeClock({...scene,code:{...code,cue:'now'},captions:[{start:0,words:['Check','the','result']},{start:145,words:['now']}]},149).reveal,145);
});
