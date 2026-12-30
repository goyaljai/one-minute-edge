import {z} from 'zod';
import {at} from './design.mjs';
import catalog from './catalog.json' with {type:'json'};

const frames = z.number().int().nonnegative().max(2250);
const group = z.object({words:z.array(z.string()).min(1).max(4), highlight:frames,
  start:frames,duration:frames}).strict().refine(g=>g.highlight<g.words.length);
const scene = z.object({
  id:z.string(),format:z.enum(['A','B']),line:z.string(),tag:z.enum(['fiction','opinion','fact']),
  claimIds:z.array(z.string()),stress:z.string(),delivery:z.string(),
  title:z.string(),preview:z.enum(['hook','diagnosis','result']).nullable(),
  copy:z.object({label:z.string(),result:z.string(),detail:z.string()}).strict(),
  layout:z.enum(Object.keys(catalog)), set:z.enum(['phone','office','terminal']),
  camera:z.enum(['locked','push']), transition:z.enum(['cut','match','focus','wipe']),
  start:frames,duration:frames, captions:z.array(group),
  characters:z.array(z.object({id:z.literal('bit'),emotion:z.literal('calm'),
    position:z.enum(['left','right']),action:z.enum(['idle','point','celebrate'])}).strict()).max(1),
  events:z.array(z.object({action:z.string(),offset:frames}).strict()),
  diagram:z.object({rates:z.array(z.number().positive()).length(2),workMs:z.number().positive(),
    uiMs:z.number().positive(),task:z.string(),lanes:z.array(z.string()).length(2),
    illustrative:z.literal(true)}).strict(),
}).strict().superRefine((s,ctx)=>{
  const fail=message=>ctx.addIssue({code:'custom',message});
  if(s.captions.flatMap(g=>g.words).join(' ')!==s.line)fail('Captions disagree with the recording script');
  let start=0;
  for(const g of s.captions){
    if(start!==g.start||g.duration<1)fail('Gap or overlap in captions');
    start+=g.duration;
  }
  if(start!==s.duration)fail('Incomplete captions');
  const recipe=catalog[s.layout];
  if(s.events.map(e=>e.action).join()!==recipe.sequence.join())fail('Unsupported events');
  if(s.characters.length&&!recipe.actor)fail('No actor slot');
  const times=[...s.events.map(e=>e.offset),s.duration];
  if(times[0]!==0||times.some((t,i)=>i&&(t<=times[i-1]||t-times[i-1]>90)))fail('Invalid event spacing');
});

export const movie=z.object({version:z.literal(1),language:z.enum(['hinglish','english']),topic:z.string(),
  fps:z.literal(30),frames,scenes:z.array(scene).min(4),appName:z.string(),draft:z.literal(true)
}).strict().refine(m=>{
  let t=0;
  for(const s of m.scenes){
    if(t!==s.start||s.duration<1)return false;
    if(s.line.split(/\s+/).length*m.fps>s.duration*2.5)return false;
    if(s.preview==='hook'&&(s.start!==0||s.line.split(/\s+/).length>7))return false;
    if(s.preview==='diagnosis'&&s.layout!=='focus')return false;
    if(s.preview==='result'&&s.layout!=='replay')return false;
    t+=s.duration;
  }
  return t===m.frames&&m.scenes[0].layout==='hero'&&m.scenes.at(-1).layout==='end'&&
    m.scenes.map(s=>s.preview).filter(Boolean).join(',')==='hook,diagnosis,result'&&
    m.scenes.every((s,i)=>s.layout!==m.scenes[i-1]?.layout)&&
    m.scenes.at(-1).duration===150;
},'Invalid final timeline');

export function chooseFrames(plan) {
  return ['hook','diagnosis','result'].map(role=>{
    const s=plan.scenes.find(scene=>scene.preview===role);
    if(!s)throw Error('Missing '+role+' preview');
    const event=role==='result'?'compare':'late';
    const offset=role==='hook'?15:Math.min(s.duration-1,at(s,event)+16);
    return {role,frame:s.start+offset,scene:s.id};
  });
}

export const encoding={codec:'h264',muted:true,enforceAudioTrack:false,pixelFormat:'yuv420p',
  colorSpace:'bt709',imageFormat:'png',concurrency:1,crf:18,x264Preset:'veryfast'};
