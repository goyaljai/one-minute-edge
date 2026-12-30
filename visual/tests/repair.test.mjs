import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {revise} from '../repair.mjs';
import {plan} from '../plan.mjs';

test('a rejected cover question can be corrected without changing its spoken opening',()=>{
  const source=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
  source.width=1080;source.height=1920;
  source.scenes[0].openingPlate=true;
  const spoken=source.scenes[0].words.map(word=>word.text);
  const revised=revise(source,[{shot:0,title:'Why Does This Drone Turn Backward?'}]);
  assert.equal(revised.scenes[0].title,'Why Does This Drone Turn Backward?');
  assert.deepEqual(revised.scenes[0].words.map(word=>word.text),spoken);
  assert.throws(()=>revise(source,[{shot:0,title:'The Drone Turns Backward'}]),/opening cover/);
  delete source.scenes[0].openingPlate;
  assert.throws(()=>revise(source,[{shot:0,title:'Why Does This Drone Turn Backward?'}]),/opening cover/);
});

test('a visual repair can make one device readable without changing its rows',()=>{
  const source=plan.parse({version:1,width:1080,height:1920,fps:30,scenes:[{
    type:'explanation',frames:90,environment:'workspace',reason:'Phone test',camera:'locked',
    title:'Check the phone',words:[{text:'check',start:.1,end:.4}],
    diagram:{type:'comparison',labels:['Airplane mode on','Wi-Fi on'],surface:'device',layout:'pair'}
  }]});
  const repaired=revise(source,[{shot:0,layout:'stack'}]);
  assert.equal(repaired.scenes[0].diagram.layout,'stack');
  assert.deepEqual(repaired.scenes[0].diagram.labels,source.scenes[0].diagram.labels);
  assert.equal(source.scenes[0].diagram.layout,'pair');
  const diagnostic=revise(source,[{shot:0,surface:'diagnostic'}]);
  assert.equal(diagnostic.scenes[0].diagram.surface,'diagnostic');
  source.scenes[0].diagram.control='Check';
  assert.equal(revise(source,[{shot:0,surface:'diagnostic',layout:'stack'}]).scenes[0].diagram.surface,'device');
});

test('a measured device action can hand off to an uncertain diagnostic view',()=>{
  const source=plan.parse({version:1,width:1080,height:1920,fps:30,scenes:[{
    type:'explanation',frames:120,environment:'workspace',reason:'Test a request',camera:'locked',
    title:'Check the path',words:[{text:'send',start:.2,end:.5},{text:'wait',start:1,end:1.3},
      {text:'check',start:2,end:2.3}],
    diagram:{type:'comparison',labels:['Reply pending','Network off'],surface:'device',layout:'stack',
      control:'Send',presses:[6],disableAfterLastPress:true,
      states:[{frame:6,rows:['Reply pending','Network off'],accents:['blue','mint']},
        {frame:60,rows:['Reply pending','Server call?'],accents:['blue','yellow']}]}
  }]});
  const result=revise(source,[{shot:0,surfaceAfter:'diagnostic',surfaceWord:2}]);
  assert.equal(result.scenes[0].diagram.surface,'device');
  assert.equal(result.scenes[0].diagram.surfaceAfter,'diagnostic');
  assert.equal(result.scenes[0].diagram.surfaceCue,60);
  assert.ok(plan.safeParse(result).success);
  assert.throws(()=>revise(source,[{shot:0,surfaceAfter:'diagnostic',surfaceWord:0}]));
  assert.equal(source.scenes[0].diagram.surfaceAfter,undefined);
});
test('clearing an absent surface keeps a measured control and route intact',()=>{
  const source=plan.parse({version:1,width:1080,height:1920,fps:30,scenes:[{
    type:'explanation',frames:120,environment:'workspace',reason:'Conditional phone test',camera:'locked',
    title:'Verify before sending',words:[{text:'send',start:2,end:2.3}],
    diagram:{type:'comparison',labels:['Connected','If offline'],control:'Turn Wi-Fi off',
      presses:[6],route:{from:'Phone if offline',to:'Local model',send:60}}
  }]});
  const repaired=revise(source,[{shot:0,surface:null,labels:['Connected · Hold','If offline']}]);
  assert.equal(repaired.scenes[0].diagram.surface,undefined);
  assert.equal(repaired.scenes[0].diagram.control,'Turn Wi-Fi off');
  assert.equal(repaired.scenes[0].diagram.route.send,60);
});

