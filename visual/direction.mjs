// Presentation policy, not a second timeline. All event frames come from the
// approved plan; this module never estimates a word onset or rewrites speech.
import {MAX_EPISODE_FRAMES} from './plan.mjs';
export const v2Tokens=Object.freeze({
  paper:'#FFFDF7',ink:'#173D35',accent:'#F5A77E',pending:'#DDE7E5',
  captionSize:56,captionCenter:.595,diagramTop:350,diagramHeight:650,
  diagramLeft:72,diagramWidth:864,minimumHold:30,
});
const first=(...values)=>values.find(Number.isInteger)??null;

export function sceneDirection(scene){
  const d=scene.diagram??{},a=scene.artifact;
  if(d.teaching){const t=d.teaching,action=t.action??t.reveal??null,result=t.result??t.reveal??null;return {action,result,events:[...new Set([action,t.send,result].filter(Number.isInteger))],hold:result===null?null:scene.frames-result};}
  const action=first(d.route?.send,d.presses?.[0],d.actionCue,d.steps?.[0]?.frame,d.cue);
  const result=a?.phase==='output'?first(a.compareCue,a.revealCue,0):
    first(d.route?.reply,d.finalCue,d.resultCue,d.levelCue,
      d.after||d.afterFlight?d.cue:null,
      d.states?.at(-1)?.frame,
      !d.branch&&!d.purpose&&!d.relation&&d.steps?.length>1?d.steps.at(-1).frame:null);
  const events=[action,result,...(d.steps??[]).map(s=>s.frame),...(d.states??[]).map(s=>s.frame)]
    .filter(x=>Number.isInteger(x)&&x>=0&&x<scene.frames);
  return {action,result,events:[...new Set(events)].sort((a,b)=>a-b),
    hold:result===null?null:scene.frames-result};
}

export function stageAt(scene,frame){
  const {action,result}=sceneDirection(scene);
  if(result!==null&&frame>=result)return frame>=result+10?'hold':'result';
  if(action!==null&&frame>=action)return 'action';
  return 'setup';
}

export function canStageProcess(diagram){
  return diagram?.connected===true&&diagram?.type==='flow'&&diagram.steps?.length>=2&&
    !diagram.flight&&!diagram.subjectFlight&&!diagram.branch&&!diagram.purpose&&
    !diagram.relation&&!diagram.steps.some(s=>s.replacePrevious||s.label.includes('←')||s.label.includes('?'))&&
    !['console','document'].includes(diagram.surface);
}

export function presenterAt(scene,frame,talking){
  const {events,result}=sceneDirection(scene);
  // One intentional gesture per shot, with time to return to neutral. The
  // point pose reaches extension ~12 frames after it begins.
  const cue=events.find(x=>x>=12&&x+48<=scene.frames);
  const start=cue===undefined?null:cue-12;
  const active=start!==null&&frame>=start&&frame<start+48;
  const side=scene.character?.position==='right'?'right':'left';
  const reaction=result!==null&&frame>=result&&frame<result+18?
    Math.sin(Math.PI*(frame-result)/18):0;
  const holdStart=result===null?Infinity:Math.max(result+10,start===null?0:start+48);
  const settle=frame>=holdStart;
  return {gesture:active?(side==='right'?'PointUpLeft':'PointUp'):(talking?'Talk':'Idle'),
    frame:active?frame-start:settle?holdStart:frame,reaction,
    gaze:active?(side==='right'?-1:1):0,
    // Freeze the body during the reading hold, but keep narration-driven lips.
    settle};
}

export function directV2(input){
  const result=structuredClone(input);
  if(result.productionVersion!==2)return result;
  let remaining=MAX_EPISODE_FRAMES-result.scenes.reduce((n,s)=>n+s.frames,0);
  for(const scene of result.scenes){
    if(scene.openingPlate||scene.invitation)continue;
    const timing=sceneDirection(scene);
    if(!scene.emphasis?.length){
      // Select only a recorded word that contains an actual visual event.
      // No synthetic timestamps, lexical guessing or new captions.
      scene.emphasis=timing.events.map(cue=>scene.words?.find(word=>word.start<=cue/30&&word.end>cue/30)?.start)
        .filter(Number.isFinite).filter((time,i,all)=>all.indexOf(time)===i).slice(0,3);
    }
    // Only extend a short final reveal if the existing audio-pause adapter can
    // insert a clean tail. Never move the result ahead of its spoken cue.
    const shortfall=timing.hold===null?0:v2Tokens.minimumHold-timing.hold;
    if(shortfall>0&&!scene.pauseAfterFrames&&scene.words?.length&&remaining>=12){
      const extra=Math.min(24,remaining,Math.max(12,shortfall));
      scene.frames+=extra;scene.pauseAfterFrames=extra;remaining-=extra;
    }
    if(scene.diagram||scene.artifact)scene.camera='locked';
  }
  return result;
}
