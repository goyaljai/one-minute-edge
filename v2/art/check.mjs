import sharp from 'sharp';
import {layerOpacity} from '../motion/kinetics.mjs';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';

sharp.concurrency(1);
const folder = resolve(process.argv[2]);
const {parts,images,transparent,build=false}=JSON.parse(readFileSync(0,'utf8'));
const layers=[];
const rotating=parts.filter(part=>part.anchor);
const pixels=new Map();
for(const [i,image] of images.entries()){
  const buffer=await sharp(Buffer.from(image)).ensureAlpha().raw().toBuffer();
  const {dx,dy}=parts[i];
  if(rotating.length)pixels.set(parts[i].name,buffer);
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
async function checkSilhouette(preview){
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
}

// For each fixed offset the complete sweep is a disk. Testing the most distant
// painted corner against both offset endpoints also covers every point in between.
function checkAttachment({name,anchor:{parent,x,y}}){
  const fixed=parts.find(part=>part.name===parent);
  const ink=pixels.get(name);
  for(const layer of [ink,pixels.get(parent)]){
    let solid=0;
    for(let i=-2;i<=2;i++)for(let j=-2;j<=2;j++){
      if(layer[((y+j+20)*450+x+i+20)*4+3]>=100)solid++;
    }
    if(solid<5)throw Error('Pivot '+name+' needs solid ink at the attachment in both layers.');
  }
  let radius=0;
  for(let i=3;i<ink.length;i+=4){
    if(ink[i]<1)continue;
    const u=Math.abs(Math.floor(i/4)%450-20+.5-x)+.5;
    const v=Math.abs(Math.floor(i/1800)-20+.5-y)+.5;
    radius=Math.max(radius,Math.hypot(u,v));
  }
  for(const t of [0,1]){
    const cx=x+t*fixed.dx,cy=y+t*fixed.dy;
    if(radius+2>Math.min(cx,410-cx,cy,336-cy))
      throw Error('Pivot '+name+' exceeds the canvas during its sweep. Reduce the radius or move the pivot.');
  }
}

async function checkRotation(){
  rotating.forEach(checkAttachment);
  // Build previews strictly from the same sanitized, rasterized source layers.
  const sources=layers.map(layer=>layer.toString('base64'));
  async function render(angle,progress=0,only=null){
    const dx=parts[0].dx*progress,dy=parts[0].dy*progress;
    const elements=parts.map(({anchor,name},i)=>{
      const turn=anchor&&(!only||only===name)?'rotate('+angle+' '+anchor.x+' '+anchor.y+')':'';
      return '<image width="410" height="336" transform="translate('+dx+' '+dy+') '+turn+
        '" xlink:href="data:image/png;base64,'+sources[i]+'"/>';
    }).join('');
    const svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="410" height="336">'+elements+'</svg>';
    return sharp(Buffer.from(svg)).png().toBuffer();
  }
  async function reduced(image){
    return sharp(image).resize(156).flatten({background:'#282e37'}).blur(.65).raw().toBuffer();
  }
  const first=await render(0);
  const start=await reduced(first);
  // Rotate one part at a time. A moving parent or sibling must never conceal a
  // hidden or rotationally symmetric child in the final phone-size composite.
  for(const {name} of rotating){
    let readable=0;
    for(const angle of [37,137,227]){
      const after=await reduced(await render(angle,0,name));
      let changed=0;
      for(let i=0;i<start.length;i+=3){
        if(Math.max(...[0,1,2].map(k=>Math.abs(start[i+k]-after[i+k])))>=36)changed++;
      }
      if(changed>=18)readable++;
    }
    if(readable<2)throw Error('Pivot '+name+' needs a distinct, visible turning shape at phone size.');
  }
  for(const [pose,angle] of [['preview',0],['early',37],['late',137],['end',360]]){
    const image=angle?await render(angle,angle/360):first;
    await checkSilhouette(image);
    await sharp(image).toFile(resolve(folder,pose+'.png'));
    await sharp(image).resize(156).toFile(resolve(folder,pose==='preview'?'phone.png':'phone-'+pose+'.png'));
  }
}

async function checkPoses(){
  let previous;
  for(const t of [0,1]){
    const composite = await sharp({create:{width:450,height:376,channels:4,background:'#0000'}})
      .composite(layers.flatMap((input,i)=>(!build||i===0||t===1)&&layerOpacity(parts[i],t)?
        [{input,left:20+t*parts[i].dx,top:20+t*parts[i].dy}]:[]))
      .png().toBuffer();
    const preview=await sharp(composite).extract({left:20,top:20,width:410,height:336}).png().toBuffer();
    await checkSilhouette(preview);
    await sharp(preview).toFile(resolve(folder,t?'end.png':'preview.png'));
    const reduced=await sharp(preview).resize(156).png().toBuffer();
    if(previous&&(build||parts.some(p=>p.visible))&&previous.equals(reduced))throw Error('No visible pose change');
    previous=reduced;
    await sharp(reduced).toFile(resolve(folder,t?'phone-end.png':'phone.png'));
  }
}

if(rotating.length)await checkRotation();
else await checkPoses();
