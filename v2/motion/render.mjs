import {readFileSync,writeFileSync,existsSync,realpathSync,readdirSync,mkdirSync,renameSync} from 'node:fs';
import {resolve,dirname,basename} from 'node:path';
import {openBrowser,renderStill,renderMedia,selectComposition} from '@remotion/renderer';
import {movie,chooseFrames,encoding} from './contract.mjs';
import {reportPrefix} from './layout.mjs';

const job=realpathSync(process.argv[2]);
if(!process.env.STUDIO_V2_DATA||dirname(job)!==resolve(process.env.STUDIO_V2_DATA,'jobs')
    ||!/^[a-f0-9]{32}$/.test(basename(job)))throw Error('Expected a private Studio v2 job');
const mode=process.argv[3];
if(!['stills','preflight','video'].includes(mode))throw Error('Unknown render stage');

const read=path=>JSON.parse(readFileSync(resolve(job,path),'utf8'));
const plan=movie.parse(read('scenes.json'));
if(!existsSync(resolve(job,'approval.json')))throw Error('Missing script approval');
if(mode==='video' && (read('state.json').stage!=='rendering' ||
    !existsSync(resolve(job,'stills-approval.json')) || existsSync(resolve(job,'video.mp4'))))
  throw Error('Full render requires a fresh, approved queue entry');
const artwork=['feed','next'].map(slot=>{
  const folder='assets/'+slot+'/';
  if(!existsSync(resolve(job,folder,'asset.json')))return null;
  const asset=read(folder+'asset.json');
  return asset.fallback?{label:asset.label}:{parts:read(folder+'animation.json').map((part,i)=>({
    ...part,image:'data:image/png;base64,'+readFileSync(resolve(job,folder,i+'.png')).toString('base64')
  }))};
});
const logo=resolve(job,'logo.png');
if(existsSync(logo)&&realpathSync(logo)!==logo)throw Error('Invalid logo path');
const inputProps={...plan,artwork,logo:existsSync(logo)?'data:image/png;base64,'+readFileSync(logo).toString('base64'):null};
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
  const options={serveUrl:resolve('bundle'),browserExecutable,puppeteerInstance:browser,
    inputProps,logLevel:'error',onBrowserLog,timeoutInMilliseconds:45000};
  const composition=await selectComposition({...options,id:'StudioV2'});
  if(composition.durationInFrames!==plan.frames || composition.width!==1080 ||
    composition.height!==1920 || composition.fps!==plan.fps)throw Error('Composition does not match plan');
  const previews=chooseFrames(plan);
  if(mode==='video'){
    let last=-1;
    const temp=resolve(job,'video.partial.mp4');
    await renderMedia({...options,...encoding,composition,outputLocation:temp,overwrite:false,
      onProgress:({renderedFrames,encodedFrames,progress})=>{
        const percent=Math.floor(progress*100);
        if(percent<=last)return;
        last=percent;
        record('progress.json',{renderedFrames,encodedFrames,total:plan.frames,percent});
      }});
    record('layout.json',[...reports.values()].sort((a,b)=>a.frame-b.frame));
    renameSync(temp,resolve(job,'video.mp4'));
  }else{
    const checking=mode==='preflight';
    const folder=checking?resolve(job,'preflight'):job;
    if(checking)mkdirSync(folder,{recursive:true});
    const samples=[...previews];
    if(checking)samples.push({frame:0,role:'0'});
    if(checking)for(const s of plan.scenes){
      for(const e of s.events){
        const frame=s.start+Math.min(s.duration-1,e.offset+14);
        if(samples.some(p=>Math.abs(p.frame-frame)<=4))continue;
        samples.push({frame,role:String(frame)});
      }
    }
    for(const {role,frame} of samples) {
      await renderStill({...options,composition,frame,imageFormat:'png',scale:1,
        output:resolve(folder,role+'.png')});
    }
    if(checking){
      record('preflight/layout.json',samples.map(s=>reports.get(s.frame)??{frame:s.frame,issues:['missing measurement']}));
      record('preflight/previews.json',previews);
    }
    else record('previews.json',previews);
  }
} finally {
  await browser.close({silent:true});
}
