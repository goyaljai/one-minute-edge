export const bit3dFrames=Object.freeze({Idle:60,Talk:60,Greet:60,PointRight:48,PointUp:48,Celebrate:60});

export function bitGuideCue(character,diagram,frames){
  if(!character?.guide||!diagram)return null;
  // The first row of a process usually establishes the input. Gesture at the
  // first change that explains it; the old last-cue choice arrived after the
  // decisive reveal in short shots.
  const cues=diagram.steps?.length?diagram.steps.slice(1).map(step=>step.frame).concat(diagram.steps[0].frame):
    diagram.states?.length?diagram.states.slice(1).map(state=>state.frame).concat(diagram.states[0].frame):
    [diagram.cue,diagram.finalCue,diagram.resultCue,diagram.levelCue,diagram.beforeCue];
  const measured=cues.filter(cue=>Number.isInteger(cue)&&cue>0&&cue<frames-8);
  if(!measured.length)return null;
  return measured.find(cue=>cue<=frames-30)??null;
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
