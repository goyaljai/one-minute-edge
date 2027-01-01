// Illustrative samples, never a count of real requests. Keep this schedule
// aligned with evidence.events so the critic sees each distinct arrival.
import {at,clamp,smooth} from './design.mjs';

export function queueTiming(scene){
  const act=at(scene,'act'), result=at(scene,'result'), hold=at(scene,'hold');
  const span=result-act;
  if(!Number.isInteger(span)||span<18||!(result<hold&&hold<scene.duration)||scene.duration-result<15)
    throw Error('Queue needs distinct arrivals and a result hold');
  const count=Math.min(4,Math.floor(span/9));
  const settles=Array.from({length:count},(_,i)=>act+Math.floor(span*(i+1)/count));
  return {act,result,settles};
}

export function queuePose(scene,frame){
  const {act,settles}=queueTiming(scene);
  const compact=scene.characters.length>0;
  const inlet=118,gate=738;
  const gap=16;
  const size=Math.min(compact?134:152,Math.floor((gate-inlet)/(settles.length+.5))-gap);
  const y=compact?454:632;
  const items=[];
  for(const [i,end] of settles.entries()){
    const start=i===0?act:settles[i-1];
    if(frame<=start)break;
    const t=clamp((frame-start)/(end-start));
    const stop=gate-size/2-i*(size+gap);
    items.push({x:inlet+(stop-inlet)*smooth(t),opacity:smooth(t*3),settled:t===1});
  }
  return {items,size,y,inlet,gate};
}
