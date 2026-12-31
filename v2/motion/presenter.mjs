import {at,clamp,ease,smooth} from './design.mjs';
import {revealCue} from './moves.mjs';

const anchors={split:'stall',ruler:'high',focus:'late',lanes:'move',replay:'compare',
  receipts:'after',end:'invite',sample:'rare',metrics:'precision',triage:'cost',verdict:'mark',
  contexts:'contrast',tokens:'split',attention:'mix',mixing:'mix',predict:'contrast',append:'add',experiment:'compare'};
export function stage(scene,actor,frame,enterAt=0,compact=false) {
  const event=anchors[scene.layout]??(scene.diagram?.kind==='story'?'result':scene.events[1]?.action);
  const cue=revealCue(scene)??at(scene,event);
  const split=scene.layout==='split', closing=scene.layout==='end';
  const side=actor.position==='right';
  const slot=split?276:closing?366:320;
  const size=compact?Math.round(slot*.78):slot;
  const left=split?(1080-size)/2:side?1080-56-size:56;
  const start=Math.max(enterAt,cue-(actor.action==='celebrate'?0:12));
  const elapsed=frame-start;
  const frameCount=actor.action==='celebrate'?60:48;
  const gesture=['point','celebrate'].includes(actor.action);
  const acting=gesture&&elapsed>=0&&elapsed<frameCount;
  const clip=acting?(actor.action==='point'?'directed-pointup':'celebrate'):'idle';
  const index=acting?elapsed:Math.floor((scene.start+frame)%60);
  const emphasis=smooth((frame-cue+5)/10)*(1-smooth((frame-cue-35)/14));
  const age=Math.max(0,frame-enterAt);
  const arrival=frame<enterAt?0:ease((age+1)/13);
  const jump=actor.action==='run'?Math.abs(Math.sin(age*.35))*13*(1-ease(age/49)):0;
  const progress=clamp(elapsed/54);
  const fall=actor.action==='fall'?smooth(progress*2)-smooth((progress-.62)/.38):0;
  const rotation=fall*64+(actor.action==='run'?7*(1-ease(age/37)):0);
  return {size,left,top:1414-size,emphasis,arrival,age,elapsed,rotation,
    flip:split?false:side,clip,index,jump,fall,acting,cue};
}
