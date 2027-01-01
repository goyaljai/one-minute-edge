import {readFileSync,writeFileSync,existsSync,realpathSync,readdirSync,mkdirSync,renameSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {resolve,dirname,basename} from 'node:path';
import {openBrowser,renderStill,renderMedia,renderFrames,selectComposition} from '@remotion/renderer';
import {movie,scene,chooseFrames,encoding} from './contract.mjs';
import {assertMotion,entranceSamples} from './moves.mjs';
import {withinFrame} from './kinetics.mjs';
import {stage} from './presenter.mjs';
import {reportPrefix} from './layout.mjs';
import {checkLayers,checkRotation,reviewFrameBudget} from './rotation.mjs';
import {movementFocus} from './focus.mjs';

const job=realpathSync(process.argv[2]);
if(!process.env.STUDIO_V3_DATA||dirname(job)!==resolve(process.env.STUDIO_V3_DATA,'jobs')
    ||!/^[a-f0-9]{32}$/.test(basename(job)))throw Error('Expected a private Studio v3 job');
const mode=process.argv[3];
if(!['stills','preflight','scene','video','proof','measure','exercise','exercise-check'].includes(mode))throw Error('Unknown render stage');

const read=path=>JSON.parse(readFileSync(resolve(job,path),'utf8'));
const study=mode==='exercise'||mode==='exercise-check';
// Direct preflight and stills commands also write into the job. Apply exactly
// the worker's import and creation checks before touching any evidence.
if(!study){
  execFileSync(resolve('.venv/bin/python'),['-B','-c',
    'from jobs import require_writable;from pathlib import Path;import sys;require_writable(Path(sys.argv[1]))',
    job],{stdio:['ignore','ignore','pipe']});
}
const plan=study?read('scenes.json'):movie.parse(read('scenes.json'));
if(study){
  if(!job.startsWith(resolve('.work')+'/')||plan.frames!==360||plan.fps!==30||plan.scenes.length!==3)
    throw Error('Expected a private 12-second motion study');
  let cursor=0;
  for(const [i,s] of plan.scenes.entries()){
    scene.parse(s);
    assertMotion(s,plan.scenes[i-1]);
    if(s.start!==cursor||s.line.split(/\s+/).length*30>s.duration*2.5)throw Error('Invalid study timing');
    cursor+=s.duration;
  }
  if(cursor!==360||plan.scenes[0].preview!=='hook'||plan.scenes[0].line.split(/\s+/).length>7)
    throw Error('Invalid study clock or hook');
}
if(!existsSync(resolve(job,'approval.json')))throw Error('Missing script approval');
if(mode==='video' && (read('state.json').stage!=='rendering' ||
    !existsSync(resolve(job,'stills-approval.json')) || existsSync(resolve(job,'video.mp4'))))
  throw Error('Full render requires a fresh, approved queue entry');
const slots=existsSync(resolve(job,'assets'))?readdirSync(resolve(job,'assets')):[];
const assets={};
const pivots=new Map();
for(const slot of slots){
  if(!/^[a-z][a-z0-9-]{0,39}$/.test(slot))throw Error('Invalid asset slot');
  const folder='assets/'+slot+'/';
  if(realpathSync(resolve(job,folder))!==resolve(job,folder))throw Error('Unsafe asset directory');
  if(!existsSync(resolve(job,folder,'asset.json')))throw Error('Missing pinned asset');
  const asset=read(folder+'asset.json');
  if(asset.fallback){assets[slot]={label:asset.label};continue;}
  const animation=read(folder+'animation.json');
  if(asset.kind==='action'){
    if(!['idle','directed-pointup','celebrate'].includes(animation.clip)||!withinFrame(animation.keys))
      throw Error('Invalid saved movement');
    assets[slot]={program:animation};
    continue;
  }
  if(animation.some(part=>part.anchor!=null)){
    if(asset.kind!=='prop')throw Error('Only props can have pivots');
    pivots.set(slot,checkLayers(animation));
  }
  const vector=readFileSync(resolve(job,folder,'art.svg'),'utf8');
  const layers=vector.match(/<g id="[^"]+">[\s\S]*?<\/g>/g)??[];
  if(layers.length!==animation.length||/<(script|image|foreignObject)|\bon\w+\s*=|href=|url\s*\(/i.test(vector))
    throw Error('Unexpected artwork structure');
  assets[slot]={kind:asset.kind,parts:animation.map((part,i)=>{
    if(!layers[i].startsWith('<g id="'+part.name+'">'))throw Error('Invalid named part');
    const data='<svg xmlns="http://www.w3.org/2000/svg" width="1640" height="1344" viewBox="0 0 410 336">'+layers[i]+'</svg>';
    return {...part,image:'data:image/svg+xml;base64,'+Buffer.from(data).toString('base64')};
  })};
  assets[slot].focus=await movementFocus(layers,animation);
}
for(const prop of plan.scenes[0].diagram.props??[]){
  if(!Object.hasOwn(assets,prop.slot))throw Error('Missing reviewed artwork for '+prop.slot);
}
const placements=existsSync(resolve(job,'placements.json'))?read('placements.json'):{};
for(const [id,binding] of Object.entries(placements.observations??{})){
  if(binding?.kind!=='rotation')continue;
  const index=plan.scenes.findIndex(s=>s.id===id),shot=plan.scenes[index];
  if(!shot||placements.instruments?.[id]||placements.diagram?.scene===id)
    throw Error('Rotation needs a visible illustration');
  checkRotation(shot,shot.diagram.steps?.[index-1],placements.views?.[id]??'auto',binding,pivots.get(binding.slot));
}
const artwork=(placements.gallery??['feed','next']).map(slot=>assets[slot]??null);
const logo=resolve(job,'logo.png');
if(existsSync(logo)&&realpathSync(logo)!==logo)throw Error('Invalid logo path');
const request=existsSync(resolve(job,'request.json'))?read('request.json'):{};
const appearance=request.appearance??{scenery:true,animation:false};
if(typeof appearance.scenery!=='boolean'||typeof appearance.animation!=='boolean'
    ||Object.keys(appearance).sort().join(',')!=='animation,scenery')throw Error('Invalid background choices');
const paletteRecord=appearance.animation?read('palette.json'):null;
const palette=paletteRecord?.colors??null;
if(appearance.animation&&(!palette||Object.keys(palette).sort().join(',')!=='explain,problem,reveal'
    ||Object.values(palette).some(color=>!/^#[0-9a-f]{6}$/.test(color))))throw Error('Invalid saved background palette');
const inputProps={...plan,artwork,assets,placements,appearance,palette,seed:basename(job),
  logo:existsSync(logo)?'data:image/png;base64,'+readFileSync(logo).toString('base64'):null};
const browserRoot=resolve('.chromium');
const version=readdirSync(browserRoot).find(n=>n.startsWith('chromium_headless_shell-'));
if(!version)throw Error('Install the isolated Playwright headless shell first');
const browserExecutable=resolve(browserRoot,version,'chrome-headless-shell-linux64/chrome-headless-shell');
const browser=await openBrowser('chrome',{browserExecutable,logLevel:'error'});
const reports=new Map();
function onBrowserLog({text}) {
  if(!text.startsWith(reportPrefix))return;
  const entry=JSON.parse(text.slice(reportPrefix.length));
  reports.set(entry.frame,entry);
}
function record(file,value){
  const target=resolve(job,file);
  writeFileSync(target+'.partial',JSON.stringify(value,null,2));
  renameSync(target+'.partial',target);
}
try {
  const options={serveUrl:resolve(mode==='measure'&&process.argv.includes('--audit')?'.work/audit-bundle':process.argv.includes('--test')?'.work/test-bundle':'bundle'),browserExecutable,puppeteerInstance:browser,
    inputProps,logLevel:'error',onBrowserLog,timeoutInMilliseconds:45000};
  const composition=await selectComposition({...options,id:'StudioV2'});
  if(composition.durationInFrames!==plan.frames || composition.width!==1080 ||
    composition.height!==1920 || composition.fps!==plan.fps)throw Error('Composition does not match plan');
  const previews=study?[]:chooseFrames(plan);
  if(mode==='exercise-check'){
    const targets=read('samples.json');
    for(const frame of [...new Set([0,15,...targets.flatMap(g=>g.frames),...plan.scenes.flatMap(s=>[s.start,s.start+1,s.start+7,s.start+12,s.start+s.duration-1])])]){
      await renderStill({...options,composition,frame,imageFormat:'png',output:resolve(job,'frame-'+frame+'.png')});
    }
    record('check.json',[...reports.values()]);
    if([...reports.values()].some(r=>r.issues.length||!r.count))throw Error('Study layout needs review');
  }else if(mode==='proof'){
    // Inspect every pose and fade on a phone scale without creating a movie.
    const dir=resolve(job,'proof');
    mkdirSync(dir,{recursive:true});
    await renderFrames({...options,composition,scale:1/3,concurrency:1,outputDir:null,
      imageFormat:'jpeg',jpegQuality:94,muted:true,onStart:()=>{},
      onFrameBuffer:(bytes,n)=>{writeFileSync(resolve(dir,n+'.jpg'),bytes);},
      onFrameUpdate:count=>{if(count%60===0)record('proof/progress.json',{count,total:plan.frames});}});
    record('proof/layout.json',[...reports.values()].sort((a,b)=>a.frame-b.frame));
    if(reports.size!==plan.frames)throw Error('Incomplete phone motion proof');
  }else if(mode==='video'||mode==='exercise'){
    if(study&&(!read('check.json').length||read('check.json').some(s=>s.issues.length||!s.count)))throw Error('Study needs preflight');
    let last=-1;
    const temp=resolve(job,study?'motion.partial.mp4':'video.partial.mp4');
    await renderMedia({...options,...encoding,composition,outputLocation:temp,overwrite:false,
      onProgress:({renderedFrames,encodedFrames,progress})=>{
        const percent=Math.floor(progress*100);
        if(percent<=last)return;
        last=percent;
        record('progress.json',{renderedFrames,encodedFrames,total:plan.frames,percent});
      }});
    record('layout.json',[...reports.values()].sort((a,b)=>a.frame-b.frame));
    renameSync(temp,resolve(job,study?'motion.mp4':'video.mp4'));
  }else if(mode==='measure'){
    const affected=read('layout.json').filter(s=>s.issues.length>0);
    if(!existsSync(resolve(job,'video.mp4'))||!affected.length||affected.length>100)
      throw Error('Remeasurement requires an existing export and 1–100 flagged frames');
    const directory=resolve(job,'measurement');
    mkdirSync(directory,{recursive:true});
    for(const {frame} of affected){
      if(!Number.isSafeInteger(frame)||frame<0||frame>=plan.frames)throw Error('Invalid frame');
      await renderStill({...options,composition,frame,imageFormat:'png',scale:1,
        output:resolve(directory,frame+'.png')});
    }
    record('measurement/layout.json',affected.map(s=>reports.get(s.frame)??{frame:s.frame,issues:['missing measurement']}));
  }else{
    const checking=mode==='preflight'||mode==='scene';
    const folder=checking?resolve(job,'preflight'):job;
    if(checking)mkdirSync(folder,{recursive:true});
    const samples=[...previews];
    if(checking)for(const s of plan.scenes){
      samples.push({frame:s.start,role:String(s.start)});
      for(const frame of entranceSamples(s,placements.instruments?.[s.id])){
        if(!samples.some(p=>p.frame===frame))samples.push({frame,role:String(frame)});
      }
      for(const e of s.events){
        const frame=s.start+Math.min(s.duration-1,e.offset+14);
        if(samples.some(p=>Math.abs(p.frame-frame)<=4))continue;
        samples.push({frame,role:String(frame)});
      }
      if(placements.performance?.scene===s.id){
        const actor=s.characters.find(a=>a.id==='bit');
        const keys=assets[placements.performance.slot]?.program?.keys;
        if(actor&&keys){
          const start=Math.max(0,Math.min(stage(s,actor,0).cue-16,s.duration-60));
          for(const key of keys){
            const frame=s.start+start+Math.round(key.at*59/100);
            if(!samples.some(p=>p.frame===frame))samples.push({frame,role:String(frame)});
          }
        }
      }
    }
    if(checking && existsSync(resolve(job,'review-frames.json'))){
      const required=read('review-frames.json');
      if(!Array.isArray(required)||required.length>reviewFrameBudget(plan.scenes,placements)||
        required.some(f=>!Number.isInteger(f)||f<0||f>=plan.frames))throw Error('Invalid review event index');
      for(const frame of required)if(!samples.some(p=>p.frame===frame))samples.push({frame,role:String(frame)});
      record('preflight/evidence.json',required);
    }
    const target=mode==='scene'?plan.scenes[read('scene-request.json').index]:null;
    if(mode==='scene'&&!target)throw Error('Missing target scene');
    if(target)for(const row of read('preflight/layout.json')){
      if(row.frame<target.start||row.frame>=target.start+target.duration)reports.set(row.frame,row);
    }
    for(const {role,frame} of samples) {
      if(target && (frame<target.start||frame>=target.start+target.duration))continue;
      await renderStill({...options,composition,frame,imageFormat:'png',scale:1,
        output:resolve(folder,role+'.png')});
    }
    if(checking){
      record('preflight/layout.json',samples.map(s=>reports.get(s.frame)??{frame:s.frame,issues:['missing measurement']}));
      record('preflight/previews.json',previews);
      record('preflight/scenes.json',plan.scenes.map((s,index)=>{
        const choices=samples.filter(p=>p.frame>=s.start&&p.frame<s.start+s.duration);
        const sample=s.preview==='hook'?choices.find(p=>p.role==='hook'):choices.sort((a,b)=>b.frame-a.frame)[0];
        return {index,frame:sample.frame,file:sample.role+'.png'};
      }));
    }
    else record('previews.json',previews);
  }
} finally {
  await browser.close({silent:true});
}
