import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdirSync,existsSync,openSync,closeSync,readFileSync,unlinkSync,writeFileSync,statSync,renameSync} from 'node:fs';
import {resolve,join} from 'node:path';
import sharp from 'sharp';

const root=resolve('visual/assets/bit3d');
const source=resolve('visual/blender/bit_mascot.py');
const blend=resolve('visual/blender/bit.blend');
const actions={idle:['idle',60],talk:['talk',60],greet:['greet',60],pointright:['point',48],pointup:['point_up',48],celebrate:['celebrate',60]};
const digest=data=>createHash('sha256').update(data).digest('hex');
const sourceHash=digest(readFileSync(source));
const manifestPath=join(root,'manifest.json');
const prior=existsSync(manifestPath)?JSON.parse(readFileSync(manifestPath)):null;
const manifestOnly=process.argv.includes('--manifest-only');
const force=!manifestOnly&&(process.argv.includes('--force')||prior?.source_sha256!==sourceHash);
const requested=process.argv.slice(2).filter(arg=>arg!=='--force'&&arg!=='--manifest-only');
const chosen=requested.length?requested:Object.keys(actions);
for(const name of chosen){
  if(!actions[name])throw Error('Unknown 3D Bit action '+name);
  const [action,count]=actions[name];
  const folder=join(root,name);
  mkdirSync(folder,{recursive:true});
  const names=Array.from({length:count},(_,frame)=>String(frame).padStart(3,'0'));
  if(manifestOnly&&names.some(frame=>{
    const file=join(folder,frame+'.webp');
    return !existsSync(file)||statSync(file).size<1000;
  }))throw Error('Missing or invalid compiled 3D Bit frames for '+name);
  if(force||!names.every(frame=>existsSync(join(folder,frame+'.webp')))){
    if(force||!names.every(frame=>existsSync(join(folder,frame+'.png')))){
      const log=join(folder,'render.log');
      const handle=openSync(log,'w');
      const command=['-n','19','blender','-b','-t','1','--python',source,'--',
        '--output',join(folder,'{frame:03}.png'),'--action',action,
        '--frame','0','--frame-end',String(count-1),'--size','480',
        '--samples','12','--engine','eevee','--mouthless'];
      if(name==='idle')command.push('--save-blend',blend);
      console.log('Rendering',name,count,'frames');
      const result=spawnSync('nice',command,{stdio:['ignore',handle,handle]});
      closeSync(handle);
      if(result.status!==0)throw Error('Blender failed for '+name+'; see '+log);
    }
    for(const frame of names){
      const png=join(folder,frame+'.png');
      const webp=join(folder,frame+'.webp');
      if(force||!existsSync(webp)){
        if(!existsSync(png))throw Error('Missing rendered frame '+png);
        const next=webp+'.new';
        await sharp(png).webp({quality:92,effort:4}).toFile(next);
        renameSync(next,webp);
      }
      if(statSync(webp).size<1000)throw Error('Invalid frame '+webp);
      if(existsSync(png))unlinkSync(png);
    }
  }
  console.log('Ready',name,count,'frames');
}
if(!requested.length){
  const versions=Object.fromEntries(Object.entries(actions).map(([name,[action,count]])=>{
    const files=Array.from({length:count},(_,frame)=>readFileSync(join(root,name,String(frame).padStart(3,'0')+'.webp')));
    return [name,{action,frames:count,size:480,sha256:digest(Buffer.concat(files))}];
  }));
  writeFileSync(join(root,'manifest.json'),JSON.stringify({version:1,identity:'bit',source:'visual/blender/bit_mascot.py',
    source_sha256:sourceHash,blend_sha256:existsSync(blend)?digest(readFileSync(blend)):null,
    engine:'Blender Eevee',samples:12,transparent:true,mouth:'Remotion visemes',actions:versions},null,2));
}
