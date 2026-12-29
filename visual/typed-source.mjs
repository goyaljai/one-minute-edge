const normalized=value=>String(value??'').normalize('NFKC').replace(/[’‘]/g,"'")
  .replace(/[^\p{L}\p{N}]+/gu,' ').toLowerCase().trim();

export function typedSourceSteps(scene){
  const artifact=scene?.artifact;
  const steps=scene?.diagram?.steps;
  if(artifact?.phase!=='input'||artifact.view!=='source'||!Array.isArray(steps)||
      steps.length<2||steps.length>5||steps.some((step,index)=>
        !step?.label?.trim()||!Number.isInteger(step.frame)||
        (index>0&&step.frame<=steps[index-1].frame)))return null;
  return normalized(steps.map(step=>step.label).join(' '))===normalized(artifact.excerpt)?steps:null;
}

export function typedSourceText(steps,frame){
  const visible=[];
  for(const step of steps){
    if(frame<step.frame)break;
    const count=Math.min(Array.from(step.label).length,
      Math.floor((frame-step.frame+1)/14*Array.from(step.label).length));
    visible.push(Array.from(step.label).slice(0,count).join(''));
    if(count<Array.from(step.label).length)break;
  }
  return visible.join(' ').trim();
}
