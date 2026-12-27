import {readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {plan} from './plan.mjs';

export function revise(original, repairs) {
  const revised=plan.parse(original);
  if(!Array.isArray(repairs)||!repairs.length||repairs.length>revised.scenes.length) throw Error('Invalid repair count');
  const seen=new Set();
  for(const fix of repairs) {
    const scene=revised.scenes[fix.shot];
    if(!Number.isInteger(fix.shot)||!scene||seen.has(fix.shot)) throw Error('Invalid repair target');
    seen.add(fix.shot);
    const allowed=['shot','title','afterTitle','labels','after','final','finalWord','accents','afterAccents','changeWord'];
    if(Object.keys(fix).some(key=>!allowed.includes(key))) throw Error('Repair outside the visual contract');
    if(fix.shot===0&&fix.title&&fix.title!==scene.title) throw Error('Keep the approved opening');
    if(fix.title)scene.title=fix.title;
    if(fix.afterTitle)scene.afterTitle=fix.afterTitle;
    const diagram=scene.diagram;
    if(!diagram||diagram.type!=='comparison')continue;
    for(const key of ['labels','after','final','accents','afterAccents']){
      if(fix[key]===undefined)continue;
      if(!Array.isArray(fix[key])||fix[key].length!==diagram.labels.length)throw Error('Invalid row count');
      diagram[key]=fix[key];
    }
    for(const [key,target] of [['changeWord','cue'],['finalWord','finalCue']]){
      if(fix[key]===undefined)continue;
      const word=scene.words[fix[key]];
      if(!Number.isInteger(fix[key])||!word)throw Error('Invalid word index');
      diagram[target]=Math.min(scene.frames-1,Math.ceil(word.start*30-1e-8));
    }
    if(diagram.cue!==undefined&&diagram.presses?.some(press=>press>diagram.cue))throw Error('Result before action');
  }
  const result=plan.parse(revised);
  if(JSON.stringify(plan.parse(original))===JSON.stringify(result))throw Error('No meaningful edits');
  return result;
}

if(process.argv[1]===new URL(import.meta.url).pathname){
  const dir=resolve(process.argv[2]);
  const current=JSON.parse(readFileSync(resolve(dir,'plan.json')));
  const proposal=JSON.parse(readFileSync(0,'utf8'));
  writeFileSync(resolve(dir,'plan-repaired.json'),JSON.stringify(revise(current,proposal),null,2));
}
