import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {revise} from '../repair.mjs';

test('a visual repair moves a control press, pending state and result to the same spoken word',()=>{
  const input=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
  const shot=input.scenes[2];
  shot.type='comparison';
  shot.words=Array.from({length:17},(_,i)=>({text:'word'+i,start:i===16?4.88:i*.3,end:i===16?5.1:i*.3+.2}));
  shot.diagram={type:'comparison',labels:['Committed','File reopened'],after:['Committed','Refresh pending'],
    control:'Refresh',presses:[143],cue:143,
    states:[{frame:0,rows:['Committed','File reopened'],accents:['mint','blue']},
            {frame:143,rows:['Committed','Refresh pending'],accents:['mint','yellow']}]};
  const result=revise(input,[{shot:2,pulseWords:[16],changeWord:16,
    cardStates:[{word:0,rows:['Committed','File reopened'],accents:['mint','blue']},
                {word:16,rows:['Committed','Refresh pending'],accents:['mint','yellow']}]}]);
  assert.deepEqual(result.scenes[2].diagram.presses,[146]);
  assert.equal(result.scenes[2].diagram.cue,146);
  assert.deepEqual(result.scenes[2].diagram.states.map(state=>state.frame),[0,146]);
  assert.deepEqual(input.scenes[2].diagram.presses,[143]);
});
