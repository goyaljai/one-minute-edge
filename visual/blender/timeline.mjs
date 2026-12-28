export const bit3dFrames=Object.freeze({Idle:60,Talk:60,Greet:60,PointRight:48,PointUp:48,Celebrate:60});

export function bitGuideCue(character,diagram,frames){
  const steps=character?.guide&&diagram?.steps;
  if(!steps||steps.length<2)return null;
  const last=steps.at(-1);
  const chosen=last.frame>=frames-30?steps.at(-2):last;
  return Number.isInteger(chosen?.frame)?chosen.frame:null;
}

export function bit3dFrame(gesture,frame,talking=false){
  const action=gesture==='PointLeft'?'PointRight':gesture==='PointUpLeft'?'PointUp':gesture;
  const count=bit3dFrames[action];
  if(!count)throw Error('Unknown 3D Bit gesture: '+gesture);
  const elapsed=Math.max(0,Math.floor(frame));
  const current=action==='Idle'||action==='Talk'||elapsed<count?action:talking?'Talk':'Idle';
  const index=current==='Idle'||current==='Talk'?elapsed%bit3dFrames[current]:elapsed;
  return {action:current,index,flip:gesture==='PointLeft'||gesture==='PointUpLeft'};
}
