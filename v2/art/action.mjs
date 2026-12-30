// Sample the actual character animation with the proposed movement at each key pose.
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import sharp from 'sharp';
import {withinFrame,motionAt,plateAt} from '../motion/kinetics.mjs';
import faces from './face.json' with {type:'json'};

sharp.concurrency(1);
const target=resolve(process.argv[2]);
const {keys,clip,mirrored=false}=JSON.parse(readFileSync(0,'utf8'));
if(!withinFrame(keys)||!Object.hasOwn(faces,clip))throw Error('Invalid movement track');
const poses=[],size=280;
for(const k of keys){
  const phase=k.at/100;
  const i=plateAt(keys,phase,faces[clip].length);
  const src=(await sharp(resolve('bundle/public/bit',clip,String(i).padStart(3,'0')+'.webp')).png().toBuffer()).toString('base64');
  const [x,y,angle]=faces[clip][i],m=motionAt(keys,phase);
  const svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="560" height="560">'+
    '<g transform="translate('+(280+4.8*m.x)+' '+(280+4.8*m.y)+') rotate('+m.angle+') scale('+m.scale+') translate(-240 -240)">'+
    '<image width="480" height="480" xlink:href="data:image/png;base64,'+src+'"/>'+
    '<path d="M-16 -3 Q0 10 16 -3" transform="translate('+x+' '+y+') rotate('+angle+')" fill="none" stroke="#92F8F5" stroke-width="5.5" stroke-linecap="round"/></g></svg>';
  const image=sharp(Buffer.from(svg));
  const pixels=await image.ensureAlpha().raw().toBuffer();
  let coverage=0;
  for(let p=3;p<pixels.length;p+=4)if(pixels[p]>50){
    coverage++;
    const px=(p>>2)%560,py=Math.floor(p/2240);
    if(px<3||px>=557||py<3||py>=557)throw Error('A key pose leaves the review frame');
  }
  if(coverage<32000)throw Error('The character did not load');
  poses.push({input:await image.flop(mirrored).resize(size).png().toBuffer(),left:poses.length*size,top:0});
}
await sharp({create:{width:size*keys.length,height:size,channels:3,background:'#43352f'}})
  .composite(poses).png().toFile(resolve(target,'preview.png'));
await sharp(resolve(target,'preview.png')).resize(120*keys.length).png().toFile(resolve(target,'phone.png'));