test('flight can show the gyro label after the gust and motor action before recovery',()=>{
  const base={version:1,width:1080,height:1920,fps:30,mascot:'blender',
    layers:{lighting:true,parallax:true,captions:true},scenes:[
      {type:'explanation',frames:130,environment:'lab',reason:'Measure a gust',camera:'locked',title:'Wind moves the drone',
        words:[{text:'gust',start:.3,end:.6},{text:'gyro',start:1.4,end:1.7}],
        diagram:{type:'balance',labels:['Gust','Gyro senses roll'],flight:'balanced',afterFlight:'gust',lowSide:'left',cue:20}},
      {type:'detail',frames:170,environment:'lab',reason:'Correct the roll',camera:'locked',title:'Correct the roll',
        words:[{text:'controller',start:.2,end:.5},{text:'speeds',start:.8,end:1.1},{text:'left',start:1.7,end:2},
          {text:'brings',start:3.5,end:3.8},{text:'level',start:4.5,end:4.8}],
        diagram:{type:'rotors',labels:['Dipped','Recovery'],flight:'tilt',afterFlight:'roll',lowSide:'left',cue:100,levelCue:140}}
    ]};
  const result=revise(base,[{shot:0,labelWord:1},{shot:1,actionWord:1,switchWord:3,levelWord:4}]);
  assert.equal(result.scenes[0].diagram.labelCue,42);
  assert.equal(result.scenes[1].diagram.actionCue,24);
  assert.equal(result.scenes[1].diagram.cue,105);
  assert.ok(plan.safeParse(result).success);
});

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
    {shot:2,artifact:{...base,phase:'output',excerpt:'local summaries need a ready feature',view:'result',revealCue:20}}]);
  assert.equal(repaired.scenes[0].artifact.phase,'preview');
  assert.equal(repaired.scenes[2].artifact.id,'Article A');
  assert.equal(repaired.scenes[2].artifact.excerpt,'local summaries need a ready feature');
  assert.equal(repaired.scenes[2].artifact.revealCue,20);
  assert.throws(()=>revise(source,[{shot:2,artifact:{...base,phase:'output',revealCue:999}}]));
  assert.throws(()=>revise(source,[{shot:2,artifact:{...base,phase:'output',view:'compare',compareCue:999}}]));
  assert.throws(()=>revise(source,[{shot:1,artifact:{...base,phase:'processing',statusStates:[
    {frame:20,text:'Processing'},{frame:10,text:'Sending'}]}}]));
  assert.throws(()=>revise(source,[{shot:0,artifact:{...base,phase:'preview',sourceText:'Too short'}}]));
  assert.throws(()=>revise(source,[{shot:0,artifact:{...base,phase:'preview'}},
    {shot:1,artifact:{...base,phase:'processing',sourceText:'Another '+text}}]));
});
test('a result artifact may replace an idle control but never a measured press',()=>{
  const source=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
  source.width=1080;source.height=1920;
  source.scenes[1].diagram={type:'comparison',labels:['Pending','Expected'],control:'Summarize',controlDisabled:true,presses:[]};
  const result=revise(source,[{shot:1,control:null}]);
  assert.equal(result.scenes[1].diagram.control,undefined);
  assert.equal(result.scenes[1].diagram.controlDisabled,undefined);
  source.scenes[1].diagram.presses=[20];
  source.scenes[1].diagram.controlDisabled=false;
  assert.throws(()=>revise(source,[{shot:1,control:null}]),/measured press/);
});
test('a passive result shot can carry a disabled action without inventing a press',()=>{
  const source=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
  source.scenes[1].diagram={type:'comparison',labels:['Pending','Expected'],presses:[]};
  const result=revise(source,[{shot:1,control:'Summarize',controlDisabled:true}]);
  assert.equal(result.scenes[1].diagram.control,'Summarize');
  assert.equal(result.scenes[1].diagram.controlDisabled,true);
  assert.deepEqual(result.scenes[1].diagram.presses,[]);
  assert.throws(()=>revise(source,[{shot:1,control:'Summarize'}]),/disabled/);
});
test('a visual repair cannot erase both sides of an established source to output proof',()=>{
  const source=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
  const text='The saved document says the meeting moved to Thursday.';
  const artifact={id:'document-a',sourceText:text,excerpt:'meeting moved to Thursday',outputText:'Meeting: Thursday'};
  source.scenes[1].artifact={...artifact,phase:'input'};
  source.scenes[2].artifact={...artifact,phase:'output'};
  assert.throws(()=>revise(source,[{shot:1,artifact:null},{shot:2,artifact:null}]),/source and completed output/);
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
  const retained=revise(contrast,[{shot:0,posterClue:{before:'Test a summary offline',after:'Summary stalled',kind:'sequence'}}]);
  assert.equal(retained.scenes[0].posterClue.cue,contrast.scenes[0].posterClue.cue);
  assert.equal(retained.scenes[0].posterClue.before,'Test a summary offline');
  const pending=revise(contrast,[{shot:0,posterClue:{...clue,pending:'Compare the source'}}]);
  assert.equal(pending.scenes[0].posterClue.pending,'Compare the source');
  assert.equal(pending.scenes[0].posterClue.cue,contrast.scenes[0].posterClue.cue);
  assert.throws(()=>revise(contrast,[{shot:0,posterClue:{...clue,pending:'x'.repeat(33)}}]));

  assert.throws(()=>revise(input,[{shot:0,posterClue:{before:'Test a summary offline',after:'Summary stalled'}}]));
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
