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
// Chart labels and comparison keys extend beyond the camera's named detail.
// Approach the full-size panel from farther back, keeping every edge visible.
export function panelCamera(scene,frame){
  if(scene.preview==='hook'||scene.diagram?.kind==='story'||!cameras.has(scene.move?.preset))return null;
  const a=cameraAt(scene,frame);
  const p=clamp((a.scale-1)/(scene.move.zoom-1));
  const {cx,cy}=targetBox(scene);
  const inset=Math.min(.095,(scene.move.zoom-1)*.25)*(1-p);
  return {x:inset*cx,y:inset*cy,scale:1-inset,landed:a.landed};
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
// The previous composition owns the stage until its last painted frame.
// A native instrument animates its own content and has no outgoing layer.
export function handoffEnd(scene,rig){
  const m=scene.move;
  if(!scene.start||rig||(scene.layout==='scope'&&m?.preset==='morph')||
    !['wipe','crossfade','morph','overlay'].includes(m?.preset))return 0;
  return m.start+m.duration;
}
export function entranceSamples(scene,rig){
  const end=handoffEnd(scene,rig);
  if(!scene.characters?.length||!end)return [];
  return [end-1,end,end+6,end+12].filter(f=>f<scene.duration).map(f=>scene.start+f);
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
  if(!m||['build','crossfade','wipe','overlay'].includes(m.preset))return null;
  return m.start+m.duration;
}

// A paired demonstration tracks a real object, never the gap between the two.
// Leave the fixed headline, verb, label and outcome on the typography plane.
export function objectLens(scene,frame){
  if(!cameras.has(scene.move?.preset)||scene.diagram?.kind!=='story'||
    scene.preview==='hook'||scene.layout==='end')return null;
  const a=cameraAt(scene,frame);
  // A wide instruction ("evidence") concerns the relationship. Do not hide either actor.
  const target=scene.move.target==='source'?0:scene.move.target==='destination'?1:-1;
  const phase=clamp((a.scale-1)/(scene.move.zoom-1));
  return {target,phase,zoom:scene.move.zoom,landed:a.landed};
}

// A comparison always keeps both states visible. A close-up can emphasize a
// side, but must never turn the comparison into a one-way transfer.
// Keep the poster tied to the first demonstration. An unavailable lead
// drawing can delegate to its real counterpart, never to unrelated stock art.
export function coverSlot(diagram,requested,assets) {
  const opening=diagram.steps?.[0];
  const options=[requested,opening?.source,opening?.target].filter(Boolean);
  return options.find(slot=>assets[slot]?.parts?.length)||options[0];
}

export function comparisonShot(row,view) {
  return view==='compare'||(row.change==='contrast'&&row.source!==row.target);
}
export function quotedPair(line){
  // Only reproduce two complete quoted examples. Never infer a missing value.
  const matches=[...line.matchAll(/“([^“”]*)”|"([^"]*)"/gu)].map(m=>(m[1]??m[2]).trim());
  if(matches.length!==2||matches[0]===matches[1]||
    !matches.every(s=>s.length>0&&s.length<=40&&s.split(/\s+/).every(w=>w.length<=14)))return null;
  return matches;
}
export function comparisonTile(actor,i,lens){
  const phase=lens&&[i,-1].includes(lens.target)?lens.phase:0;
  const width=(actor?286:360)+24*phase;
  const mid=i?692:248;
  const cy=actor?231:312;
  return {x:mid-width/2,y:cy-width*168/410,width,mid,
    label:actor?370:488,reading:actor?440:574};
}
export function stageBounds(layout,actor,i,lens){
  const close=['lesson','detail'].includes(layout);
  const p=close?[[38,94,460],[597,142,290]]:layout==='handoff'?
    [[28,86,374],[525,338,368]]:[[22,108,315],[602,108,315]];
  const [x,y,w]=p[i];
  if(lens?.target===-1){
    const h=actor?452:722;
    const grow=Math.max(0,Math.min((lens.zoom-1)*w,2*(x-6),2*(934-x-w),2*(y-84)*410/336,
      (h-y)*410/336-w,layout==='handoff'?70:55));
    const dw=grow*lens.phase;
    return {x:x-dw*.5,y:y-dw*.41,width:w+dw,angle:close?0:(i?-6:6)*(1-lens.phase),opacity:1};
  }
  const active=i===lens?.target;
  const ratio=336/410;
  const maxY=actor?460:738;
  const large=Math.min(w*(lens?.zoom||1),(maxY-91)/ratio,806);
  const phase=active?lens.phase:0;
  return {x:lerp(x,(940-large)/2,phase),y:lerp(y,91+(maxY-91-large*ratio)/2,phase),
    width:lerp(w,large,phase),angle:(close?0:i?-6:6)*(1-phase),
    opacity:active||!lens?1:1-smooth(lens.phase*4)};
}
