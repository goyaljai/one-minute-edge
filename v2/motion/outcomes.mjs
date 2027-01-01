// A pose belongs to a particular observation, never to the side it occupies.
export function poseAt(state,progress) {
  switch(state){
    case 'before': return 0;
    case 'after': return 1;
    case 'change': return progress;
    case 'reverse': return 1-progress;
    default: throw Error('Missing or unsupported observation state');
  }
}

// A prop's explicit final pose remains its starting pose in later static shots.
// A new subject observation can still set or animate that prop independently.
export function carriedPhases(scenes,index,observations) {
  const phases={};
  for(let i=0;i<index;i++){
    const observation=observations?.[scenes[i].id];
    if(observation?.kind==='subject'&&observation.slot)
      phases[observation.slot]=poseAt(observation.state,1);
  }
  return phases;
}

export function panelAt(binding,i,progress,tile){
  const side=i?'right':'left';
  const item=binding[side];
  const phase=poseAt(item.state,progress);
  const {mid,y,width}=tile;
  const cy=y+width*168/410;
  if(binding.kind==='distance'||binding.kind==='displacement'){
    // Preserve an existing difference from the first frame. Travel is always explicit.
    const origin=mid-181;
    const size=Math.min(width*.69,210);
    const travel=binding.kind==='displacement'?progress:1;
    const gap=18+(binding.nearer===side?0:130*travel);
    return {phase,x:origin+gap+9,y:cy-size*168/410,width:size,origin,cy,gap};
  }
  if(binding.kind==='measured'){
    const values=[binding.left,binding.right].map(cell=>parseFloat(cell.reading));
    if(!values.every(n=>Number.isFinite(n)&&n>=0)||Math.max(...values)===0)
      throw Error('Measurement requires a shared nonnegative scale');
    return {phase,x:mid-width*.405,y:cy-width*.405*336/410-16,width:width*.81,
      fraction:values[i]/Math.max(...values)*progress};
  }
  return {...tile,phase};
}
