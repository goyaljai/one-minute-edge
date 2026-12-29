import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {readFileSync} from 'node:fs';
import {fromStoryboard,plan,attachCaptions,shiftCuesForPauses,directPresenter,speechMotion,transmissionAt,routeScope,headingAt,visualEvidenceLayer,hypotheticalSampleAt,directEmphasis,comparisonAccents,comparisonViewAt,comparisonFallbackAccent,incompleteComparisonLabel,retainPickupScenes,retainPhysicalSubject,pacePosterClue,holdPreviewOutcome,holdLateFlowOutcome,stageConceptCloseup,selectTheme,rotateSceneBackdrops,preserveTraceIdentity,retainTraceIdentity,diversifyEvidenceSurfaces,diversifyProcessSurfaces,normalizeWorksheets,backdrops,comparisonLines,comparisonTooDense,deviceDisplayRow,measurementRows,rollMotion,holdClosingInvitation,controlIsDisabled,processRowsAt} from '../plan.mjs';
test('the final spoken result replaces an earlier timed card state',()=>{
  const diagram={labels:['B · New note','Offline'],cue:10,
    after:['B · Pending','Ready or unavailable?'],afterAccents:['yellow','neutral'],
    states:[{frame:20,rows:['B · Pending','Ready or unavailable?'],accents:['yellow','neutral']}],
    finalCue:60,final:['B · Pending','Model · Ready'],finalAccents:['yellow','mint']};
  assert.deepEqual(comparisonViewAt(diagram,59).rows,['B · Pending','Ready or unavailable?']);
  assert.deepEqual(comparisonViewAt(diagram,60).rows,['B · Pending','Model · Ready']);
  assert.deepEqual(comparisonViewAt(diagram,60).accents,['yellow','mint']);
  assert.deepEqual(comparisonViewAt(diagram,90).rows,['B · Pending','Model · Ready']);
});
test('timed input keeps prerequisite action visible before the source close-up',()=>{
  const scene={diagram:{type:'comparison',states:[{frame:18},{frame:38},{frame:74}]},
    artifact:{phase:'input',revealCue:110}};
  assert.equal(visualEvidenceLayer(scene,0),'diagram');
  assert.equal(visualEvidenceLayer(scene,109),'diagram');
  assert.equal(visualEvidenceLayer(scene,110),'artifact');
  assert.equal(visualEvidenceLayer({...scene,artifact:{phase:'output',revealCue:110}},0),'diagram');
  assert.equal(visualEvidenceLayer({...scene,artifact:{phase:'output',revealCue:110}},110),'artifact');
});
test('a possible reply appears only after its cue and remains illustrative',()=>{
  const artifact={phase:'processing',view:'pair',compareCue:90,outputText:'Sample reply'};
  assert.equal(hypotheticalSampleAt(artifact,89),false);
  assert.equal(hypotheticalSampleAt(artifact,90),true);
  assert.equal(hypotheticalSampleAt({...artifact,view:'source'},89),false);
  assert.equal(hypotheticalSampleAt({...artifact,view:'source'},90),true);
  assert.equal(hypotheticalSampleAt({...artifact,phase:'input'},90),false);
});
test('a route distinguishes on-device computation from a network endpoint',()=>{
  assert.equal(routeScope({to:'Local SLM'}),'device');
  assert.equal(routeScope({to:'On-device model'}),'device');
  assert.equal(routeScope({to:'SLM on Pixel'}),'device');
  assert.equal(routeScope({to:'API server'}),'network');
  assert.equal(routeScope({to:'Local SLM',scope:'network'}),'network');
  assert.equal(routeScope({to:'Model',scope:'device'}),'device');
});
test('input heading waits for the evidence rather than promising it early',()=>{
  const scene={frames:150,title:'Prepare the offline test',afterTitle:'Saved text excerpt',titleCue:94,
    artifact:{phase:'input',revealCue:110}};
  assert.equal(headingAt(scene,94),'Prepare the offline test');
  assert.equal(headingAt(scene,109),'Prepare the offline test');
  assert.equal(headingAt(scene,110),'Saved text excerpt');
});
test('output close-up waits for the result and yields to a later failure branch',()=>{
  const scene={diagram:{type:'comparison',states:[{frame:22},{frame:64},{frame:99}]},
    artifact:{phase:'output',revealCue:64}};
  assert.equal(visualEvidenceLayer(scene,0),'diagram');
  assert.equal(visualEvidenceLayer(scene,63),'diagram');
  assert.equal(visualEvidenceLayer(scene,64),'artifact');
  assert.equal(visualEvidenceLayer(scene,98),'artifact');
  assert.equal(visualEvidenceLayer(scene,99),'diagram');
  const branching={...scene,diagram:{...scene.diagram,states:[...scene.diagram.states.slice(0,2),
    {frame:81},{frame:99}]}};
  assert.equal(visualEvidenceLayer(branching,80),'artifact');
  assert.equal(visualEvidenceLayer(branching,81),'diagram');
  assert.equal(visualEvidenceLayer({...scene,artifact:{phase:'output'}},0),'artifact');
});
test('an output visible from frame zero yields to later timed record states',()=>{
  const scene={diagram:{type:'comparison',states:[{frame:75},{frame:131},{frame:172}]},
    artifact:{phase:'output',revealCue:0}};
  assert.equal(visualEvidenceLayer(scene,0),'artifact');
  assert.equal(visualEvidenceLayer(scene,74),'artifact');
  assert.equal(visualEvidenceLayer(scene,75),'diagram');
  assert.equal(visualEvidenceLayer(scene,172),'diagram');
});
test('poster clues retain measured word cues even when the title previews the answer',()=>{
  const source=structuredClone(demo);
  source.width=1080;source.height=1920;
  source.scenes[0].openingPlate=true;
  source.scenes[0].title='How could AI code charge $10 for a free order?';
  source.scenes[0].posterClue={before:'FREE ORDER',after:'CHARGE $10?',cue:60};
  assert.equal(pacePosterClue(source).scenes[0].posterClue.cue,60);
  source.scenes[0].title='Why did the bot charge $10?';
  source.scenes[0].posterClue={before:'FREE ORDER',after:'CHARGE $10?',kind:'contrast',cue:60};
  assert.equal(pacePosterClue(source).scenes[0].posterClue.cue,60);
  source.scenes[0].title='How did this checkout fail?';
  assert.equal(pacePosterClue(source).scenes[0].posterClue.cue,60);
  assert.equal(source.scenes[0].posterClue.cue,60);
});
test('one supported process becomes a close-up after repeated diagram shots',()=>{
  const source=structuredClone(demo);
  source.width=1080;source.height=1920;
  source.depthStyle=true;
  source.scenes=[...Array(5)].map((_,i)=>({...structuredClone(source.scenes[1]),
    type:i===3?'explanation':'comparison',diagram:i===3?{type:'flow',labels:['Input','Cause'],surface:'console',
      steps:[{label:'Input',frame:12},{label:'Cause',frame:42}]}:{type:'comparison',labels:['A','B']}}));
  const directed=stageConceptCloseup(source);
  assert.equal(directed.scenes[3].type,'detail');
  assert.equal(directed.scenes[3].camera,'push');
  assert.equal(directed.scenes.filter(s=>s.type==='detail').length,1);
  assert.equal(source.scenes[3].type,'explanation');
});
test('directed evidence surfaces survive the storyboard adapter',()=>{
  const base={text:'Open the app',screen:'Offline test',label:'Phone',prop:'phone',
    start_frame:0,end_frame:120,fps:30,camera_mode:'wide',
    words:['Open','the','app','now'].map((text,i)=>({text,start:i*.7,end:i*.7+.45}))};
  const phone=fromStoryboard([{...base,camera_mode:'macro',scene:{mode:'cards',rows:['Network off','Result pending'],
    surface:'device',icon:'phone'}}]).scenes[0];
  assert.equal(phone.diagram.type,'comparison');
  assert.equal(phone.diagram.surface,'device');
  assert.equal(phone.diagram.layout,'stack');
  assert.equal(phone.diagram.icon,undefined);
  const document=fromStoryboard([{...base,scene:{steps:[{label:'Source note',word:0},
    {label:'Saved result',word:2}],surface:'document'}}]).scenes[0];
  assert.equal(document.diagram.type,'flow');
  assert.equal(document.diagram.surface,'document');
  assert.equal(document.diagram.steps.length,2);
  const diagnostic=fromStoryboard([{...base,camera_mode:'insert',scene:{mode:'cards',
    rows:['Request pending','Model installed?'],surface:'diagnostic'}}]).scenes[0];
  assert.equal(diagnostic.diagram.surface,'diagnostic');
  const decision=fromStoryboard([{...base,camera_mode:'insert',scene:{mode:'single',branch:true,
    surface:'blueprint',steps:[{label:'Model choice',word:0},{label:'Server',word:1},
      {label:'Phone',word:2}]}}]).scenes[0];
  assert.equal(decision.diagram.branch,true);
  assert.equal(decision.diagram.surface,undefined);
  const interactive=fromStoryboard([{...base,scene:{mode:'cards',surface:'diagnostic',
    control:'Summarize',rows:['Input','Pending']}}]).scenes[0];
  assert.equal(interactive.diagram.surface,'device');
  assert.equal(interactive.diagram.control,'Summarize');
});
test('a transient roll correction headline clears when the drone levels',()=>{
  const shot={title:'Drone tips right',afterTitle:'Right motors faster',titleCue:10,frames:100,
    diagram:{type:'rotors',labels:['Gust','Correction'],flight:'gust',afterFlight:'roll',lowSide:'right',cue:10}};
  assert.equal(headingAt(shot,10),'Right motors faster');
  assert.equal(headingAt(shot,68),'Right motors faster');
  assert.equal(headingAt(shot,69),'');
});
test('horizon drift requires an explicit storyboard mode and ordered spoken cues',()=>{
  const words=['Compare','horizon','level','then','drift'].map((text,i)=>({text,start:i*.5,end:i*.5+.4}));
  const beat={text:'Compare horizon level then drift',screen:'Drift',label:'Balance',prop:'quad',
    start_frame:0,end_frame:90,fps:30,camera_mode:'insert',words,
    scene:{flight:'balanced',after_flight:'flow',switch_word:4}};
  assert.equal(fromStoryboard([beat]).scenes[0].diagram.reference,undefined);
  beat.scene.reference={kind:'horizon_drift',compare_word:0,horizon_word:1,level_word:2};
  assert.deepEqual(fromStoryboard([beat]).scenes[0].diagram.reference,
    {kind:'horizon-drift',compareCue:0,horizonCue:15,levelCue:30});
  beat.scene.reference.level_word=4;
  const plain=fromStoryboard([beat]);
  assert.equal(plain.scenes[0].diagram.reference,undefined);
  const repaired=revise(plain,[{shot:0,reference:{kind:'horizon-drift',compareWord:0,horizonWord:1,levelWord:2}}]);
  assert.deepEqual(repaired.scenes[0].diagram.reference,
    {kind:'horizon-drift',compareCue:0,horizonCue:15,levelCue:30});
  assert.equal(revise(repaired,[{shot:0,reference:null}]).scenes[0].diagram.reference,undefined);
  assert.throws(()=>revise(plain,[{shot:0,reference:{kind:'horizon-drift',compareWord:2,horizonWord:1,levelWord:0}}]));
});
import {revise} from '../repair.mjs';
import {timeInvitation} from '../plan.mjs';
import {restoreDisplay,spokenEnglish} from '../../narration/english.mjs';
const demo=JSON.parse(readFileSync(new URL('../presets/drone-plan.json',import.meta.url)));
test('one text artifact permits scene-specific verified excerpts and absent minimums',()=>{
  const source=structuredClone(demo);
  const text='Maya: Tuesday? Leo: Move it to Thursday.';
  const common={id:'review',phase:'input',sourceText:text,outputText:'Review Thursday',minimumCharacters:null};
  source.scenes[1].artifact={...common,excerpt:'Maya: Tuesday?',highlight:'Tuesday'};
  source.scenes[2].artifact={...common,phase:'output',excerpt:'Leo: Move it to Thursday.',highlight:'Thursday'};
  assert.equal(plan.parse(source).scenes[1].artifact.minimumCharacters,undefined);
  const changed=structuredClone(source);
  changed.scenes[2].artifact.outputText='Different result';
  assert.throws(()=>plan.parse(changed),/same source and output/);
});
test('a longer source highlight can fit without accepting unreadable text',()=>{
  const source=structuredClone(demo);
  const phrase='Poora inference isi phone par verify ho?';
  source.scenes[1].artifact={id:'proof',phase:'input',sourceText:phrase,
    excerpt:phrase,outputText:'Pending',highlight:phrase};
  assert.equal(plan.parse(source).scenes[1].artifact.highlight,phrase);
  source.scenes[1].artifact.highlight=phrase+' '+phrase;
  assert.throws(()=>plan.parse(source));
});
test('a descriptive artifact ID remains stable without overrunning its label',()=>{
  const source=structuredClone(demo);
  source.scenes[1].artifact={id:'request-b-lunch',phase:'input',sourceText:'Lunch request B',
    excerpt:'Lunch request B',outputText:'Pending'};
  assert.equal(plan.parse(source).scenes[1].artifact.id,'request-b-lunch');
  source.scenes[1].artifact.id='an-artifact-id-that-exceeds-24';
  assert.throws(()=>plan.parse(source));
});
test('a repaired source trace retains its v2 identity and initial answer',()=>{
  const input=structuredClone(demo);
  input.productionVersion=2;
  input.scenes[1].diagram={type:'flow',labels:['Answer','Input'],surface:'console',
    setup:{label:'Trace back from the answer',frame:5},steps:[
      {label:'Bot: 30 days ← Model input',frame:35},
      {label:'Model input ← Old policy',frame:75},
      {label:'Model input ← Old policy · 30 days',frame:90}]};
  const marked=preserveTraceIdentity(input);
  assert.equal(marked.scenes[1].diagram.traceBack,true);
  assert.equal(marked.scenes[1].diagram.traceAnswer,'Bot: 30 days');
  const repaired=structuredClone(marked);
  repaired.scenes[1].diagram.setup.label='Which text did the model see?';
  repaired.scenes[1].diagram.steps[0].label='Retrieved policy text';
  assert.equal(plan.parse(repaired).scenes[1].diagram.traceAnswer,'Bot: 30 days');
  const oldRepair=structuredClone(repaired);
  delete oldRepair.scenes[1].diagram.traceBack;
  delete oldRepair.scenes[1].diagram.traceAnswer;
  assert.equal(retainTraceIdentity(oldRepair,input).scenes[1].diagram.traceAnswer,'Bot: 30 days');
  oldRepair.scenes[1].words[0].text='Different';
  assert.equal(retainTraceIdentity(oldRepair,input).scenes[1].diagram.traceBack,undefined);
  assert.equal(preserveTraceIdentity({...input,productionVersion:undefined}).scenes[1].diagram.traceBack,undefined);
});
test('a physical process keeps its subject between adjacent flight demonstrations',()=>{
  const flight=structuredClone(demo.scenes[1]);
  flight.diagram.flight='spin';
  const middle=structuredClone(flight);
  middle.title='The frame still turns';
  middle.character={id:'bit',position:'left',gesture:'Talk',cue:0};
  middle.diagram={type:'flow',labels:['Twists cancel','Frame spin slows'],
    steps:[{label:'Twists cancel',frame:20},{label:'Frame spin slows',frame:90}]};
  const ending=structuredClone(flight);
  ending.diagram.flight='balanced';
  const source={...demo,scenes:[flight,middle,ending]};
  const staged=retainPhysicalSubject(source);
  assert.equal(staged.scenes[1].diagram.subjectFlight,'coast');
  assert.equal(staged.scenes[1].character.guide,true);
  assert.deepEqual(staged.scenes[1].diagram.steps,middle.diagram.steps);
  assert.equal(source.scenes[1].diagram.subjectFlight,undefined);
  const unrelated=structuredClone(source);
  unrelated.scenes[1].title='List the next steps';
  unrelated.scenes[1].words=[];
  unrelated.scenes[1].diagram.labels=['First step','Second step'];
  unrelated.scenes[1].diagram.steps=[{label:'First step',frame:20},{label:'Second step',frame:90}];
  assert.equal(retainPhysicalSubject(unrelated).scenes[1].diagram.subjectFlight,undefined);
});
test('a discovery closing card holds for scanning without moving its spoken cues',()=>{
  const source=structuredClone(demo);
  source.scenes.at(-1).invitation={app:'Level up with Jai',hook:'',simple:true,language:'english'};
  source.scenes.at(-1).frames=93;
  const first=holdClosingInvitation(source);
  assert.equal(first.scenes.at(-1).frames,150);
  assert.equal(source.scenes.at(-1).frames,93);
  assert.deepEqual(first.scenes.at(-1).words,source.scenes.at(-1).words);
  assert.deepEqual(holdClosingInvitation(first),first);
  const legacy=structuredClone(source);
  delete legacy.scenes.at(-1).invitation;
  assert.equal(holdClosingInvitation(legacy),legacy);
});
test('measured comparisons use an honest shared scale and never chart a blank trial',()=>{
  const data=measurementRows(['Total: ≈940 ms','Delay: 900 ms']);
  assert.equal(data[0].ratio,1);
  assert.equal(data[1].ratio,900/940);
  assert.equal(data[0].display,'≈940 ms');
  assert.equal(measurementRows(['A: 12 ms','B: ___ ms']),null);
  assert.equal(measurementRows(['A: 12 ms','B: 12 s']),null);
  assert.equal(measurementRows(['A: -12 ms','B: 14 ms']),null);
  assert.equal(measurementRows(['A: 0 ms','B: 0 ms'])[0].ratio,0);
});
test('mobile comparison cards wrap long property paths without dropping characters',()=>{
  assert.deepEqual(comparisonLines('response.accessToken').lines,['response.','accessToken']);
  assert.deepEqual(comparisonLines('App • 2.5 seconds').lines,['App','2.5 seconds']);
  assert.deepEqual(comparisonLines('Count: 100,000').lines,['Count','100,000']);
  assert.equal(comparisonLines('settings.user.profile.name').lines.join(''),'settings.user.profile.name');
  assert.equal(comparisonTooDense({labels:['Built checkout','Tools'],after:['Built a checkout service\nwith Python and PostgreSQL','Request A']}),true);
  assert.equal(comparisonTooDense({labels:['Before','After'],after:['Still before','Now after']}),false);
});
test('device outcomes keep the value large and separate an expected status',()=>{
  assert.equal(deviceDisplayRow('0 → $0 expected'),'0 → $0\nexpected');
  assert.equal(deviceDisplayRow('Missing → $10 expected'),'Missing → $10\nexpected');
  assert.equal(deviceDisplayRow('0 → $0\nExpected $0 • pass'),'0 → $0\nExpected $0 • pass');
  assert.equal(deviceDisplayRow('Expected $10'),'Expected $10');
});
test('an incomplete row cannot inherit a success fill in an editorial board',()=>{
  assert.equal(incompleteComparisonLabel('________________'),true);
  assert.equal(incompleteComparisonLabel('...'),true);
  assert.equal(incompleteComparisonLabel('What did I fix?'),false);
  assert.equal(comparisonFallbackAccent('________________','…',true),'neutral');
  assert.equal(comparisonFallbackAccent('Response timed out','Response pending',true),'blue');
  assert.equal(comparisonFallbackAccent('Response complete','Response pending',false),'mint');
});
test('a single-use control becomes unavailable after its press animation',()=>{
  const input=structuredClone(demo);
  input.scenes[1].diagram={type:'comparison',labels:['Waiting','Pending'],control:'Simulate',
    enableCue:41,presses:[41],disableAfterLastPress:true};
  const parsed=plan.parse(input);
  const board=parsed.scenes[1].diagram;
  assert.equal(controlIsDisabled(board,40),true);
  assert.equal(controlIsDisabled(board,41),false);
  assert.equal(controlIsDisabled(board,47),false);
  assert.equal(controlIsDisabled(board,48),true);
  assert.equal(controlIsDisabled(board,99),true);
  assert.equal(revise(parsed,[{shot:1,disableAfterLastPress:false}]).scenes[1].diagram.disableAfterLastPress,false);
  board.presses=[];
  assert.throws(()=>plan.parse(parsed));
});
test('a completed process state replaces its pending row without erasing a separate result',()=>{
  const steps=[{label:'First result',frame:10},{label:'Second pending',frame:20},
    {label:'Second complete',frame:30,replacePrevious:true}];
  assert.deepEqual(processRowsAt(steps,19).map(step=>step.label),['First result']);
  assert.deepEqual(processRowsAt(steps,25).map(step=>step.label),['First result','Second pending']);
  assert.deepEqual(processRowsAt(steps,30).map(step=>step.label),['First result','Second complete']);
  const input=structuredClone(demo);
  input.scenes[1].diagram={type:'flow',labels:steps.map(step=>step.label),steps};
  assert.deepEqual(plan.parse(input).scenes[1].diagram.steps,steps);
  assert.deepEqual(revise(input,[{shot:1,stepReplaces:[false,false,true]}]).scenes[1].diagram.steps[2].replacePrevious,true);
  assert.throws(()=>revise(input,[{shot:1,stepReplaces:[true,false,false]}]));
});
test('opening plate is an opt-in first-shot treatment for portrait films',()=>{
  const reel=structuredClone(demo);
  Object.assign(reel,{width:1080,height:1920,reelStyle:'editorial'});
  assert.doesNotThrow(()=>plan.parse(reel));
  reel.scenes[0].openingPlate=true;
  assert.equal(plan.parse(reel).scenes[0].openingPlate,true);
  reel.scenes[0].posterObject='phone';
  assert.equal(plan.parse(reel).scenes[0].posterObject,'phone');
  reel.scenes[1].openingPlate=true;
  assert.throws(()=>plan.parse(reel));
  delete reel.scenes[1].openingPlate;
  reel.height=720;
  assert.throws(()=>plan.parse(reel));
});
test('poster mystery is tied to a spoken word and cannot add unsupported numbers',()=>{
  const reel=structuredClone(demo);
  Object.assign(reel,{width:1080,height:1920,reelStyle:'editorial'});
  reel.scenes[0].openingPlate=true;
  const clue=revise(reel,[{shot:0,posterClue:{before:'Clockwise',after:'Backward?'},clueWord:10}]);
  assert.equal(clue.scenes[0].posterClue.cue,Math.round(reel.scenes[0].words[10].start*30));
  const later=structuredClone(reel);
  later.scenes[1].words[0].text='14';
  const selected=revise(later,[{shot:0,posterObject:'phone',
    posterClue:{before:'Old policy',after:'14 days?'},clueWord:10}]);
  assert.equal(selected.scenes[0].posterObject,'phone');
  assert.equal(selected.scenes[0].posterClue.after,'14 days?');
  assert.throws(()=>revise(reel,[{shot:1,posterObject:'phone'}]));
  assert.throws(()=>revise(reel,[{shot:0,posterClue:{before:'Clockwise',after:'100 mph'},clueWord:10}]));
  assert.throws(()=>revise(reel,[{shot:0,posterClue:{before:'Clockwise',after:'Back\nward?'},clueWord:10}]));
  assert.throws(()=>revise(reel,[{shot:1,posterClue:{before:'Clockwise',after:'Backward?'},clueWord:0}]));
});
test('an existing test control can get a readable action label and one-shot state',()=>{
  const input=structuredClone(demo);
  input.scenes[1].diagram={type:'comparison',labels:['Waiting','Expected'],
    control:'Run undefined',presses:[10],cue:45};
  const fixed=revise(input,[{shot:1,control:'Test missing total',disableAfterLastPress:true}]);
  assert.equal(fixed.scenes[1].diagram.control,'Test missing total');
  assert.equal(fixed.scenes[1].diagram.disableAfterLastPress,true);
  assert.throws(()=>revise(input,[{shot:1,control:''}]));
});
test('multi-step cards show pending, trace and result at distinct spoken cues',()=>{
  const beat={text:'Select send trace confirm',screen:'Test the reply',label:'Trace',
    start_frame:0,end_frame:120,camera_mode:'wide',prop:'chat',
    scene:{mode:'cards',prop:'chat',control:'Rerun',pulse_words:[1],change_word:3,
      rows:['Policy selected','Question ready'],rows_after:['Current policy','Answer 14 days'],
      after_screen:'Verified reply',title_word:2,
      state_sequence:[
        {word:0,rows:['Policy selected','Question ready']},
        {word:1,rows:['Policy selected','Question pending']},
        {word:2,rows:['Current policy','Answer pending']},
        {word:3,rows:['Current policy','Answer 14 days'],accents:['mint','mint']} ]},
    words:['Select','send','trace','confirm'].map((text,i)=>({text,start:i*.65,end:i*.65+.35}))};
  const scene=fromStoryboard([beat]).scenes[0];
  assert.deepEqual(scene.diagram.states.map(item=>item.frame),[0,20,39,59]);
  assert.equal(headingAt(scene,scene.titleCue),'Verified reply');
  const fixed=revise(fromStoryboard([beat]),[{shot:0,cardStates:[
    {word:1,rows:['Policy selected','Question pending']},
    {word:3,rows:['Current policy','Answer 14 days'],accents:['mint','mint']}]}]);
  assert.equal(fixed.scenes[0].diagram.states.length,2);
  const invalid=structuredClone(beat);
  invalid.scene.state_sequence[2].word=1;
  assert.throws(()=>fromStoryboard([invalid]),/ascending spoken cues/);
  assert.throws(()=>revise(fromStoryboard([beat]),[{shot:0,cardStates:[
    {word:3,rows:['Current policy','Answer 14 days']},
    {word:1,rows:['Policy selected','Question pending']}]}]));
});
test('depth treatment is recorded per plan without changing older videos',()=>{
  const legacy=plan.parse(demo);
  assert.equal(legacy.depthStyle,undefined);
  const next=plan.parse({...demo,width:1080,height:1920,reelStyle:'editorial',depthStyle:true});
  assert.equal(next.depthStyle,true);
  assert.equal(plan.parse(legacy).depthStyle,undefined);
});
test('caption adapter retains a timed literal code operator',()=>{
  const input=structuredClone(demo);
  const cues=[{text:'for ??.',start:.2,end:.8,words:[
    {text:'for',start:.2,end:.5},{text:'??.',start:.5,end:.8,literal:true}]}];
  const result=attachCaptions(input,cues);
  assert.equal(result.scenes[0].captions[0].words[1].literal,true);
});
test('opening rooms are topic-aware, deterministic and backed by registered artwork',()=>{
  const registry=JSON.parse(readFileSync(new URL('../assets/manifest.json',import.meta.url)));
  for(const name of Object.keys(backdrops))assert.ok(registry.assets.some(a=>a.id===name+'-reel.webp'&&a.status==='approved'));
  const seed=new Uint8Array([2,4,6,8]);
  assert.equal(selectTheme('Observation and astronomy',seed).backdrop,'observatory');
  assert.equal(selectTheme('A hardware repair',seed).backdrop,'workbench');
  assert.equal(selectTheme('Android app phone users request production',seed).backdrop,'operations');
  assert.equal(selectTheme('How a Military Drone Works. Wind gust balance quadrotor flight control',seed).backdrop,'airfield');
  assert.notEqual(selectTheme('AI model inference engineer tests a chatbot before shipping',seed).backdrop,'lab');
  assert.deepEqual(selectTheme('hiring',seed),selectTheme('Hiring!',seed));
  assert.doesNotThrow(()=>plan.parse({...demo,width:1080,height:1920,theme:selectTheme('?',seed)}));
});
test('new Reel backdrops rotate only when relevant and preserve a continuous flight state',()=>{
  const topic='How a Military Drone Works. Wind gust balance quadrotor flight control';
  const input=structuredClone(demo);
  Object.assign(input,{width:1080,height:1920,theme:selectTheme(topic,new Uint8Array([2,4,6,8]))});
  input.scenes[1].type='detail';
  input.scenes[2].type='detail';
  const rotated=rotateSceneBackdrops(input,topic);
  assert.equal(rotated.scenes[0].backdrop,'airfield');
  assert.equal(rotated.scenes[1].backdrop,'airfield');
  assert.equal(rotated.scenes[2].backdrop,'airfield');
  const flight=(name,type='explanation')=>{
    const {captions,...base}=structuredClone(demo.scenes[1]);
    return {...base,type,frames:150,words:[],diagram:{type:'rotors',labels:['Rotor','Body'],flight:name}};
  };
  const chapters={...input,scenes:[structuredClone(demo.scenes[0]),flight('assembly','detail'),
    flight('spin'),flight('balanced'),flight('balanced'),flight('controller'),
    flight('lift','detail'),structuredClone(demo.scenes.at(-1))]};
  assert.deepEqual(rotateSceneBackdrops(chapters,topic).scenes.map(s=>s.backdrop),
    ['airfield','airfield','airfield','hangar','hangar','hangar','airfield','airfield']);
  assert.equal(input.scenes[2].backdrop,undefined);
  input.scenes[2].environment='workspace';
  input.scenes[2].reason='Selected by the viewer. Keep the workspace.';
  assert.equal(rotateSceneBackdrops(input,topic).scenes[2].backdrop,'workspace');
  assert.equal(revise(input,[{shot:1,environment:'stage'}]).scenes[1].backdrop,'stage');
  input.scenes[0].diagram.flight='spin';
  input.scenes[1].diagram.flight='spin';
  assert.equal(rotateSceneBackdrops(input,topic).scenes[1].backdrop,'airfield');
  const software=structuredClone(demo);
  Object.assign(software,{width:1080,height:1920,theme:selectTheme('Developer resume and interview',new Uint8Array([2,4,6,8]))});
  software.scenes[1].type='comparison';
  software.scenes[1].environment='lab';
  assert.equal(rotateSceneBackdrops(software,'Developer resume and interview').scenes[1].backdrop,'analysis');
  assert.equal(rotateSceneBackdrops(software,'Developer resume and interview').scenes.at(-1).backdrop,software.theme.backdrop);
  software.scenes[2].environment='stage';
  assert.equal(rotateSceneBackdrops(software,'Developer resume and interview').scenes[2].backdrop,software.theme.backdrop);
  assert.doesNotThrow(()=>plan.parse({...demo,scenes:[{...demo.scenes[0],diagram:{type:'comparison',labels:['Before','After'],surface:'device'}},...demo.scenes.slice(1)]}));
  assert.doesNotThrow(()=>plan.parse({...demo,scenes:[{...demo.scenes[0],diagram:{type:'comparison',labels:['Model','Inference'],surface:'blueprint'}},...demo.scenes.slice(1)]}));
});
test('device demonstrations get a distinct setting before the code explanation',()=>{
  const input=structuredClone(demo);
  Object.assign(input,{width:1080,height:1920,reelStyle:'editorial',theme:{backdrop:'studio',color:275}});
  const opening={...input.scenes[0],environment:'studio',reason:'Selected by the viewer. Keep this room.'};
  const device={...input.scenes[1],type:'comparison',environment:'lab',
    diagram:{type:'comparison',labels:['Free order','Charge'],surface:'device'}};
  const logic={...input.scenes[2],type:'explanation',environment:'lab',title:'Fallback rule',
    diagram:{type:'flow',labels:['Check value','Use fallback'],steps:[{label:'Check value',frame:0},{label:'Use fallback',frame:20}]}};
  input.scenes=[opening,device,{...device},logic,input.scenes[3]];
  const result=rotateSceneBackdrops(input,'How can a mobile checkout rule be tested?');
  assert.deepEqual(result.scenes.map(scene=>scene.backdrop),
    ['studio','operations','operations','analysis','studio']);
  assert.equal(input.scenes[1].backdrop,undefined);
  input.scenes[3].type='detail';
  assert.notEqual(rotateSceneBackdrops(input,'How can a mobile checkout rule be tested?').scenes[3].backdrop,'operations');
});
test('new Reel process shots use semantic surfaces while older plans keep their boards',()=>{
  const input=structuredClone(demo);
  Object.assign(input,{width:1080,height:1920,reelStyle:'editorial'});
  input.scenes[0].diagram={type:'flow',labels:['Read the trace','Run query'],steps:[{label:'Read the trace',frame:0},{label:'Run query',frame:20}]};
  input.scenes[0].title='EXPLAIN ANALYZE';
  input.scenes[1].diagram={type:'flow',labels:['Choose an index','Measure median'],steps:[{label:'Choose an index',frame:0},{label:'Measure median',frame:20}]};
  input.scenes[1].title='Query result';
  input.scenes[2].diagram={type:'flow',labels:['Underline the problem','Circle the decision'],steps:[{label:'Underline the problem',frame:0},{label:'Circle the decision',frame:20}]};
  input.scenes[2].title='Résumé bullet';
  input.scenes[3].diagram={type:'flow',labels:['Input is falsy','Use fallback'],steps:[{label:'Input is falsy',frame:0},{label:'Use fallback',frame:20}]};
  input.scenes[3].title='Operator behavior';
  const result=diversifyProcessSurfaces(input);
  assert.deepEqual(result.scenes.slice(0,4).map(s=>s.diagram.surface),['console','blueprint','document','console']);
  assert.equal(input.scenes[0].diagram.surface,undefined);
  assert.equal(diversifyProcessSurfaces({...input,reelStyle:undefined}).scenes[0].diagram.surface,undefined);
});
test('new Reel evidence boards gain spaced, semantic surfaces without changing older plans',()=>{
  const input=structuredClone(demo);
  Object.assign(input,{width:1080,height:1920,reelStyle:'editorial'});
  for(const [i,shot] of input.scenes.entries()){
    shot.type='comparison';
    shot.diagram={type:'comparison',labels:i===0?['Resume bullet','Tools only']:i===2?['Request A • 1 order','Retry A • pending']:['Input','Output']};
    shot.title=i===0?'Resume bullet':i===2?'Retry the request':'Result';
  }
  const result=diversifyEvidenceSurfaces(input);
  assert.equal(result.scenes[0].diagram.surface,'document');
  assert.equal(result.scenes[1].diagram.surface,undefined);
  assert.equal(result.scenes[2].diagram.surface,'receipt');
  assert.equal(input.scenes[0].diagram.surface,undefined);
  input.scenes[0].diagram={type:'comparison',labels:['A: 12 ms','B: 14 ms'],after:['A: 12 ms','B: pending']};
  assert.notEqual(diversifyEvidenceSurfaces(input).scenes[0].diagram.surface,'metrics');
  assert.equal(diversifyEvidenceSurfaces(demo).scenes[0].diagram.surface,undefined);
});
test('repeated icon cards gain an evidence surface without changing controlled or routed boards',()=>{
  const input=structuredClone(demo);
  Object.assign(input,{width:1080,height:1920,reelStyle:'editorial'});
  for(const [index,shot] of input.scenes.entries()){
    shot.type='comparison';
    shot.title=index===0?'Why did the app fail?':'What happened next?';
    shot.diagram={type:'comparison',labels:index===0?['Phone app','Browser login']:['Request','Response'],icon:'phone'};
  }
  input.scenes[1].diagram.control='Retry';
  input.scenes[2].diagram.route={from:'App',to:'Server',send:2,reply:12,lost:false};
  const result=diversifyEvidenceSurfaces(input);
  assert.equal(result.scenes[0].diagram.surface,'device');
  assert.equal(result.scenes[0].diagram.icon,undefined);
  assert.equal(result.scenes[1].diagram.surface,undefined);
  assert.equal(result.scenes[1].diagram.icon,'phone');
  assert.equal(result.scenes[2].diagram.surface,undefined);
  assert.equal(result.scenes[2].diagram.icon,'phone');
  assert.equal(input.scenes[0].diagram.icon,'phone');
});
test('repeated controlled app comparisons gain a device surface without changing the source plan',()=>{
  const input=structuredClone(demo);
  Object.assign(input,{width:1080,height:1920,reelStyle:'editorial'});
  for(const [index,shot] of input.scenes.entries()){
    shot.type='comparison';
    shot.title=index===0?'Save in task app':index===2?'Restart task app':'Compare results';
    shot.diagram={type:'comparison',labels:['List: task saved','SQLite: task saved'],control:index===2?'Restart & reload':'Save in both',presses:[12]};
  }
  const result=diversifyEvidenceSurfaces(input);
  assert.equal(result.scenes[0].diagram.surface,'device');
  assert.equal(result.scenes[0].diagram.control,'Save in both');
  assert.equal(result.scenes[1].diagram.surface,undefined);
  assert.equal(result.scenes[2].diagram.surface,'device');
  assert.equal(result.scenes[2].diagram.control,'Restart & reload');
  assert.equal(input.scenes[0].diagram.surface,undefined);
  assert.equal(diversifyEvidenceSurfaces({...input,reelStyle:undefined}).scenes[0].diagram.surface,undefined);
  input.scenes[0].title='Sort a list';
  input.scenes[0].diagram={type:'comparison',labels:['List A','List B'],control:'Sort',presses:[12]};
  assert.equal(diversifyEvidenceSurfaces(input).scenes[0].diagram.surface,undefined);
});
test('a preview result remains readable before a visibly marked replay',()=>{
  const input=structuredClone(demo);
  Object.assign(input,{width:1080,height:1920,reelStyle:'editorial'});
  const shot=input.scenes[0];
  Object.assign(shot,{type:'comparison',title:'Preview • Task tracker',afterTitle:'Replay • Task tracker',titleCue:55});
  shot.diagram={type:'comparison',labels:['Saved task','Server running'],after:['Draft task','Server empty'],cue:55,
    states:[{frame:34,rows:['No tasks','After restart'],accents:['red','blue']},
            {frame:55,rows:['Draft task','Server empty'],accents:['blue','blue']}],surface:'device'};
  const result=holdPreviewOutcome(input);
  assert.equal(result.scenes[0].titleCue,76);
  assert.deepEqual(result.scenes[0].diagram.states.map(state=>state.frame),[34,76]);
  assert.equal(result.scenes[0].diagram.cue,76);
  assert.equal(input.scenes[0].titleCue,55);
  assert.equal(holdPreviewOutcome(result).scenes[0].titleCue,76);
  input.scenes[0].afterTitle='Continue';
  assert.equal(holdPreviewOutcome(input).scenes[0].titleCue,55);
});
test('a late spoken process result earns a hold in its own shot',()=>{
  const input=structuredClone(demo);
  Object.assign(input,{width:1080,height:1920,reelStyle:'editorial'});
  input.scenes=input.scenes.slice(0,2);
  Object.assign(input.scenes[0],{type:'explanation',frames:145,
    words:[{text:'Result',start:4.2,end:145/30}],
    diagram:{type:'flow',labels:['Current policy','Bot answer'],
      setup:{label:'Return window?',frame:5},steps:[
        {label:'Current policy: 14 days',frame:68},
        {label:'Bot answer: 30 days',frame:126}]}});
  Object.assign(input.scenes[1],{type:'comparison',diagram:{type:'comparison',labels:['14 days','30 days']}});
  const held=holdLateFlowOutcome(input);
  assert.equal(held.scenes[0].pauseAfterFrames,12);
  assert.equal(held.scenes[0].frames-held.scenes[0].diagram.steps.at(-1).frame,31);
  assert.equal(held.scenes[1].frames,input.scenes[1].frames);
  assert.deepEqual(holdLateFlowOutcome(held),held);
  input.scenes[1].frames=2100;
  assert.equal(holdLateFlowOutcome(input).scenes[0].pauseAfterFrames,undefined);
});
test('a timed process can show its prior state before the first spoken step',()=>{
  const beat={text:'Check the request, then result',screen:'One request',label:'Request',prop:'steps',
    start_frame:0,end_frame:90,fps:30,camera_mode:'insert',
    words:[{text:'Check',start:0,end:.3},{text:'the',start:.4,end:.6},{text:'request',start:1,end:1.3},{text:'then',start:1.5,end:1.8},{text:'result',start:2,end:2.3}],
    scene:{mode:'single',prop:'steps',setup:{label:'Request pending',word:0},steps:[{label:'Send request',word:2},{label:'Read result',word:4}]}};
  const shot=fromStoryboard([beat]).scenes[0];
  assert.deepEqual(shot.diagram.setup,{label:'Request pending',frame:0});
  assert.equal(shot.diagram.steps[0].frame,30);
  beat.scene.setup.word=4;
  assert.equal(fromStoryboard([beat]).scenes[0].diagram.setup,undefined);
});
test('a replaced pending state does not become a connected causal flow',()=>{
  const beat={text:'A retry waits for a connection',screen:'Retry pending',label:'Retry',prop:'steps',
    start_frame:0,end_frame:120,fps:30,camera_mode:'insert',
    words:['A','retry','waits','for','a','connection'].map((text,i)=>({text,start:i*.4,end:i*.4+.2})),
    scene:{mode:'single',connected:true,setup:{label:'Connection lost',word:0},
      steps:[{label:'Retry queued',word:1},{label:'Waiting for a connection',word:3,replace_previous:true}]}};
  const updated=fromStoryboard([beat]).scenes[0].diagram;
  assert.equal(updated.connected,undefined);
  assert.equal(updated.steps[1].replacePrevious,true);
  beat.scene.steps[1].replace_previous=false;
  const forward=fromStoryboard([beat]).scenes[0].diagram;
  assert.equal(forward.connected,true);
});
test('a visual repair can trade a static diagnostic surface for a measured route',()=>{
  const beat={text:'Match the app request to the local log',screen:'Check both records',label:'Request',
    prop:'phone',start_frame:0,end_frame:120,fps:30,camera_mode:'insert',
    words:['Match','the','app','request','to','the','local','log'].map((text,i)=>
      ({text,start:i*.4,end:i*.4+.2})),
    scene:{mode:'cards',surface:'diagnostic',rows:['App request ID?','Log request ID?']}};
  const original=fromStoryboard([beat]);
  const directed=revise(original,[{shot:0,surface:null,route:{from:'App record',to:'Local log',sendWord:3}}]);
  assert.equal(directed.scenes[0].diagram.surface,undefined);
  assert.equal(directed.scenes[0].diagram.route.from,'App record');
  assert.equal(directed.scenes[0].diagram.route.to,'Local log');
  assert.equal(directed.scenes[0].diagram.route.send,36);
  assert.equal(directed.scenes[0].diagram.route.reply,undefined);
  const withControl=fromStoryboard([{...beat,scene:{...beat.scene,control:'Check'}}]);
  assert.throws(()=>revise(withControl,[{shot:0,surface:null}]),/Remove the control/);
});
test('a plain flow can become a timed process when every new step has a spoken cue',()=>{
  const input=structuredClone(demo);
  const shot=input.scenes[0];
  shot.diagram={type:'flow',labels:['Before','After']};
  shot.words=Array.from({length:6},(_,i)=>({text:'word'+i,start:i*.35,end:i*.35+.2}));
  const fix={shot:0,before:'Expected zero',beforeWord:0,surface:'console',
    stepLabels:['Read input','Check condition','Show result'],stepWords:[1,3,5],
    finalTitle:'Result shown',finalTitleWord:5};
  const revised=revise(input,[fix]).scenes[0];
  const result=revised.diagram;
  assert.deepEqual(result.steps.map(step=>step.label),fix.stepLabels);
  assert.equal(result.surface,'console');
  assert.equal(headingAt(revised,revised.finalTitleCue),'Result shown');
  assert.ok(result.setup.frame<result.steps[0].frame);
  assert.throws(()=>revise(input,[{...fix,stepWords:[1,3]}]));
  assert.equal(input.scenes[0].diagram.steps,undefined);
});
test('voice pickups preserve approved art and retime a changed local clock',()=>{
  const before=plan.parse(demo);
  const current=structuredClone(before);
  current.scenes[0].title='Original setup';
  current.scenes[1].title='Changed line';
  current.scenes[1].frames+=1;
  const result=retainPickupScenes(current,before);
  assert.equal(result.scenes[0].title,before.scenes[0].title);
  assert.equal(result.scenes[1].title,before.scenes[1].title);
  assert.equal(result.scenes[1].frames,current.scenes[1].frames);
  assert.equal(result.scenes[0].captions,undefined);
  assert.equal(current.scenes[0].title,'Original setup');
  current.scenes[0].words=[{text:'New',start:0,end:.2}];
  assert.equal(retainPickupScenes(current,before).scenes[0].title,'Original setup');

  const approved=structuredClone(before);
  approved.scenes[1].words=[{text:'Check',start:.1,end:.3},{text:'both',start:.4,end:.6},{text:'results',start:.8,end:1}];
  approved.scenes[1].diagram={type:'comparison',labels:['zero','missing'],after:['0 → $0','missing'],surface:'device',cue:12};
  const retimed=structuredClone(approved);
  retimed.scenes[1].diagram.surface='receipt';
  retimed.scenes[1].words[1]={text:'both',start:.6,end:.8};
  retimed.scenes[1].words[2]={text:'results',start:1,end:1.2};
  const held=retainPickupScenes(retimed,approved);
  assert.equal(held.scenes[1].diagram.surface,'device');
  assert.equal(held.scenes[1].diagram.cue,18);
  assert.equal(retimed.scenes[1].diagram.surface,'receipt');
});
test('voice pickup retimes a sensor-to-controller label cue',()=>{
  const approved=structuredClone(demo);
  const scene=approved.scenes[0];
  scene.diagram={type:'rotors',labels:['Sensor','Controller'],flight:'tilt',
    afterFlight:'roll',lowSide:'right',labelCue:30,cue:60,levelCue:100};
  const retimed=structuredClone(approved);
  retimed.scenes[0].words=retimed.scenes[0].words.map((word,i)=>i>=4?
    {...word,start:word.start+.2,end:word.end+.2}:word);
  retimed.scenes[0].frames+=6;
  const held=retainPickupScenes(retimed,approved);
  assert.ok(held.scenes[0].diagram.labelCue>=30);
  assert.ok(held.scenes[0].diagram.labelCue<=held.scenes[0].diagram.cue);
});
test('voice pickup moves a poster surprise with the spoken cue',()=>{
  const approved=structuredClone(demo);
  Object.assign(approved,{width:1080,height:1920,reelStyle:'editorial'});
  approved.scenes[0].openingPlate=true;
  approved.scenes[0].posterClue={before:'Clockwise',after:'Backward?',cue:Math.round(approved.scenes[0].words[10].start*30)};
  const retimed=structuredClone(approved);
  retimed.scenes[0].words=retimed.scenes[0].words.map((word,i)=>i>=10?{...word,start:word.start+.2,end:word.end+.2}:word);
  retimed.scenes[0].frames+=6;
  const held=retainPickupScenes(retimed,approved);
  assert.equal(held.scenes[0].posterClue.cue,approved.scenes[0].posterClue.cue+6);
});
test('Reel emphasis follows reliable speech cues and old plans keep their original styling',()=>{
  const beat={start_frame:90,emphasis_words:[0,2,4],words:[{start:3.3},{start:3.5},{start:4}]};
  assert.deepEqual(directEmphasis({frames:60},beat,30).map(t=>Math.round(t*30)),[9,30]);
  assert.deepEqual(directEmphasis({frames:60},{...beat,timing_quality:'estimated'},30),[]);
  assert.equal(plan.parse(demo).reelStyle,undefined);
  assert.throws(()=>plan.parse({...demo,reelStyle:'editorial'}));
});
test('plural acronyms retain the complete spoken time under the original spelling',()=>{
  assert.equal(spokenEnglish('Could AI code do it?'),'Could ay eye code do it?');
  const ai={words:['ay ','eye ','code'],wtimes:[0,120,310],wdurations:[120,190,250]};
  restoreDisplay(ai,'AI code');
  assert.deepEqual(ai.words,['AI','code']);
  assert.deepEqual(ai.wdurations,[310,250]);
  assert.equal(spokenEnglish('IDs, APIs, GPUs.'),'I D S, A P eyez, G P youz.');
  const timing={words:['I ','D ','S,','I ','D ','S.'],wtimes:[10,50,80,120,150,190],wdurations:[40,30,40,30,40,50]};
  restoreDisplay(timing,'IDs, IDs.');
  assert.deepEqual(timing.words,['IDs,','IDs.']);
  assert.deepEqual(timing.wtimes,[10,120]);
  assert.deepEqual(timing.wdurations,[110,120]);
});
test('unpronounceable capital letter groups keep the original code spelling',()=>{
  assert.equal(spokenEnglish('Run SET NX. Then use a URL.'),'Run SET N X. Then use a URL.');
  const timing={words:['N ','X.'],wtimes:[0,140],wdurations:[140,null]};
  restoreDisplay(timing,'NX.');
  assert.deepEqual(timing.words,['NX.']);
  assert.deepEqual(timing.wdurations,[null]);
});
test('same storyboard supports both output sizes and rejects invalid ratios',()=>{
  assert.equal(plan.parse(demo).scenes.reduce((n,s)=>n+s.frames,0),900);
  assert.equal(plan.parse({...demo,width:1080,height:1920}).scenes.length,4);
  assert.throws(()=>plan.parse({...demo,width:1080}));
});
test('only explicitly requested characters are present',()=>{
  const original=[{text:'Explore a network',screen:'Packet route',label:'Network',words:[],prop:'signal',start_frame:0,end_frame:90,camera_mode:'macro'},
    {text:'How it works',screen:'Test',label:'Result',words:[],prop:'none',start_frame:90,end_frame:180,camera_mode:'presenter'}];
  const result=fromStoryboard(original);
  assert.equal(result.scenes[0].character,undefined);
  assert.equal(result.scenes[1].character.id,'bit');
  assert.equal(original[0].scene,undefined);
});
test('mixed presenter direction stages a small guide without replacing approved actors',()=>{
  const original=structuredClone(demo);
  delete original.scenes[1].character;
  const cast=directPresenter(original);
  assert.ok(cast.scenes.every(s=>s.character?.id==='bit'));
  assert.equal(cast.scenes[1].character.guide,true);
  assert.deepEqual(cast.scenes[0].character,plan.parse(original).scenes[0].character);
  assert.deepEqual(cast.scenes[1].diagram,plan.parse(original).scenes[1].diagram);
  assert.equal(original.scenes[1].character,undefined);
  assert.deepEqual(directPresenter(cast),cast);
});
test('mouth motion uses the source clock and clips to the current shot',()=>{
  const beat={start_frame:90,end_frame:150,visemes:[
    {text:'PP',start:2.95,end:3.1},{text:'O',start:3.5,end:3.7},{text:'aa',start:4.9,end:5.1},
    {text:'PP',start:5.1,end:5.4}]};
  const motion=speechMotion(beat,30);
  assert.deepEqual(motion.map(v=>v.shape),['PP','O','aa']);
  assert.equal(motion[0].start,0);
  assert.equal(motion[1].start,.5);
  assert.equal(motion[2].end,2);
  assert.deepEqual(speechMotion({},30),[]);
});
test('reject missing assets and out-of-range action times',()=>{
  const example=structuredClone(demo);
  example.scenes[0].environment='../../tmp';
  assert.throws(()=>plan.parse(example));
  example.scenes[0].environment='lab';
  example.scenes[0].character.cue=example.scenes[0].frames;
  assert.throws(()=>plan.parse(example));
});
test('flight stages use the spoken switch and retain the physical view',()=>{
  const beat={text:'Spin now balance',screen:'Balance',label:'Spin',prop:'quad',start_frame:0,end_frame:90,fps:30,
    camera_mode:'insert',words:[{text:'Spin',start:0,end:.5},{text:'now',start:.5,end:1},{text:'balance',start:1,end:2}],
    scene:{flight:'spin',after_flight:'balanced',switch_word:2}};
  const diagram=fromStoryboard([beat]).scenes[0].diagram;
  assert.equal(diagram.flight,'spin');
  assert.equal(diagram.afterFlight,'balanced');
  assert.equal(diagram.cue,30);
  const slowed=revise(fromStoryboard([beat]),[{shot:0,flight:'spin',afterFlight:'slow',switchWord:1}]);
  assert.equal(slowed.scenes[0].diagram.afterFlight,'slow');
  assert.equal(slowed.scenes[0].diagram.cue,15);
  const boost=revise(fromStoryboard([beat]),[{shot:0,flight:'tilt',afterFlight:'boost',switchWord:1,lowSide:'right'}]);
  assert.equal(boost.scenes[0].diagram.flight,'tilt');
  assert.equal(boost.scenes[0].diagram.afterFlight,'boost');
  assert.equal(boost.scenes[0].diagram.lowSide,'right');
  const missingSide=structuredClone(boost);
  delete missingSide.scenes[0].diagram.lowSide;
  assert.throws(()=>plan.parse(missingSide),/held tilt or boost needs the dipped side/);
  const labeled=revise(slowed,[{shot:0,labels:['Full speed','Lower speed']}]);
  assert.deepEqual(labeled.scenes[0].diagram.labels,['Full speed','Lower speed']);
  const original=fromStoryboard([beat]);
  const testRoll=revise(original,[{shot:0,flight:'gust',afterFlight:'roll',switchWord:0,
    challenge:{word:1,side:'left',answerWord:2}}]);
  assert.deepEqual(testRoll.scenes[0].diagram.challenge,{frame:15,side:'left',answer:30});
  const recovery={cue:20,levelCue:50,challenge:{frame:65,answer:80,side:'left'}};
  const at=f=>rollMotion(recovery,f,100);
  assert.equal(at(20).tilt,12);
  assert.equal(at(50).tilt,0);
  assert.equal(at(50).highlight,null);
  assert.equal(at(65).highlight,null);
  assert.equal(at(80).highlight,'left');
  assert.equal(at(51).right-at(50).right,10);
  assert.equal(at(66).left-at(65).left,10);
  assert.ok(at(21).right-at(20).right>at(50).right-at(49).right);
  assert.equal(at(81).left-at(80).left,16);
  assert.throws(()=>revise(testRoll,[{shot:0,levelWord:1}]),/Level recovery/);
  const motor=revise(testRoll,[{shot:0,afterFlight:'motor',switchWord:1,levelWord:2}]);
  assert.equal(motor.scenes[0].diagram.afterFlight,'motor');
  assert.equal(motor.scenes[0].diagram.levelCue,undefined);
  assert.equal(motor.scenes[0].diagram.challenge,undefined);
  assert.throws(()=>revise(original,[{shot:0,challenge:{word:1,side:'left',answerWord:2}}]));
  assert.equal(revise(original,[{shot:0,flight:'assembly',afterFlight:'lift',diagonalWord:1}]).scenes[0].diagram.diagonalCue,15);
  assert.throws(()=>revise(fromStoryboard([beat]),[{shot:0,flight:'unsupported'}]));
  const assembly=fromStoryboard([beat]);
  assembly.scenes[0].diagram.flight='assembly';
  delete assembly.scenes[0].diagram.afterFlight;
  assembly.scenes[0].diagram.cue=0;
  assembly.scenes[0].diagram.diagonalCue=45;
  assert.equal(plan.parse(assembly).scenes[0].diagram.diagonalCue,45);
  beat.scene.switch_word=99;
  assert.equal(fromStoryboard([beat]).scenes[0].diagram.afterFlight,undefined);
});
test('first-shot focus preserves the original title and is limited to Reels',()=>{
  const reel=plan.parse({...demo,width:1080,height:1920});
  const focus='Which test would catch this?';
  const next=revise(reel,[{shot:0,openingFocus:focus}]);
  assert.equal(next.scenes[0].openingFocus,focus);
  assert.equal(next.scenes[0].title,reel.scenes[0].title);
  assert.equal(reel.scenes[0].openingFocus,undefined);
  assert.throws(()=>revise(reel,[{shot:1,openingFocus:focus}]));
  assert.throws(()=>revise(demo,[{shot:0,openingFocus:focus}]));
  assert.throws(()=>revise(reel,[{shot:0,openingFocus:'Too long '.repeat(5)}]));
  assert.throws(()=>revise(reel,[{shot:0,openingFocus:'A\nB'}]));
});
test('controls and outcomes follow measured word times in the new format',()=>{
  const beat={text:'Save it twice',screen:'One save',label:'Save',start_frame:90,end_frame:180,fps:30,
    camera_mode:'wide',scene:{mode:'cards',control:'Save',icon:'book',pulse_words:[0,1],after_screen:'Only one copy',
      accents:['blue','gold'],accents_after:['mint','mint'],
      rows:['Book','Saving'],rows_after:['Book','Saved'],change_word:2},
    words:[{text:'Save',start:3,end:3.3},{text:'it',start:3.4,end:3.7},{text:'twice',start:4,end:4.6}]};
  const scene=fromStoryboard([beat],'Why did the file save twice?').scenes[0];
  assert.equal(scene.title,'Why did the file save twice?');
  assert.equal(scene.afterTitle,'Only one copy');
  const result=scene.diagram;
  assert.equal(revise(fromStoryboard([beat]),[{shot:0,surface:'metrics'}]).scenes[0].diagram.surface,'device');
  const plain=fromStoryboard([{...beat,scene:{...beat.scene,control:undefined,pulse_words:[]}}]);
  const chart=revise(plain,[{shot:0,surface:'metrics'}]);
  assert.equal(chart.scenes[0].diagram.icon,undefined);
  plain.scenes[0].diagram.route={from:'Phone',to:'Service',send:5,reply:20,lost:false};
  const withoutRoute=revise(plain,[{shot:0,route:null,surface:'timeline'}]);
  assert.equal(withoutRoute.scenes[0].diagram.route,undefined);
  assert.equal(withoutRoute.scenes[0].diagram.surface,'timeline');
  assert.equal(plain.scenes[0].diagram.icon,'book');
  assert.deepEqual(result.afterAccents,beat.scene.accents_after);
  assert.deepEqual(result.presses,[0,12]);
  const disabled=revise(fromStoryboard([beat]),[{shot:0,controlDisabled:true}]);
  assert.deepEqual(disabled.scenes[0].diagram.presses,[]);
  assert.equal(disabled.scenes[0].diagram.controlDisabled,true);
  disabled.scenes[0].diagram.presses=[12];
  assert.throws(()=>plan.parse(disabled),/disabled control/);
  const gated=fromStoryboard([{...beat,scene:{...beat.scene,pulse_words:[1]}}]);
  assert.equal(revise(gated,[{shot:0,enableWord:1}]).scenes[0].diagram.enableCue,12);
  assert.throws(()=>revise(gated,[{shot:0,enableWord:2}]),/enabled before/);
  assert.equal(result.cue,30);
  assert.deepEqual(result.after,beat.scene.rows_after);
  const original=fromStoryboard([beat],'Why did the file save twice?');
  const revision=revise(original,[{shot:0,after:['Book','One copy'],changeWord:2}]);
  assert.deepEqual(revision.scenes[0].words,original.scenes[0].words);
  assert.deepEqual(revision.scenes[0].diagram.after,['Book','One copy']);
  assert.deepEqual(original.scenes[0].diagram.after,['Book','Saved']);
  assert.throws(()=>revise(original,[{shot:0,changeWord:0}]),/before action/);
  assert.throws(()=>revise(original,[{shot:0,frames:30}]),/contract/);
  const independent=revise(original,[{shot:0,afterTitle:'Saved once',titleWord:2,changeWord:1}]);
  assert.equal(independent.scenes[0].diagram.cue,12);
  assert.equal(independent.scenes[0].titleCue,30);
  assert.equal(fromStoryboard([{...beat,timing_quality:'estimated'}]).scenes[0].wordHighlights,false);
});
test('legacy 24fps storyboards use absolute boundaries to avoid cumulative drift',()=>{
  const fixture=JSON.parse(readFileSync(new URL('../../fixture/storyboard.json',import.meta.url)));
  const converted=fromStoryboard(fixture);
  assert.equal(converted.scenes.reduce((n,s)=>n+s.frames,0),Math.round(fixture.at(-1).end_frame*30/24));
  assert.equal(converted.scenes.length,fixture.length);
});
test('an intermediate result may precede a press while the completed state follows it',()=>{
  const story=fromStoryboard([{
    text:'Prepare, send, confirm, count',screen:'Before',label:'Send',fps:30,start_frame:0,end_frame:150,
    camera_mode:'insert',scene:{mode:'cards',control:'Send',pulse_words:[1],rows:['Pending','Ready'],
      rows_after:['Pending','Done'],change_word:2},
    words:['Prepare','send','confirm','count'].map((text,i)=>({text,start:i+.12,end:i+.5}))
  }]);
  const next=revise(story,[{shot:0,after:['Prepared','Ready'],changeWord:0,afterAccents:['mint','neutral'],
    final:['Prepared','Done'],finalWord:2,finalAccents:['mint','mint'],afterTitle:'One confirmed',titleWord:3}]);
  const {diagram,titleCue}=next.scenes[0];
  const staged=revise(next,[{shot:0,titleWord:1,finalTitle:'Checked',finalTitleWord:3}]).scenes[0];
  assert.deepEqual([33,34,93,94].map(f=>headingAt(staged,f)),[staged.title,'One confirmed','One confirmed','Checked']);
  assert.throws(()=>revise(next,[{shot:0,finalTitle:'Checked',finalTitleWord:1}]),/Invalid final heading/);
  assert.deepEqual([diagram.cue,diagram.presses[0],diagram.finalCue,titleCue],[4,34,64,94]);
  assert.deepEqual(diagram.finalAccents,['mint','mint']);
  assert.throws(()=>revise(next,[{shot:0,finalWord:0}]),/before action/);
});
test('emphasis after a result can time a separate headline without moving the result',()=>{
  const story=fromStoryboard([{text:'Count alert',screen:'Numbers',label:'Check',start_frame:0,end_frame:90,fps:30,
    camera_mode:'insert',scene:{mode:'cards',rows:['Before','Pending'],rows_after:['Before','After'],
      change_word:0,pulse_words:[0,1],switch_word:1,after_screen:'Warning'},
    words:[{text:'Count',start:.1,end:.5},{text:'alert',start:1,end:1.4}]}]);
  assert.equal(story.scenes[0].titleCue,30);
  const scene=revise(story,[{shot:0,after:['Before','After result']}]).scenes[0];
  assert.equal(scene.diagram.cue,3);
  assert.equal(scene.titleCue,30);
});
test('a later label change retains the last explicit outcome color unless superseded',()=>{
  const d={before:['Setup','Value'],beforeCue:5,cue:10,afterAccents:['neutral','red'],finalCue:20,final:['New','Value']};
  assert.equal(comparisonAccents(d,0),undefined);
  assert.deepEqual(comparisonAccents({...d,beforeAccents:['neutral','neutral']},0),['neutral','neutral']);
  assert.equal(comparisonAccents({...d,beforeAccents:['neutral','neutral']},5),undefined);
  assert.equal(comparisonAccents(d,10)[1],'red');
  assert.equal(comparisonAccents(d,20)[1],'red');
  assert.equal(comparisonAccents({...d,finalAccents:['neutral','mint']},20)[1],'mint');
});
test('comparison identity markers survive state changes independently of row fills',()=>{
  const beat={text:'Ready done',screen:'Results',label:'Results',start_frame:0,end_frame:90,fps:30,
    camera_mode:'insert',scene:{mode:'cards',rows:['First','Second'],rows_after:['First','Complete'],change_word:1,
      identifiers:['blue','gold'],accents_after:['mint','mint']},
    words:[{text:'Ready',start:.1,end:.5},{text:'done',start:1,end:1.4}]};
  const base=fromStoryboard([beat]);
  const diagram=revise(base,[{shot:0,afterIdentifiers:['blue','green']}]).scenes[0].diagram;
  assert.deepEqual(diagram.identifiers,['blue','gold']);
  assert.deepEqual(diagram.afterIdentifiers,['blue','green']);
  assert.deepEqual(diagram.afterAccents,['mint','mint']);
});
test('a flow label repair preserves the original reveal timing and validates the step count',()=>{
  const base=fromStoryboard([{text:'Collect compare',screen:'Check',label:'Result',camera_mode:'insert',prop:'phone',
    start_frame:0,end_frame:90,fps:30,words:[{text:'Collect',start:.2,end:.6},{text:'compare',start:1.5,end:2}],
    scene:{steps:[{label:'Data',word:0},{label:'Rate',word:1}]}}]);
  const next=revise(base,[{shot:0,stepLabels:['Collect samples','Compare rates']}]);
  assert.deepEqual(next.scenes[0].diagram.steps,[{label:'Collect samples',frame:6},{label:'Compare rates',frame:45}]);
  assert.throws(()=>revise(base,[{shot:0,stepLabels:['One']}]),/step count/);
  const longer=revise(base,[{shot:0,stepLabels:['Compare the same input conditions','Compare rates']}]);
  assert.equal(longer.scenes[0].diagram.steps[0].frame,6);
  assert.throws(()=>revise(base,[{shot:0,stepLabels:['A'.repeat(37),'Compare rates']}]));
});
test('a timed worksheet can keep every unanswered step neutral',()=>{
  const base=structuredClone(demo);
  base.scenes[0].diagram={type:'flow',labels:['Diagnose','Change','Verify'],steps:[
    {label:'Diagnose',frame:10},{label:'Change',frame:30},{label:'Verify',frame:50}]};
  const fixed=revise(base,[{shot:0,accents:['neutral','neutral','neutral']}]);
  assert.deepEqual(fixed.scenes[0].diagram.accents,['neutral','neutral','neutral']);
  assert.deepEqual(fixed.scenes[0].diagram.steps,base.scenes[0].diagram.steps);
  assert.throws(()=>revise(base,[{shot:0,accents:['neutral','neutral']}]),/one accent per/);
  const surfaced=revise(base,[{shot:0,surface:'document'}]);
  assert.equal(surfaced.scenes[0].diagram.surface,'document');
});
test('question-only flows become neutral worksheets without filler',()=>{
  const base=structuredClone(demo);
  base.scenes[0].diagram={type:'flow',labels:['What failed? _____','What changed? _____'],steps:[
    {label:'What failed? _____',frame:10},{label:'What changed? _____',frame:30}]};
  const worksheet=normalizeWorksheets(base);
  assert.equal(worksheet.scenes[0].diagram.purpose,'worksheet');
  assert.deepEqual(worksheet.scenes[0].diagram.labels,['What failed?','What changed?']);
  assert.deepEqual(worksheet.scenes[0].diagram.accents,['neutral','neutral']);
  assert.throws(()=>plan.parse({...worksheet,scenes:[{...worksheet.scenes[0],diagram:{
    ...worksheet.scenes[0].diagram,accents:['green','neutral']}}]}),/neutral prompts/);
  base.scenes[0].diagram.steps[1].label='Show the result';
  assert.equal(normalizeWorksheets(base).scenes[0].diagram.purpose,undefined);
});
test('a lost response follows the actual send and does not overwrite the saved record',()=>{
  const beat={text:'Send save lose',screen:'Transmission',label:'Status',camera_mode:'insert',prop:'phone',
    start_frame:30,end_frame:150,fps:30,
    words:['Send','save','lose'].map((text,i)=>({text,start:1+i,end:1.5+i})),
    scene:{mode:'cards',rows:['Waiting','Pending'],rows_after:['Saved','Waiting'],change_word:1,
      route:{from:'Phone',to:'Server',send_word:0,reply_word:2,lost:true}}};
  const base=fromStoryboard([beat]);
  assert.deepEqual(base.scenes[0].diagram.route,{from:'Phone',to:'Server',send:0,reply:60,lost:true});
  const change=revise(base,[{shot:0,environment:'workspace',route:{from:'Client',to:'Service',sendWord:0,replyWord:2,lost:true}}]);
  assert.equal(change.scenes[0].environment,'workspace');
  assert.deepEqual(change.scenes[0].diagram.after,base.scenes[0].diagram.after);
  assert.throws(()=>revise(base,[{shot:0,route:{from:'Client',to:'Service',sendWord:2,replyWord:0}}]),/Invalid transmission timing/);
  const route={from:'Client',to:'Service',sendWord:0,replyStartWord:1,arrivalAtCut:true};
  const scene=revise(base,[{shot:0,route}]).scenes[0];
  const changed=scene.diagram.route;
  assert.equal(changed.reply,scene.frames-1);
  const tied=revise(base,[{shot:0,changeWord:2,route:{from:'App',to:'API',sendWord:0,replyWord:2}}]);
  const earlier=revise(tied,[{shot:0,changeWord:1}]).scenes[0];
  assert.equal(earlier.diagram.route.reply,earlier.diagram.cue);
  assert.equal(earlier.diagram.route.reply,30);
  assert.equal(revise(base,[{shot:0,changeWord:2}]).scenes[0].diagram.route.reply,60);
  const staged=revise(tied,[{shot:0,after:['Queued','Pending'],changeWord:1,
    final:['Saved','Done'],finalWord:2}]).scenes[0].diagram;
  assert.equal(staged.cue,30);
  assert.equal(staged.route.reply,staged.finalCue);
  assert.equal(staged.route.reply,60);
  assert.equal(transmissionAt(changed,changed.replyStart-1).returning,false);
  assert.equal(transmissionAt(changed,changed.replyStart).progress,0);
  assert.equal(transmissionAt(changed,changed.replyStart).returning,true);
  assert.ok(transmissionAt(changed,changed.reply-1).progress<1);
  assert.equal(transmissionAt(changed,changed.reply).progress,1);
  assert.throws(()=>revise(base,[{shot:0,route:{...route,replyStartWord:0}}]),/Invalid transmission timing/);
  assert.throws(()=>revise(base,[{shot:0,route:{...route,replyWord:2}}]),/cut arrival/);
});
test('a response reaches its endpoint on the spoken result, even for a short exchange',()=>{
  for(const reply of [4,100]){
    const route={send:2,reply};
    assert.equal(transmissionAt(route,1).visible,false);
    assert.equal(transmissionAt(route,2).progress,0);
    assert.ok(transmissionAt(route,reply-1).progress<1);
    assert.deepEqual(transmissionAt(route,reply),{visible:true,returning:true,progress:1,lost:false});
    assert.equal(transmissionAt({...route,lost:true},reply).lost,true);
  }
});
test('a measured invitation waits for the action and an estimated one retains its original timing',()=>{
  const closing={frames:100,invitation:{app:'Example',hook:'Try it?',language:'english'},
    words:[{text:'Try',start:.1,end:.4},{text:'Download',start:1.54,end:1.9}]};
  const estimated=structuredClone(closing);
  timeInvitation(closing);
  assert.equal(closing.invitation.cue,46);
  timeInvitation({...estimated,wordHighlights:false});
  assert.equal(estimated.invitation.cue,undefined);
});
test('invitation is opt-in and confined to the closing presenter shot',()=>{
  const b={text:'Try it',screen:'App',label:'Try',camera_mode:'presenter',start_frame:0,end_frame:90,words:[]};
  const invitation={app:'Example',language:'hinglish',hook:'Khud try karoge?'};
  const episode=fromStoryboard([{...b,invitation},{...b,start_frame:90,end_frame:180,invitation}]);
  assert.equal(episode.scenes[0].invitation,undefined);
  assert.deepEqual(episode.scenes[1].invitation,invitation);
  const result=revise(episode,[{shot:1,invitation:{hook:'What will you test?'}}]);
  assert.deepEqual(result.scenes[1].invitation,{...invitation,hook:'What will you test?'});
  const heading=revise(episode,[{shot:1,title:'What will you\ntest?'}]);
  assert.equal(heading.scenes[1].invitation.hook,'What will you test?');
  assert.equal(heading.scenes[1].title,episode.scenes[1].title);
  assert.throws(()=>revise(episode,[{shot:1,title:'A'.repeat(45)}]));
  assert.throws(()=>revise(episode,[{shot:1,invitation:{hook:'Try now',app:'Different'}}]),/Only the invitation hook/);
  assert.throws(()=>revise(episode,[{shot:0,invitation:{hook:'New'}}]),/Only the invitation hook/);
  assert.equal(fromStoryboard([b]).scenes[0].invitation,undefined);
});
test('approved caption groups stay together in scene-local time',()=>{
  const start=demo.scenes[0].frames/30;
  const words=[{text:'Order',start:start+.5,end:start+.7},{text:'ID?',start:start+.7,end:start+1}];
  const result=attachCaptions(demo,[{start:start+.5,end:start+1,words}]);
  assert.equal(result.scenes[0].captions,undefined);
  assert.equal(result.scenes[1].captions[0].words.length,2);
  assert.equal(result.scenes[1].captions[0].start,.5);
});
test('a visual pause keeps the next spoken caption at the next scene start',()=>{
  const source={...demo,scenes:[structuredClone(demo.scenes[0]),structuredClone(demo.scenes[1])]};
  const boundary=source.scenes[0].frames/30;
  source.scenes[0].frames+=12;
  source.scenes[0].pauseAfterFrames=12;
  source.scenes[1].captions=[{start:.1,end:.4,words:[{text:'stale',start:.1,end:.4}]}];
  const cues=[
    {start:boundary-.4,end:boundary,words:[{text:'Before',start:boundary-.4,end:boundary}]},
    {start:boundary+.02,end:boundary+.6,words:[{text:'After',start:boundary+.02,end:boundary+.6}]},
  ];
  const aligned=attachCaptions(source,shiftCuesForPauses(source,cues));
  assert.deepEqual(aligned.scenes[0].captions.map(c=>c.words[0].text),['Before']);
  assert.deepEqual(aligned.scenes[1].captions.map(c=>c.words[0].text),['After']);
  assert.ok(Math.abs(aligned.scenes[1].captions[0].start-.02)<.001);
  assert.equal(aligned.scenes[0].captions[0].end,boundary);
});
test('a caption crossing a scene cut retains words on both sides',()=>{
  const source={...demo,scenes:[structuredClone(demo.scenes[0]),structuredClone(demo.scenes[1])]};
  const boundary=source.scenes[0].frames/30;
  const cues=[{start:boundary-.2,end:boundary+.5,words:[
    {text:'First',start:boundary-.2,end:boundary-.01},
    {text:'Second',start:boundary+.01,end:boundary+.5},
  ]}];
  const aligned=attachCaptions(source,cues);
  assert.equal(aligned.scenes[0].captions[0].words[0].text,'First');
  assert.equal(aligned.scenes[1].captions[0].words[0].text,'Second');
  assert.ok(aligned.scenes[1].captions[0].start>=0);
});
test('simultaneous records read as a comparison from frame zero, even on one prop',()=>{
  const beat={screen:'Same request',label:'Load',text:'Try again',prop:'phone',camera_mode:'insert',
    fps:30,start_frame:0,end_frame:75,words:[{text:'Try',start:.2,end:.7},{text:'again',start:.7,end:1}],
    scene:{mode:'single',rows:['Before','After']}};
  const result=fromStoryboard([beat]).scenes[0].diagram;
  assert.equal(result.type,'comparison');
  assert.equal(result.layout,'pair');
  assert.deepEqual(result.labels,beat.scene.rows);
  const old=fromStoryboard([beat]);
  old.scenes[0].diagram={type:'flow',labels:beat.scene.rows};
  const updated=revise(old,[{shot:0,sideBySide:true,accents:['mint','red']}]);
  assert.equal(updated.scenes[0].diagram.layout,'pair');
  assert.equal(old.scenes[0].diagram.type,'flow');
  const restored=revise(old,[{shot:0,labels:['Saved','Waiting'],after:['Saved','Completed'],changeWord:1}]);
  assert.equal(restored.scenes[0].diagram.layout,'pair');
  assert.equal(restored.scenes[0].diagram.cue,Math.round(old.scenes[0].words[1].start*30));
  beat.scene.steps=[{label:'Try',word:0},{label:'Again',word:1}];
  assert.equal(fromStoryboard([beat]).scenes[0].diagram.type,'flow');
  assert.throws(()=>revise(fromStoryboard([beat]),[{shot:0,sideBySide:true}]));
});
test('process diagrams use the actual word onsets and retain legacy fallback',()=>{
  const beat={text:'Send receive confirm',screen:'A process',label:'Action',camera_mode:'insert',prop:'phone',
    fps:30,start_frame:90,end_frame:240,
    words:['Send','receive','confirm'].map((text,i)=>({text,start:3.1+i,end:3.5+i})),
    scene:{mode:'single',steps:['Send','Receive','Confirm'].map((label,word)=>({label,word}))}};
  const original=fromStoryboard([beat]);
  const diagram=original.scenes[0].diagram;
  assert.deepEqual(diagram.steps.map(step=>step.frame),[3,33,63]);
  const fork=revise(original,[{shot:0,branch:true,stepLabels:['Can it run?','Yes','No'],accents:['mint','red']}]);
  assert.deepEqual(fork.scenes[0].diagram.accents,['mint','red']);
  assert.deepEqual(revise(fork,[{shot:0,stepAccents:['neutral','red','red']}]).scenes[0].diagram.accents,['red','red']);
  assert.throws(()=>revise(fork,[{shot:0,stepAccents:['red','red','red']}]));
  assert.throws(()=>revise(original,[{shot:0,branch:true,accents:['red']}]));
  assert.equal(fork.scenes[0].diagram.branch,true);
  assert.deepEqual(fork.scenes[0].diagram.steps.map(step=>step.frame),[3,33,63]);
  assert.equal(diagram.branch,undefined);
  assert.equal(fromStoryboard([{...beat,scene:{...beat.scene,branch:true}}]).scenes[0].diagram.branch,true);
  assert.throws(()=>revise({...original,scenes:[{...original.scenes[0],diagram:{...diagram,steps:diagram.steps.slice(0,2)}}]},[{shot:0,branch:true}]));
  const extra=structuredClone(original);
  extra.scenes[0].words.push({text:'Done',start:4,end:4.2});
  const moved=revise(extra,[{shot:0,stepWords:[0,1,3],stepLabels:['Send','Receive','Done']}]);
  assert.deepEqual(moved.scenes[0].diagram.steps.map(step=>step.frame),[3,33,120]);
  assert.equal(moved.scenes[0].diagram.steps.at(-1).label,'Done');
  const setup=revise(extra,[{shot:0,before:'Old state',beforeWord:0,stepWords:[1,2,3]}]);
  assert.deepEqual(setup.scenes[0].diagram.setup,{label:'Old state',frame:3});
  assert.equal(revise(setup,[{shot:0,branch:true}]).scenes[0].diagram.setup.label,'Old state');
  assert.deepEqual(revise(extra,[{shot:0,before:['Old state'],beforeWord:0,stepWords:[1,2,3]}]).scenes[0].diagram.setup,setup.scenes[0].diagram.setup);
  assert.throws(()=>revise(extra,[{shot:0,before:['One','Two'],beforeWord:0,stepWords:[1,2,3]}]),/one setup label/);
  assert.throws(()=>revise(original,[{shot:0,before:'Too late',beforeWord:0}]),/setup must precede/);
  assert.throws(()=>revise(original,[{shot:0,before:'Ignored'}]),/one setup label/);
  assert.equal(revise(setup,[{shot:0,before:null}]).scenes[0].diagram.setup,undefined);
  assert.equal(extra.scenes[0].diagram.steps.at(-1).frame,63);
  assert.throws(()=>revise(original,[{shot:0,stepWords:[1,1,2]}]),/Invalid flow sequence/);
  assert.throws(()=>revise(original,[{shot:0,stepWords:[0,2]}]),/Invalid flow cue count/);
  assert.throws(()=>revise(original,[{shot:0,stepWords:[0,1,4]}]),/Invalid word index/);
  beat.scene.steps[1].word=0;
  assert.equal(fromStoryboard([beat]).scenes[0].diagram.steps,undefined);
  beat.scene.steps[1].word=99;
  assert.equal(fromStoryboard([beat]).scenes[0].diagram.steps,undefined);
});

