import {displayFields} from './display.mjs';
import {z} from 'zod';
import {at} from './design.mjs';
import catalog from './catalog.json' with {type:'json'};
import {codeSpec} from './code.mjs';
import {assertMotion,presets} from './moves.mjs';

const frames = z.number().int().nonnegative().max(2250);
const group = z.object({words:z.array(z.string()).min(1).max(4), highlight:frames,
  start:frames,duration:frames}).strict().refine(g=>g.highlight<g.words.length);
const pair=inner=>z.array(inner).length(2);
const positive=z.number().positive();
const tick=z.number().int().positive();
const counts=z.object({tp:frames,tn:frames,fp:frames,fn:frames}).strict();
const slot=z.string().regex(/^[a-z][a-z0-9-]{0,31}$/);
const prop=z.object({slot,subject:z.string().min(1).max(160),style:z.string().min(1).max(180),
  tags:z.array(z.string().min(1).max(32)).min(2).max(8)}).strict();
const tableau=z.object({source:slot,target:slot,sourceLabel:z.string().min(1).max(16),
  targetLabel:z.string().min(1).max(16),verb:z.string().min(1).max(18),
  change:z.enum(['transfer','reject','inspect','recover','contrast','overload']),
  outcome:z.string().min(1).max(26)}).strict();
export const diagram=z.union([
  z.object({kind:z.literal('story'),props:z.array(prop).min(1).max(6),steps:z.array(tableau).min(4).max(9),
    illustrative:z.literal(true)}).strict().refine(d=>{
      const names=new Set(d.props.map(p=>p.slot));
      const used=new Set(d.steps.flatMap(s=>[s.source,s.target]));
      return names.size===d.props.length&&names.size===used.size&&[...used].every(id=>names.has(id));
    }),
  z.object({rates:pair(positive),workMs:positive,uiMs:positive,task:z.string(),lanes:pair(z.string()),
    presentation:z.object({target:tick,before:tick,after:tick}).strict().optional(),illustrative:z.literal(true)
  }).strict().refine(d=>d.uiMs<1000/d.rates[1]&&1000/d.rates[1]<d.workMs&&d.workMs<1000/d.rates[0]&&
    (!d.presentation || d.presentation.before>d.presentation.target&&d.presentation.target===d.presentation.after)),
  z.object({kind:z.literal('classifier'),positive:z.string(),negative:z.string(),item:z.string(),
    baseline:counts,trial:counts,illustrative:z.literal(true)}).strict().refine(d=>{
       const total=row=>row.tp+row.tn+row.fp+row.fn;
       const pos=row=>row.tp+row.fn;
       return total(d.baseline)<=100&&total(d.baseline)===total(d.trial)&&pos(d.baseline)>0&&
         pos(d.baseline)<total(d.baseline)&&pos(d.baseline)===pos(d.trial)&&d.positive!==d.negative;
    }),
  z.object({kind:z.literal('classifier_single'),positive:z.string().min(1).max(12),
    negative:z.string().min(1).max(12),item:z.string().min(1).max(16),
    counts:z.object({tp:z.number().int().min(0).max(10000),tn:z.number().int().min(0).max(10000),
      fp:z.number().int().min(0).max(10000),fn:z.number().int().min(0).max(10000)}).strict(),
    illustrative:z.literal(true)}).strict().refine(d=>{
      const total=Object.values(d.counts).reduce((s,n)=>s+n,0);
      const pos=d.counts.tp+d.counts.fn;
      return total>=1&&total<=10000&&pos>0&&pos<total&&
        d.positive.trim().toLowerCase()!==d.negative.trim().toLowerCase();
    }),
  z.object({kind:z.literal('decoder'),token:z.string(),prefixes:pair(z.string()),
    continuations:pair(pair(z.string())),weights:pair(z.array(frames).length(3)),
    illustrative:z.literal(true)}).strict().refine(d=>new Set(d.prefixes).size===2&&
      d.weights.every(row=>row.reduce((s,x)=>s+x,0)===100&&row[2]<100)&&
      d.continuations.every(row=>row.every(x=>x.trim())&&new Set(row.map(x=>x.trim())).size===2))
]);
export const scene = z.object({
  code:codeSpec.optional(),
  move:z.object({preset:z.enum(Object.keys(presets)),target:z.enum(['gesture','thread','source','destination','reading','subject','evidence']),
    reason:z.string().min(1).max(220),cue:z.string().min(1).max(96),label:z.string().max(22),
    start:frames,duration:frames,returnFrames:frames,zoom:z.number().min(1).max(1.8)}).strict().optional(),
  id:z.string(),format:z.enum(['A','B']),line:z.string(),tag:z.enum(['fiction','opinion','fact']),
  claimIds:z.array(z.string()),stress:z.string(),delivery:z.string(),
  title:z.string().refine(s=>[...s].length<=displayFields.title.savedMax),preview:z.enum(['hook','diagnosis','result']).nullable(),
  copy:z.object({label:z.string(),result:z.string().refine(s=>[...s].length<=displayFields['copy.result'].savedMax),
    detail:z.string().refine(s=>[...s].length<=displayFields['copy.detail'].savedMax)}).strict(),
  layout:z.enum(Object.keys(catalog)), set:z.enum(['phone','office','terminal','classroom','street','server']),
  camera:z.enum(['locked','push']), transition:z.enum(['cut','match','focus','wipe']),
  start:frames,duration:frames, captions:z.array(group),
  characters:z.array(z.object({id:z.enum(['bit','engineer','student']),emotion:z.enum(['calm','smug','shocked','angry','sad']),
    position:z.enum(['left','right']),action:z.enum(['idle','point','celebrate','type','run','fall','facepalm'])}).strict()).max(1),
  events:z.array(z.object({action:z.string(),offset:frames}).strict()),
  diagram,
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
  const family=s.diagram.kind??'trace';
  const single=family==='classifier_single';
  if(!['all',family].includes(recipe.family)&&!(single&&recipe.family==='classifier'&&
    !['triage','verdict'].includes(s.layout))&&!(family!=='trace'&&recipe.family==='explainer'))fail('Mismatched layout');
  if(s.preview&&recipe.preview!==s.preview)fail('Invalid preview');
  if(s.events.map(e=>e.action).join()!==recipe.sequence.join())fail('Unsupported events');
  if(s.characters.length&&!recipe.actor)fail('No actor slot');
  if((s.diagram.kind||s.diagram.presentation)&&recipe.presenter&&s.characters[0]?.id!=='bit')fail('Presenter missing');
  const times=[...s.events.map(e=>e.offset),s.duration];
  if(times[0]!==0||times.some((t,i)=>i&&(t<=times[i-1]||t-times[i-1]>90)))fail('Invalid event spacing');
});

