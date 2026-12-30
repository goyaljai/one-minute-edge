import sharp from 'sharp';
import {layerOpacity} from '../motion/kinetics.mjs';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';

sharp.concurrency(1);
const folder = resolve(process.argv[2]);
const {parts,images,transparent,build=false}=JSON.parse(readFileSync(0,'utf8'));
const layers=[];
for(const [i,image] of images.entries()){
  const buffer=await sharp(Buffer.from(image)).ensureAlpha().raw().toBuffer();
  const {dx,dy}=parts[i];
  let visible=0;
  for(let p=3;p<buffer.length;p+=4){
    if(!buffer[p])continue;
    const x=Math.floor(p/4)%450-20, y=Math.floor(p/1800)-20;
    if([0,1].some(t=>x+dx*t<0||x+dx*t>=410||y+dy*t<0||y+dy*t>=336))
      throw Error('Layer '+parts[i].name+' exceeds canvas near '+x+','+y+'. Leave room for the stroke and both offsets.');
    visible++;
  }
  if(visible<4)throw Error('Layer '+parts[i].name+' contains no visible pixels.');
  const layer=await sharp(buffer,{raw:{width:450,height:376,channels:4}})
    .extract({left:20,top:20,width:410,height:336}).png().toBuffer();
  layers.push(layer);
  await sharp(layer).png().toFile(resolve(folder,i+'.png'));
}
let previous;
for(const t of [0,1]){
  const composite = await sharp({create:{width:450,height:376,channels:4,background:'#0000'}})
    .composite(layers.flatMap((input,i)=>(!build||i===0||t===1)&&layerOpacity(parts[i],t)?
      [{input,left:20+t*parts[i].dx,top:20+t*parts[i].dy}]:[]))
    .png().toBuffer();
  const preview=await sharp(composite).extract({left:20,top:20,width:410,height:336}).png().toBuffer();
  if(transparent){
    const rgba=await sharp(preview).ensureAlpha().raw().toBuffer();
    let coverage=0;
    for(let p=3;p<rgba.length;p+=4){
      if(rgba[p]<16)continue;
      coverage++;
      const x=(p>>2)%410,y=Math.floor((p>>2)/410);
      if(x<2||x>407||y<2||y>333)throw Error('Prop touches the edge of the artwork');
    }
    if(coverage<410*336*.04||coverage>410*336*.93)throw Error('Invalid prop silhouette');
  }
  await sharp(preview).toFile(resolve(folder,t?'end.png':'preview.png'));
  const reduced=await sharp(preview).resize(156).png().toBuffer();
  if(previous&&(build||parts.some(p=>p.visible))&&previous.equals(reduced))throw Error('No visible pose change');
  previous=reduced;
  await sharp(reduced).toFile(resolve(folder,t?'phone-end.png':'phone.png'));
}