test('recovery and subsequent challenges use physical sides',()=>{
  for(const lowSide of ['left','right'])for(const side of ['left','right']){
    const d={cue:20,levelCue:50,lowSide,challenge:{frame:65,answer:80,side}};
    const at=f=>rollMotion(d,f,100);
    const high=lowSide==='left'?'right':'left';
    assert.equal(at(21).highlight,lowSide);
    assert.ok(at(21)[lowSide]-at(20)[lowSide]>10);
    assert.ok(at(21)[high]-at(20)[high]<10);
    assert.equal(at(65).highlight,null);
    assert.equal(at(81).highlight,side);
    assert.equal(at(81)[side]-at(80)[side],16);
    const other=side==='left'?'right':'left';
    assert.equal(at(81)[other]-at(80)[other],4);
  }
});

test('controller changes both motor pairs before the body begins recovering',()=>{
  const d={flight:'controller',cue:40,levelCue:70,lowSide:'left'};
  const a=rollMotion(d,10,100),b=rollMotion(d,11,100);
  assert.equal(b.left-a.left,16);
  assert.equal(b.right-a.right,4);
  const c=rollMotion(d,40,100),e=rollMotion(d,41,100);
  assert.ok(e.left-c.left>10&&e.left-c.left<=16);
  assert.ok(e.right-c.right<10&&e.right-c.right>=4);
});

