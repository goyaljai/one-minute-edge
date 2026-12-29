const words=value=>String(value??'').normalize('NFKC').toLowerCase()
  .split(/[^\p{L}\p{N}]+/u).filter(word=>word&&!['a','an','the'].includes(word)).join(' ');

export function repeatsPriorOutcome(priorScene,scene){
  const steps=priorScene?.diagram?.steps?.slice(-2);
  const rows=scene?.diagram?.labels;
  if(steps?.length!==2||!Array.isArray(rows)||rows.length<2)return false;
  return steps.every(step=>rows.some(row=>words(step.label)===words(row)));
}
