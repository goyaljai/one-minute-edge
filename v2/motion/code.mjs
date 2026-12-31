import {z} from 'zod';
const short=n=>z.string().min(1).max(n).refine(s=>!/[\x00-\x1f\x7f]/.test(s));
export const codeSpec=z.object({language:z.literal('pseudocode'),lines:z.array(short(32)).min(2).max(3),
  resultLabel:short(22),result:z.array(short(32)).min(1).max(2),cue:short(96),
  claimIds:z.array(z.string().min(1).max(32)).min(1),illustrative:z.literal(true)}).strict();
export function usableCode(scene){
  const p=codeSpec.safeParse(scene?.code);
  return p.success&&scene?.line?.toLowerCase().includes(p.data.cue.toLowerCase());
}
export function codeClock(scene,frame){
  if(!usableCode(scene))return null;
  const cue=scene.line.toLowerCase().indexOf(scene.code.cue.toLowerCase());
  const word=scene.line.slice(0,cue).trim().split(/\s+/).filter(Boolean).length;
  let count=0,raw=0;
  for(const g of scene.captions){
    if(word<count+g.words.length){raw=g.start;break;}
    count+=g.words.length;
  }
  // Editorial phrase windows, not invented measured speech timestamps. Protect
  // the outcome hold and reveal each short line on the existing event clock.
  const reveal=raw;
  const progress=Math.max(0,Math.min(1,(frame-reveal)/10));
  const shown=Math.min(scene.code.lines.length,1+Math.floor(Math.max(0,frame)/Math.max(1,reveal/scene.code.lines.length)));
  const active=scene.code.lines.slice(0,shown).findLastIndex(line=>!/^\s*\.{3}\s*$/.test(line));
  return {reveal,progress,shown,active:Math.max(0,active)};
}
