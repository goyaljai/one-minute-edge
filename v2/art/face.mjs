// Recover the projected visor of each original transparent Blender plate.
// The mouth follows the head independently of blinks, hand gestures and mirroring.
import sharp from 'sharp';
import {join} from 'node:path';

const range=(start,end)=>Array.from({length:end-start+1},(_,i)=>start+i);
function median(samples){
  if(!samples.length)throw Error('Missing visor boundary');
  return samples.sort((a,b)=>a-b)[samples.length>>1];
}

export async function anchor(file){
  const {info,data}=await sharp(file).ensureAlpha().raw().toBuffer({resolveWithObject:true});
  if(info.width!==480||info.height!==480)throw Error('Unexpected Bit scale');
  const navy=(x,y)=>{
    const p=(y*480+x)*4;
    return data[p+3]>240&&data[p]<50&&data[p+2]>50&&
      data[p+2]-data[p]>38&&data[p+2]-data[p+1]>15;
  };
  const edge=(y,side)=>range(0,80).map(i=>side>0?371-i:90+i).find(x=>navy(x,y));
  const mid=median(range(137,183).map(y=>(edge(y,-1)+edge(y,1))/2).filter(Number.isFinite));
  const floor=x=>range(0,61).map(i=>257-i).find(y=>navy(x,y));
  const rim=sign=>median(range(42,71).map(dx=>floor(Math.round(mid)+dx*sign)).filter(Number.isFinite));
  const left=rim(-1), right=rim(1);
  const slope=(right-left)/113;
  const x=Math.round((mid-2-53*slope)*10)/10;
  const y=Math.round(((left+right)/2-34)*10)/10;
  const tilt=Math.round(Math.atan(slope)*1800/Math.PI)/10;
  if(Math.abs(x-226)>13||y<186||y>220||Math.abs(tilt)>10||
    ![-24,0,24].every(dx=>navy(Math.round(x+dx),Math.round(y+dx*slope))))
      throw Error('No safe mouth anchor for '+file);
  return [x,y,tilt];
}
export async function trackFaces(root){
  const tracks={};
  for(const [clip,count] of Object.entries({idle:60,'directed-pointup':48,celebrate:60})){
    const samples=[];
    for(let i=0;i<count;i++)samples.push(await anchor(join(root,clip,String(i).padStart(3,'0')+'.webp')));
    // Suppress sub-pixel noise from antialiasing without lagging behind a nod.
    tracks[clip]=samples.map((row,i)=>row.map((v,k)=>Math.round(10*(
      (samples[i-1]?.[k]??v)+2*v+(samples[i+1]?.[k]??v))/4)/10));
  }
  return tracks;
}
