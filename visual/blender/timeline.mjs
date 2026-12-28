export const bit3dFrames=Object.freeze({Idle:60,Talk:60,Greet:60,PointRight:48,PointUp:48,Celebrate:60});

export function bitGuideCue(character,diagram,frames){
  if(!character?.guide||!diagram)return null;
  const cues=diagram.steps?.length?diagram.steps.map(step=>step.frame):
    diagram.states?.length?diagram.states.map(state=>state.frame):
    [diagram.beforeCue,diagram.cue,diagram.finalCue,diagram.resultCue,diagram.levelCue];
  const measured=cues.filter(cue=>Number.isInteger(cue)&&cue>0&&cue<frames-8);
  if(!measured.length)return null;
  return measured.filter(cue=>cue<=frames-30).at(-1)??measured.at(-1);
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
