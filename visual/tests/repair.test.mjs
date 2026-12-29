import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {revise} from '../repair.mjs';

test('one text source can carry a preview, process and sample result',()=>{
  const source=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
  source.width=1080;source.height=1920;
  source.scenes[0].openingPlate=true;
  delete source.scenes[0].diagram;
  const text='A saved article explains that local summaries need a ready feature before an offline request. '.repeat(6);
  const base={id:'Article A',sourceText:text,excerpt:'A saved article explains that local summaries need a ready feature before an offline request.',
    outputText:'Offline summaries work when the feature is ready.',highlight:'ready feature',minimumCharacters:401};
  const repaired=revise(source,[{shot:0,artifact:{...base,phase:'preview'}},
    {shot:1,artifact:{...base,phase:'processing',view:'source',statusStates:[{frame:12,text:'Sending input'}]}},
    {shot:2,artifact:{...base,phase:'output',view:'result',revealCue:20}}]);
  assert.equal(repaired.scenes[0].artifact.phase,'preview');
  assert.equal(repaired.scenes[2].artifact.id,'Article A');
  assert.equal(repaired.scenes[2].artifact.revealCue,20);
  assert.throws(()=>revise(source,[{shot:2,artifact:{...base,phase:'output',revealCue:999}}]));
  assert.throws(()=>revise(source,[{shot:2,artifact:{...base,phase:'output',view:'compare',compareCue:999}}]));
  assert.throws(()=>revise(source,[{shot:1,artifact:{...base,phase:'processing',statusStates:[
    {frame:20,text:'Processing'},{frame:10,text:'Sending'}]}}]));
  assert.throws(()=>revise(source,[{shot:0,artifact:{...base,phase:'preview',sourceText:'Too short'}}]));
  assert.throws(()=>revise(source,[{shot:0,artifact:{...base,phase:'preview'}},
    {shot:1,artifact:{...base,phase:'processing',sourceText:'Another '+text}}]));
});

test('a contrast poster keeps its meaning while older poster clues remain valid',()=>{
  const input=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
  input.width=1080;
  input.height=1920;
  input.scenes[0].openingPlate=true;
  input.scenes[0].posterObject='phone';
  input.scenes[0].title='Why did the bot say 30 when policy says 14?';
  const clue={before:'Policy · 14 days',after:'Bot · 30 days',kind:'contrast'};
  const contrast=revise(input,[{shot:0,posterClue:clue,clueWord:0}]);
  assert.equal(contrast.scenes[0].posterClue.kind,'contrast');
  assert.equal(contrast.scenes[0].posterClue.before,clue.before);
  const spoken=revise(input,[{shot:0,posterClue:clue,clueWord:3}]);
  assert.equal(spoken.scenes[0].posterClue.cue,Math.round(input.scenes[0].words[3].start*30));
  const legacy=revise(input,[{shot:0,posterClue:{before:clue.before,after:clue.after},clueWord:0}]);
  assert.equal(legacy.scenes[0].posterClue.kind,undefined);
  assert.throws(()=>revise(input,[{shot:0,posterClue:{...clue,kind:'guess'},clueWord:0}]));
});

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

test('one repair can turn an untimed pair into a timed decision',()=>{
  const input=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
  input.scenes[1].diagram={type:'flow',labels:['Question','Answer']};
  const result=revise(input,[{shot:1,stepLabels:['Feature ready?','Yes. Use it','No. Download first'],
    stepWords:[0,1,2],branch:true,stepAccents:['neutral','mint','yellow']}]);
  const diagram=result.scenes[1].diagram;
  assert.equal(diagram.branch,true);
  assert.deepEqual(diagram.accents,['mint','yellow']);
  assert.deepEqual(diagram.steps.map(step=>step.label),['Feature ready?','Yes. Use it','No. Download first']);
  assert.deepEqual(diagram.steps.map(step=>step.frame),input.scenes[1].words.slice(0,3).map(word=>Math.round(word.start*30)));
});

test('a disagreement can be marked as contrast without changing spoken cues',()=>{
  const input=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
  const scene=input.scenes[1];
  scene.diagram={type:'flow',labels:['Reference','Observed'],
    setup:{label:'Compare both',frame:5},
    steps:[{label:'Reference',frame:36},{label:'Observed',frame:92}]};
  const result=revise(input,[{shot:1,relation:'contrast'}]);
  assert.equal(result.scenes[1].diagram.relation,'contrast');
  assert.deepEqual(result.scenes[1].diagram.steps,scene.diagram.steps);
  assert.throws(()=>revise(input,[{shot:1,relation:'cause'}]));
});
