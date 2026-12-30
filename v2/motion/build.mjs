import {bundle} from '@remotion/bundler';
import {execFileSync} from 'node:child_process';
import {mkdirSync, mkdtempSync, rmSync} from 'node:fs';
import {resolve} from 'node:path';
import sharp from 'sharp';
import {environment} from '../art/workshop.mjs';
import {trackFaces} from '../art/face.mjs';
import faces from '../art/face.json' with {type:'json'};

sharp.concurrency(1);
mkdirSync('.work', {recursive:true});
const publicDir = mkdtempSync(resolve('.work/plates-'));
try {
  execFileSync('python3', ['-B','-m','zipfile','-e','art/bit-plates.zip',publicDir]);
  for(const [name,count] of Object.entries({idle:60,'directed-pointup':48,celebrate:60})) {
    for(let frame=0; frame<count; frame++) {
      const filename = resolve(publicDir, 'bit', name, String(frame).padStart(3, '0')+'.webp');
      const {width,height,hasAlpha}=await sharp(filename).metadata();
      if(width!==480 || height!==480 || !hasAlpha) throw Error('Invalid Bit plate '+name+' '+frame);
    }
  }
  if(JSON.stringify(await trackFaces(resolve(publicDir,'bit')))!==JSON.stringify(faces))
    throw Error('Bit plates have changed. Recalibrate and review the face track before building.');
  await environment(publicDir);
  await bundle({entryPoint:resolve('motion/index.jsx'), outDir:resolve(process.argv.includes('--test')?'.work/test-bundle':'bundle'),
    rootDir:process.cwd(), publicDir, enableCaching:false, gitSource:null});
} finally {
  rmSync(publicDir, {recursive:true, force:true});
}
