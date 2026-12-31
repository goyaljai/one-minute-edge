import library from './instruments.json' with {type:'json'};
import cycle from './cycle.json' with {type:'json'};
import {at,clamp,smooth} from './design.mjs';

export function validatePlan(s,rig){
  if(!rig)return;
  const spec=library[rig.kind]?.modes?.[rig.view];
  if(!spec||!!spec.opening!==(s.preview==='hook')||s.layout==='end'||s.code||
      !!spec.bank!==['left','right'].includes(rig.direction)||
      !Array.isArray(rig.tags)||rig.tags.length!==spec.tags.length||
      rig.tags.some(t=>typeof t!=='string'||t.trim()===''||[...t].length>17))
    throw Error(s.id+': invalid visible action or label. Change the instruction, never clip a label.');
}

export function beat(s,f,hold){
  const opening=s.preview==='hook';
  const start=opening?6:at(s,'act');
  const land=opening?Math.min(44,s.duration-hold):Math.min(s.duration-hold,at(s,'result')+12);
  const end=Math.min(s.duration-hold,opening?52:at(s,'hold'));
  const enter=smooth((f+2)/Math.min(16,start+1));
  const action=smooth((f-start)/Math.max(1,land-start));
  const effect=smooth((f-land+4)/Math.max(1,end-land+4));
  return {enter,action,effect,start,land,end,phase:clamp((f-start)/Math.max(1,end-start)),f};
}

// The explanatory model expresses fractions of a command, never measured speeds.
// A roll requires *difference*. Collective demand alone cannot create a bank.
// The lower-output side moves down (negative screen angle puts the left end down).
export function allocation(rig,time){
  const side=rig.direction==='left'?-1:rig.direction==='right'?1:0;
  const {action:a,effect:e,phase:t}=time;
  const working=rig.view==='common';
  const saturated=['saturation','headroom','contrast'].includes(rig.view);
  const lagged=rig.view==='distribute'||rig.view==='feedback';
  const rise=working?.40+.60*a:saturated?1:.8;
  const response=rig.view==='feedback';
  const control=response?smooth((t-.18)/.52):lagged?smooth((t-.31)/.53):a;
  const extent=saturated?.40:.30;
  const percent=x=>Math.round(100*x)/100;
  const left=percent(rise-(side<0?extent*control:0));
  const right=percent(rise-(side>0?extent*control:0));
  const settle=response?smooth((t-.35)/.65):lagged?smooth((t-.43)/.57):smooth((a-.08)/.92);
  const bank=side*(saturated?15:rig.view==='error'?9:14)*settle;
  return {left,right,bank,side,full:rise,aim:side*(rig.view==='error'?26:14)};
}

// Twofold symmetry has a 90° nearest-orientation ambiguity. Keep the visible
// step well inside it. Integrate in projected display coordinates so the narrow
// axis of a foreshortened disk cannot make the slow side look faster.
export const flatten=.47;
export const stride=output=>cycle.minimumStep+cycle.stepRange*clamp(output);
// At phone resolution, two speeds only a fraction of a degree apart
// can swap order after rasterisation. Reserve a visible gap when unequal.
// Exact quantities are shown by the paired meters, never inferred as RPM.
export function displaySteps(left,right){
  if(left===right)return [stride(left),stride(right)];
  const high=Math.max(left,right),low=Math.min(left,right);
  const fast=Math.max(stride(high),cycle.minimumStep+cycle.minimumGap);
  const slow=cycle.minimumStep+(fast-cycle.minimumGap-cycle.minimumStep)*low/high;
  return left>right?[fast,slow]:[slow,fast];
}
export function projectedAngle(displayDegrees){
  const r=displayDegrees*Math.PI/180;
  return Math.atan2(Math.sin(r),flatten*Math.cos(r))*180/Math.PI;
}

export function positions(s,rig,hold){
  const state=[];
  let a=0,b=0;
  for(let n=0;n<s.duration;n++){
    const power=allocation(rig,beat(s,n,hold));
    const [x,y]=displaySteps(power.left,power.right);
    a+=x;
    b+=y;
    state.push({...power,turns:[a,-b,-a,b]});
  }
  return state;
}

// A dimensionless illustration uses a common vertical datum across all views.
// New layers are additive. The trace, reference line and instantaneous reading
// all use this same capacity function. No measured device quantities are implied.
export const levels=Object.freeze({weights:.45,history:.16,workspace:.32,budget:.76});
export const base=levels.weights+levels.history;
export const peak=base+levels.workspace;
export function loadAt(t){
  return levels.weights+levels.history*smooth(t/.34)+
    levels.workspace*smooth((t-.31)/.19)*(1-smooth((t-.56)/.17));
}
export function normalizedCurve(u){
  return Array.from({length:Math.ceil(100*clamp(u))+1},(_,i)=>{
    const x=Math.min(clamp(u),i/100);
    return [x,loadAt(x)];
  });
}