export const movie=z.object({version:z.literal(1),language:z.enum(['hinglish','english']),topic:z.string(),
  fps:z.literal(30),frames,scenes:z.array(scene).min(4),appName:z.string(),draft:z.literal(true)
}).strict().refine(m=>{
  let t=0;
  for(const s of m.scenes){
    try{assertMotion(s,m.scenes[m.scenes.indexOf(s)-1]);}catch{return false;}
    if(t!==s.start||s.duration<1)return false;
    if(s.line.split(/\s+/).length*m.fps>s.duration*2.5)return false;
    if(s.preview==='hook'&&(s.start!==0||s.line.split(/\s+/).length>7))return false;
    if(JSON.stringify(s.diagram)!==JSON.stringify(m.scenes[0].diagram))return false;
    t+=s.duration;
  }
  if(m.scenes[0].diagram.kind==='story'&&m.scenes[0].diagram.steps.length!==m.scenes.length-2)return false;
  return t===m.frames&&m.scenes[0].preview==='hook'&&m.scenes.at(-1).layout==='end'&&
    m.scenes.map(s=>s.preview).filter(Boolean).join(',')==='hook,diagnosis,result'&&
    m.scenes.every((s,i)=>s.layout!==m.scenes[i-1]?.layout)&&
    m.scenes.at(-1).duration===150;
},'Invalid final timeline');

export function chooseFrames(plan) {
  return ['hook','diagnosis','result'].map(role=>{
    const s=plan.scenes.find(scene=>scene.preview===role);
    if(!s)throw Error('Missing '+role+' preview');
    const event=({replay:'compare',focus:'late'})[s.layout]??s.events.at(-1).action;
    const offset=role==='hook'?15:Math.min(s.duration-1,at(s,event)+16);
    return {role,frame:s.start+offset,scene:s.id};
  });
}

export const encoding={codec:'h264',muted:true,enforceAudioTrack:false,pixelFormat:'yuv420p',
  colorSpace:'bt709',imageFormat:'jpeg',jpegQuality:97,concurrency:1,crf:17,x264Preset:'veryfast'};
