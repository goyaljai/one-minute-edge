import settings from './moves.json' with {type:'json'};
import {clamp,smooth} from './design.mjs';

export const presets=settings;
export const cameras=new Set(['focus_zoom','map_dive','push_in']);
const cubic=x=>{const t=clamp(x);return t<.5?4*t**3:1-4*(1-t)**3;};
export const lerp=(a,b,t)=>a+(b-a)*t;
export function viewport(scene) {
  return {left:36,right:1044,top:scene.preview==='hook'?613:419,
          bottom:scene.preview==='hook'?1590:scene.characters.length?1084:1419};
}

// In design pixels. Regions are named for their part of the instrument, never for a topic.
export function targetBox(scene){
  const name=scene.move.target;
  const area=viewport(scene);
  const middle=(area.bottom+area.top)/2;
  const specific={
    gesture:[609,986,220,228],
    thread:[486,scene.layout==='scope'?831:765,384,156],
    source:[292,740,237,245], destination:[776,740,230,245],
    reading:[681,middle,262,155],
    subject:[540,middle,375,290],
    evidence:[540,middle+70,410,213]
  };
  if(!Object.hasOwn(specific,name))throw Error('Unknown target '+name);
  const [cx,cy,w,h]=specific[name];
  return {cx,cy,w,h};
}

export function cameraAt(scene,frame){
  const m=scene.move;
  const zone=viewport(scene),target=targetBox(scene);
  const {cx,cy,w,h}=target;
  const t=frame-m.start;
  const leave=m.returnFrames?cubic((frame-(scene.duration-1-m.returnFrames))/m.returnFrames):0;
  const enter=cubic(t/m.duration);
  const p=enter*(1-leave);
  const scale=1+(m.zoom-1)*p;
  const x=lerp(cx,(zone.left+zone.right)/2,p)-cx*scale;
  const y=lerp(cy,(zone.top+zone.bottom)/2,p)-cy*scale;
  const bounds={left:(cx-w/2)*scale+x,top:(cy-h/2)*scale+y,
                right:(cx+w/2)*scale+x,bottom:(cy+h/2)*scale+y};
  assertTarget(bounds,zone);
  return {x,y,scale,bounds,landed:enter===1&&leave===0};
}
export function assertTarget(bounds,zone){
  for(const edge of ['left','right','top','bottom']){
    if(!Number.isFinite(bounds[edge])||(['left','top'].includes(edge)?bounds[edge]<zone[edge]:bounds[edge]>zone[edge]))
      throw Error('Camera target leaves frame at '+edge);
  }
}
export function assertMotion(scene,prior){
  const m=scene.move;
  if(!m)return;
  if(!Object.hasOwn(settings,m.preset)||!m.reason?.trim()||!m.cue?.trim()||
       !scene.line.toLowerCase().includes(m.cue.toLowerCase()))throw Error('Motion needs a purpose and a quote from this line');
  if(m.preset==='focus_zoom'&&prior?.move?.preset===m.preset)throw Error('Adjacent focus zooms');
  if(m.start<0||m.duration<1||m.start+m.duration+m.returnFrames>=scene.duration||
     m.zoom<1||m.zoom>1.8)throw Error('Invalid move timing or scale');
  if(m.preset==='count_up'&&(m.duration<45||m.duration>60))throw Error('Count needs 1.5–2 seconds');
  if(m.preset==='count_up'&&!['focus','ruler','scan'].includes(scene.layout))throw Error('Count needs a measured chart');
  if(cameras.has(m.preset)){
    if(m.zoom<=1)throw Error('Missing camera travel');
    for(let i=0;i<scene.duration;i++)cameraAt(scene,i);
  }
}
export function movePhase(scene,frame){
  return smooth((frame-scene.move.start)/scene.move.duration);
}
export function reading(limit,span,progress){
  const fraction=clamp(progress);
  return {number:limit*fraction,width:span*fraction};
}
export function stableText(rect,canvasScale=1){
  // Compare the rendered rectangle with the untransformed CSS layout.
  if(Math.abs(rect.width/canvasScale-rect.logicalWidth)>1.1||
    Math.abs(rect.height/canvasScale-rect.logicalHeight)>1.1)throw Error('Camera changed text size');
}
export function revealCue(scene){
  const m=scene.move;
  if(!m||m.preset==='build')return null;
  return m.start+m.duration;
}
