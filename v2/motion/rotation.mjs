// A rotation is a scene instruction. Artwork provides the pivot and parent.
import {z} from 'zod';
import {at,clamp,smooth} from './design.mjs';

const slug=z.string().regex(/^[a-z][a-z0-9-]{0,31}$/);
const shift=z.number().int().min(-10).max(10);
const anchor=z.object({parent:slug,x:z.number().int().min(0).max(409),
  y:z.number().int().min(0).max(335)}).strict();
const layer=z.object({name:slug,dx:shift,dy:shift,visible:z.literal('both'),anchor:anchor.nullable()}).strict();
const track=z.object({part:slug,purpose:z.string().trim().min(1).max(72),mode:z.enum(['turn','spin']),
  direction:z.enum(['cw','ccw']),degrees:z.number().int().min(15).max(360),
  start:z.enum(['setup','act']),end:z.enum(['result','hold']),after:z.enum(['hold','continue'])}).strict();
const rotation=z.object({kind:z.literal('rotation'),slot:slug,tilt:z.number().int().min(-20).max(20),
  tracks:z.array(track).min(1).max(3)}).strict();

export function checkLayers(animation){
  const parts=z.array(layer).min(2).max(6).parse(animation);
  const names=new Set(),base=new Set(),moving=new Set();
  for(const part of parts){
    if(names.has(part.name))throw Error('Duplicate layer');
    names.add(part.name);
    if(part.anchor){
      if(!base.has(part.anchor.parent)||part.dx||part.dy)throw Error('Rotation needs a fixed parent and no local shift');
      moving.add(part.name);
    }else{
      if(part.dx!==parts[0].dx||part.dy!==parts[0].dy)throw Error('The base must move as one body');
      base.add(part.name);
    }
  }
  if(!moving.size||moving.size>3)throw Error('Expected one to three pivots');
  return moving;
}

export function checkRotation(scene,row,view,binding,moving){
  rotation.parse(binding);
  if(!row||binding.slot!==row.source||row.source!==row.target||scene.code||
      !['auto','detail'].includes(view)||scene.move?.preset!=='build')
    throw Error('Rotation requires one visible native subject');
  const seen=new Set();
  for(const track of binding.tracks){
    if(!moving?.has(track.part)||seen.has(track.part))throw Error('Required pivot is missing or repeated');
    seen.add(track.part);
    const duration=at(scene,track.end)-at(scene,track.start);
    if(!Number.isFinite(duration)||duration<12||at(scene,track.end)>=scene.duration||(track.mode==='turn'&&track.after==='continue'))
      throw Error('Invalid rotation interval or hold');
    const peak=track.degrees*(track.mode==='turn'?1.5:1)/duration;
    if(peak>10)throw Error('Rotation exceeds ten degrees per frame');
  }
}

export function rotationAt(scene,binding,frame,base){
  const progress=smooth((frame-at(scene,'act'))/(at(scene,'result')-at(scene,'act')));
  const angles=new Map();
  for(const track of binding.tracks){
    const start=at(scene,track.start),end=at(scene,track.end);
    const phase=Math.max(0,(frame-start)/(end-start));
    const time=track.mode==='turn'?smooth(phase):track.after==='continue'?phase:clamp(phase);
    angles.set(track.part,time*track.degrees*(track.direction==='cw'?1:-1));
  }
  return {angles,x:base.dx*progress,y:base.dy*progress,body:binding.tilt*progress};
}

// Reserve the full sweep, including translation, before choosing a constant scale.
// This keeps the phone-size artwork steady and clear of both label slots.
export function rotationGeometry(height,tilt){
  const radians=Math.abs(tilt)*Math.PI/180;
  const s=Math.sin(radians),c=Math.cos(radians);
  const scale=Math.min(1.8,880/(410*c+336*s+20),(height-126)/(336*c+410*s+20));
  return {scale,cy:(height-104)/2};
}

// Match evidence.events. A full revolution may return to the original pose,
// so each independently timed track can need four additional observations.
export function reviewFrameBudget(scenes,placements){
  return scenes.reduce((count,scene)=>{
    const binding=placements.observations?.[scene.id];
    return count+(binding?.kind==='rotation'?7+4*binding.tracks.length:9);
  },0);
}

// Articulated covers start in the drawn pose. Give the entrance enough of a
// long hook to settle without suggesting a change of state or spinning a part.
export function entranceFrames(parts,duration){
  return duration>90&&parts?.some(p=>p.anchor)?Math.ceil(duration*.5):16;
}
