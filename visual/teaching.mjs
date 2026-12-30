import {z} from 'zod';
const text=z.string().trim().min(1).max(22), cue=z.number().int().nonnegative();
export const teachingVisual=z.discriminatedUnion('kind',[
 z.object({kind:z.literal('request-path'),from:text,via:text,to:text,mode:z.enum(['via','bypass']),
  action:cue,send:cue,result:cue.optional(),payload:z.string().trim().min(1).max(36).optional(),basis:z.enum(['illustrative','sourced']).default('illustrative')}),
 z.object({kind:z.literal('performance-trace'),unit:z.enum(['ms','s']),total:z.number().positive().finite(),
  lanes:z.array(z.object({label:text,start:z.number().nonnegative().finite(),duration:z.number().positive().finite()})).min(1).max(4),
  reveal:cue,basis:z.enum(['illustrative','sourced']).default('illustrative')}),
 z.object({kind:z.literal('confusion-matrix'),positive:text,negative:text,tp:z.number().int().nonnegative(),fn:z.number().int().nonnegative(),fp:z.number().int().nonnegative(),tn:z.number().int().nonnegative(),
  reveal:cue,basis:z.enum(['illustrative','sourced']).default('illustrative')})
]).superRefine((v,c)=>{
 if(v.kind==='request-path'&&(v.send<v.action||v.result!==undefined&&v.result<=v.send))c.addIssue({code:'custom',message:'Path action, send and result must be ordered'});
 if(v.kind==='performance-trace'&&v.lanes.some(l=>l.start+l.duration>v.total))c.addIssue({code:'custom',message:'Trace span exceeds its time axis'});
 if(v.kind==='confusion-matrix'&&(v.tp+v.fn+v.fp+v.tn===0||v.tp+v.fn+v.fp+v.tn>1000000))c.addIssue({code:'custom',message:'Matrix needs 1–1000000 observations'});
});
export function prepareTeaching(spec,at){
 const v={...spec};
 for(const name of ['action','send','result','reveal'])if(v[name+'Word']!==undefined){
  const frame=at(v[name+'Word']); if(!Number.isInteger(frame))throw Error('Invalid teaching visual word cue');
  v[name]=frame;delete v[name+'Word'];
 }
 return teachingVisual.parse(v);
}
export function teachingCues(v){return ['action','send','result','reveal'].map(k=>v[k]).filter(Number.isInteger);}
export function matrixMetrics(v){const total=v.tp+v.fn+v.fp+v.tn;return {total,accuracy:(v.tp+v.tn)/total,recall:v.tp+v.fn?v.tp/(v.tp+v.fn):null};}
export function pathState(v,f){return {prepared:f>=v.action,awaiting:v.result===undefined&&f>=v.send+30,excluded:v.mode==='bypass'&&f>=v.action,sending:f>=v.send,complete:v.result!==undefined&&f>=v.result,progress:Math.max(0,Math.min(1,(f-v.send)/Math.max(1,(v.result??v.send+30)-v.send))) };}

export function teachingControlState(d,f){
 const presses=d.presses??[];
 const disabled=Boolean(d.controlDisabled&&(d.enableCue===undefined||f<d.enableCue)||d.disableAfterLastPress&&presses.length&&f>=presses.at(-1)+8);
 return {disabled,pressed:!disabled&&presses.some(p=>f>=p&&f<p+8)};
}
