// Render only the text paths assigned to this view. The Python reviewer reads
// the same ordered rules, including the locked opening and computed readings.
import bindings from './display.json' with {type:'json'};
export const displayFields=bindings.fields;
export function exposed(s,placements={}){
  const chart=s.diagram?.presentation;
  const facts={hook:s.preview==='hook',story:s.diagram?.kind==='story',code:!!s.code,
    instrument:!!placements.instruments?.[s.id],view:placements.views?.[s.id],
    layout:s.layout,motion:s.move?.preset,actor:!!s.characters?.length,
    ticks:!!chart&&s.copy.result.replaceAll(' ','')===chart.before+'→'+chart.after};
  return bindings.rules.find(rule=>Object.entries(rule.when).every(([key,v])=>
    Array.isArray(v)?v.includes(facts[key]):facts[key]===v)).show;
}
export function readout(s,placements,strict=false){
  const fields=exposed(s,placements);
  const out={...s,copy:{...s.copy}};
  for (const [key,spec] of Object.entries(displayFields)){
    const k=key.split('.').at(-1);
    const dest=key.startsWith('copy.')?out.copy:out;
    if(!fields.includes(key)){dest[k]='';continue;}
    const limit=strict?spec.maxLength:spec.savedMax;
    if([...dest[k]].length>limit)throw Error(s.id+' '+key+' exceeds '+limit+' characters');
  }
  return out;
}
