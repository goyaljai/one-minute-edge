import {renderMedia,selectComposition,renderStill} from '@remotion/renderer';
import {readFileSync,existsSync,writeFileSync,renameSync} from 'node:fs';
import {resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
import {plan} from './plan.mjs';

const folder=resolve(process.argv[2]);
const mode=process.argv[3]??'final';
const inputProps=plan.parse(JSON.parse(readFileSync(resolve(folder,'plan.json'))));
const serveUrl=resolve(process.env.STUDIO_VISUAL_BUNDLE??'visual-bundle');
const browserExecutable=process.env.STUDIO_CHROMIUM??resolve('chromium/chrome-headless-shell');
const config={inputProps,serveUrl,browserExecutable,logLevel:'error',timeoutInMilliseconds:30000};
const composition=await selectComposition({...config,id:'VisualFilm'});
if(mode==='stills'){
  let frame=0;
  for(const [index,scene] of inputProps.scenes.entries()){
    await renderStill({...config,composition,frame:frame+Math.floor(scene.frames*.6),output:resolve(folder,'scene-'+index+'.png')});
    frame+=scene.frames;
  }
} else {
  const preview=mode==='preview';
  const silent=mode==='silent';
  const video=resolve(folder,mode+'-video.mp4');
  const audio=resolve(folder,'dialogue.wav');
  if(!silent&&!existsSync(audio))throw Error('Missing narration');
  const progress=resolve(folder,'render-progress.json');
  let last=-1;
  await renderMedia({...config,composition,codec:'h264',outputLocation:video,muted:true,concurrency:1,
    scale:preview?.5:1,crf:preview?26:18,x264Preset:'veryfast',imageFormat:'jpeg',jpegQuality:94,
    onProgress:({renderedFrames})=>{
      const total=composition.durationInFrames;
      const percent=Math.floor(renderedFrames/total*100);
      if(percent<=last)return;
      last=percent;
      writeFileSync(progress+'.tmp',JSON.stringify({mode,renderedFrames,total}));
      renameSync(progress+'.tmp',progress);
    }});
  if(silent){
    renameSync(video,resolve(folder,mode+'.mp4'));
    process.exit(0);
  }
  const encoded=resolve(folder,mode+'.pending.mp4');
  execFileSync('ffmpeg',['-loglevel','error','-y','-i',video,'-i',audio,'-map','0:v','-map','1:a','-af','apad',
    '-c:v','copy','-c:a','aac','-ar','48000','-ac','2','-b:a','128k','-movflags','+faststart','-t',String(composition.durationInFrames/composition.fps),
    encoded],{timeout:60000});
  renameSync(encoded,resolve(folder,mode+'.mp4'));
}