test('a measured level cue still has a visible dip on the preceding frame',()=>{
  const motion={flight:'tilt',cue:134,levelCue:156,lowSide:'left'};
  assert.ok(rollMotion(motion,155,189).tilt>=3);
  assert.equal(rollMotion(motion,156,189).tilt,0);
  assert.equal(rollMotion(motion,156,189).level,true);
});

test('measured controller words stage low-side acceleration before high-side slowdown',()=>{
  const d={flight:'controller',cue:40,levelCue:70,lowSide:'left',speedCue:5,slowCue:25};
  const at=f=>rollMotion(d,f,100);
  assert.equal(at(4).left-at(3).left,10);
  assert.equal(at(6).left-at(5).left,16);
  assert.equal(at(24).right-at(23).right,10);
  assert.equal(at(26).right-at(25).right,4);
  assert.ok(at(41).left-at(40).left>10);
  assert.ok(at(41).right-at(40).right<10);
});

test('a named actor can take the stage before its physical action begins',()=>{
  const source=structuredClone(demo);
  const scene=source.scenes[0];
  scene.diagram={type:'rotors',labels:['Sensor','Controller'],flight:'tilt',
    afterFlight:'roll',lowSide:'right',cue:60,levelCue:110};
  scene.words=[{text:'Sensor',start:0,end:.3},{text:'Controller',start:1,end:1.3},
    {text:'adjusts',start:2,end:2.3}];
  const changed=revise(source,[{shot:0,labelWord:1,switchWord:2}]);
  assert.equal(changed.scenes[0].diagram.labelCue,30);
  assert.equal(changed.scenes[0].diagram.cue,60);
  assert.throws(()=>revise(source,[{shot:0,labelWord:2,switchWord:1}]),
    /stage label must precede/);
});

