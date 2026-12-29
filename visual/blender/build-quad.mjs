import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {existsSync,readFileSync,renameSync,unlinkSync,writeFileSync,openSync,closeSync} from 'node:fs';
import {resolve} from 'node:path';
import sharp from 'sharp';

const source=resolve('visual/blender/quad_mechanism.py');
const blend=resolve('visual/blender/quad_mechanism.blend');
const root=resolve('visual/assets');
const manifestPath=resolve(root,'quad-industrial-manifest.json');
const digest=file=>createHash('sha256').update(readFileSync(file)).digest('hex');
const sourceHash=digest(source);
const prior=existsSync(manifestPath)?JSON.parse(readFileSync(manifestPath)):null;
const manifestOnly=process.argv.includes('--manifest-only');
const force=process.argv.includes('--force');
const views=['side','top'];
if(manifestOnly&&prior&&prior.source_sha256!==sourceHash)throw Error('Quadrotor source changed; rebuild both views');
if(!manifestOnly&&(force||prior?.source_sha256!==sourceHash||views.some(view=>!existsSync(resolve(root,`quad-industrial-${view}.webp`))))){
  for(const view of views){
    const png=resolve(root,`quad-industrial-${view}.png`);
    const webp=resolve(root,`quad-industrial-${view}.webp`);
    const log=resolve(root,`quad-industrial-${view}.log`);
    const handle=openSync(log,'w');
    const command=['-n','19','blender','-b','-t','1','--python',source,'--',
      '--view',view,'--output',png,'--size','768','--samples','48'];
    if(view==='side')command.push('--blend',blend);
    const result=spawnSync('nice',command,{stdio:['ignore',handle,handle]});
    closeSync(handle);
    if(result.status!==0)throw Error(`Blender ${view} render failed; see ${log}`);
    const next=webp+'.new';
    await sharp(png).webp({quality:92,effort:5}).toFile(next);
    renameSync(next,webp);
    unlinkSync(png);
    unlinkSync(log);
  }
}
const assets={};
for(const view of views){
  const file=resolve(root,`quad-industrial-${view}.webp`);
  if(!existsSync(file))throw Error(`Missing ${file}`);
  const meta=await sharp(file).metadata();
  if(meta.width!==768||meta.height!==768||!meta.hasAlpha)throw Error(`Invalid ${file}: expected transparent 768x768 WebP`);
  assets[view]={file:`quad-industrial-${view}.webp`,sha256:digest(file),dimensions:[meta.width,meta.height]};
}
if(!existsSync(blend))throw Error(`Missing editable Blender source ${blend}`);
const output={version:1,identity:'industrial-quadrotor',source:'visual/blender/quad_mechanism.py',source_sha256:sourceHash,
  blend:'visual/blender/quad_mechanism.blend',blend_sha256:digest(blend),engine:'Blender Cycles',samples:48,
  transparent:true,assets};
if(manifestOnly&&prior&&JSON.stringify(prior)!==JSON.stringify(output))throw Error('Quadrotor source or compiled assets differ from the approved manifest');
writeFileSync(manifestPath,JSON.stringify(output,null,2)+'\n');
console.log('Verified industrial quadrotor side and top assets');
