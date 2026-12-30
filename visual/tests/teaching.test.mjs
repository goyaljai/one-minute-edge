import {test} from 'node:test';
import assert from 'node:assert/strict';
import {teachingVisual,prepareTeaching,matrixMetrics,pathState,teachingControlState} from '../teaching.mjs';
import {plan,fromStoryboard} from '../plan.mjs';
import {revise} from '../repair.mjs';
const path={kind:'request-path',from:'App',via:'Cache',to:'Origin',mode:'bypass',action:10,send:30,result:60};
const film={version:1,fps:30,width:1080,height:1920,scenes:[{type:'explanation',frames:120,environment:'workspace',reason:'Inspect a path',camera:'locked',title:'Which path?',words:[{text:'Bypass',start:.3,end:.7},{text:'send',start:1,end:1.3}],diagram:{type:'comparison',labels:['Waiting','Cache'],surface:'device',control:'Send',presses:[30]}}]};
test('path excludes only at action and receives only at result',()=>{assert.equal(pathState(path,9).excluded,false);assert.equal(pathState(path,10).excluded,true);assert.equal(pathState(path,29).sending,false);assert.equal(pathState(path,59).complete,false);assert.equal(pathState(path,60).complete,true);assert.equal(pathState({...path,result:undefined},100).complete,false);});
test('matrix handles imbalance and absent positive class honestly',()=>{assert.deepEqual(matrixMetrics({tp:0,fn:5,fp:0,tn:95}),{total:100,accuracy:.95,recall:0});assert.equal(matrixMetrics({tp:0,fn:0,fp:0,tn:95}).recall,null);assert.throws(()=>teachingVisual.parse({kind:'confusion-matrix',positive:'A',negative:'B',tp:0,fn:0,fp:0,tn:0,reveal:0}));});
test('trace rejects spans beyond the time axis',()=>{assert.throws(()=>teachingVisual.parse({kind:'performance-trace',unit:'ms',total:100,lanes:[{label:'Work',start:90,duration:20}],reveal:0}));});
test('word cues are resolved and invalid order or outside-scene cues rejected',()=>{assert.equal(prepareTeaching({...path,action:undefined,actionWord:0},()=>9).action,9);assert.throws(()=>teachingVisual.parse({...path,send:3}));assert.throws(()=>plan.parse({...film,scenes:[{...film.scenes[0],diagram:{type:'network',teaching:{...path,result:125}}}]}));});
test('teaching repair retains measured control without mutating original',()=>{const changed=revise(film,[{shot:0,teaching:path}]);assert.equal(changed.scenes[0].diagram.control,'Send');assert.deepEqual(changed.scenes[0].diagram.presses,[30]);assert.equal(changed.scenes[0].diagram.surface,undefined);assert.equal(film.scenes[0].diagram.surface,'device');});
test('director scene is carried through the real storyboard adapter',()=>{const b={fps:30,start_frame:0,end_frame:120,text:'Bypass then send',screen:'Inspect path',label:'Path',prop:'phone',camera_mode:'wide',words:[{text:'Bypass',start:.3,end:.7},{text:'send',start:1,end:1.3}],scene:{teaching:{...path,action:undefined,send:undefined,result:undefined,actionWord:0,sendWord:1}}};const p=fromStoryboard([b],'Inspect path');assert.equal(p.scenes[0].diagram.teaching.send,30);});

test('controls preserve disabled, enabled and spent states',()=>{
 const d={controlDisabled:true,enableCue:20,presses:[30],disableAfterLastPress:true};
 assert.deepEqual(teachingControlState(d,19),{disabled:true,pressed:false});
 assert.deepEqual(teachingControlState(d,30),{disabled:false,pressed:true});
 assert.deepEqual(teachingControlState(d,38),{disabled:true,pressed:false});
});
test('teaching cannot be hidden behind a cover or invitation',()=>{
 for(const extra of [{openingPlate:true},{invitation:{app:'App',hook:'More?',language:'english'}}])
 assert.throws(()=>plan.parse({...film,scenes:[{...film.scenes[0],...extra,diagram:{type:'network',teaching:path}}]}));
});

test('inspection gives immediate feedback before data moves',()=>{
 assert.equal(pathState(path,9).prepared,false);
 assert.equal(pathState(path,10).prepared,true);
 assert.equal(pathState(path,10).sending,false);
 assert.equal(pathState({...path,mode:'via'},29).prepared,true);
 assert.equal(pathState({...path,mode:'via'},29).complete,false);
});

test('a sent packet can arrive without claiming an unobserved response',()=>{
 const pending={...path,result:undefined};
 assert.equal(pathState(pending,59).awaiting,false);
 assert.equal(pathState(pending,60).awaiting,true);
 assert.equal(pathState(pending,60).complete,false);
 assert.equal(pathState(path,60).complete,true);
 assert.equal(pathState(path,60).awaiting,false);
});
