import {mkdirSync,readFileSync,writeFileSync,unlinkSync,existsSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import sharp from 'sharp';
const output='visual/assets/bit3d/directed-pointup';
const source='visual/blender/bit_mascot.py';
mkdirSync(output,{recursive:true});
execFileSync('nice',['-n','19','blender','-b','-t','1','--python',source,'--',
  '--output',output+'/{frame:03}.png','--action','point_up','--directed','--mouthless',
  '--frame','0','--frame-end','47','--size','480','--samples','12','--engine','eevee'],
  {stdio:'inherit'});
const hash=createHash('sha256');
for(let i=0;i<48;i++){
  const file=output+'/'+String(i).padStart(3,'0');
  if(!existsSync(file+'.png'))throw Error('Missing directed pose '+i);
  await sharp(file+'.png').webp({quality:92,effort:4}).toFile(file+'.webp');
  const buffer=readFileSync(file+'.webp');
  if(buffer.length<1000)throw Error('Invalid directed pose '+i);
  hash.update(buffer);unlinkSync(file+'.png');
}
writeFileSync(output+'/manifest.json',JSON.stringify({version:2,identity:'bit',action:'PointUp',frames:48,
  source,source_sha256:createHash('sha256').update(readFileSync(source)).digest('hex'),
  sha256:hash.digest('hex'),engine:'Blender Eevee',transparent:true,mouth:'Remotion visemes'},null,2));
