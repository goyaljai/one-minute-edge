// Shared presentation geometry. No topic, object-name or narration lookups.
import {art} from './design.mjs';
export const lighting=art.depth;

export function propMaterial(width,kind,{hero=false,shadow=true}={}){
  if(!Number.isFinite(width)||width<=0)throw Error('Invalid object width');
  const solid=kind==='prop';
  const thickness=solid?Math.max(3,Math.min(16,width*.025)):0;
  const layers=[];
  if(solid){
    layers.push('drop-shadow(-1px -1px 0px #dce9ed50)');
    layers.push('drop-shadow(1px 2px 0px '+lighting.edge+')');
    layers.push('drop-shadow('+Math.round(thickness*.45)+'px '+Math.round(thickness*.7)+'px 0px '+lighting.edge+')');
  }
  if(shadow||solid)layers.push('drop-shadow('+Math.round(thickness*.5)+'px '+(hero?20:12)+'px '+(hero?14:8)+'px #080c104f)');
  return {thickness,filter:layers.join(' ')||'none'};
}

export function objectPlane(kind,hero,flat){
  return kind==='prop'&&!flat?{x:hero?14:9,y:hero?-11:-6}:{x:0,y:0};
}

export function platform(height){
  if(!Number.isFinite(height)||height<400)throw Error('Invalid presentation height');
  const far=Math.round(height*.57),front=height-30,edge=height-9;
  return {far,front,edge,left:54,right:886,inset:142};
}

export function subjectGeometry(height){
  const compact=height===611;
  return {cy:compact?326:410,size:compact?372:376,labelWidth:198,labelLeft:15,labelRight:727};
}