test('a roll result can wait until the last comparison word finishes',()=>{
  const source=structuredClone(demo);
  const scene=source.scenes[0];
  scene.diagram={type:'rotors',labels:['Correction','Level'],flight:'tilt',
    afterFlight:'roll',lowSide:'right',cue:30,levelCue:70};
  scene.words=[{text:'The',start:0,end:.2},{text:'right',start:1,end:1.3},
    {text:'pair',start:2,end:2.4}];
  const repaired=revise(source,[{shot:0,levelAfterWord:2}]);
  assert.equal(repaired.scenes[0].diagram.levelCue,73);
  assert.throws(()=>revise(source,[{shot:0,levelAfterWord:7}]),/completed-word level cue/);
  const crowded=structuredClone(source);
  crowded.scenes[0].words[2]={text:'pair',start:3.9,end:4.6};
  assert.throws(()=>revise(crowded,[{shot:0,levelAfterWord:2}]),/readable level hold/);
});

test('a post-line pause gives a physical result time to move and hold',()=>{
  const source=structuredClone(demo);
  const scene=source.scenes[0];
  scene.frames=153;
  scene.diagram={type:'rotors',labels:['Watch the edge','Recovery'],flight:'gust',lowSide:'right',cue:0};
  scene.words=[{text:'Watch',start:.1,end:.4},{text:'sideways.',start:4.3,end:5.1}];
  const fixed=revise(source,[{shot:0,afterFlight:'roll',pauseFrames:24,
    switchAfterWord:1,levelDelayFrames:12}]).scenes[0];
  assert.equal(fixed.frames,177);
  assert.equal(fixed.pauseAfterFrames,24);
  assert.equal(fixed.diagram.cue,154);
  assert.equal(fixed.diagram.levelCue,166);
  assert.equal(rollMotion(fixed.diagram,166,fixed.frames).level,true);
  assert.throws(()=>revise(source,[{shot:0,afterFlight:'roll',pauseFrames:12,
    switchAfterWord:1,levelDelayFrames:12}]),/readable level hold/);
  const continuation=structuredClone(source);
  continuation.scenes[1].diagram={type:'rotors',labels:['Test','At the dip'],
    flight:'tilt',lowSide:'right',cue:0};
  assert.throws(()=>revise(continuation,[{shot:0,afterFlight:'roll',pauseFrames:21,
    switchAfterWord:1,levelDelayFrames:10}]),/same dipped-state test/);
});

test('motor action precedes the visible body rise without early acceleration',()=>{
  const source=structuredClone(demo);
  const scene=source.scenes[0];
  scene.diagram={type:'rotors',labels:['Watch the tilt','Correction'],flight:'controller',
    afterFlight:'roll',lowSide:'right',cue:60,levelCue:100};
  scene.words=[{text:'Watch',start:0,end:.2},{text:'pushes',start:1,end:1.3},
    {text:'rise',start:2,end:2.3}];
  const changed=revise(source,[{shot:0,actionWord:1,switchWord:2}]);
  const d=changed.scenes[0].diagram;
  assert.equal(d.actionCue,30);
  assert.equal(d.cue,60);
  assert.equal(rollMotion(d,29,scene.frames).right-rollMotion(d,28,scene.frames).right,10);
  assert.equal(rollMotion(d,31,scene.frames).right-rollMotion(d,30,scene.frames).right,16);
  assert.throws(()=>revise(source,[{shot:0,actionWord:2,switchWord:1}]),/action must precede/);
});
