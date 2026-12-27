import {readFileSync,writeFileSync,existsSync} from 'node:fs';
import {resolve} from 'node:path';
import {fromStoryboard,plan,environments,attachCaptions,directPresenter,speechMotion} from './plan.mjs';

const folder=resolve(process.argv[2]);
const path=resolve(folder,'plan.json');
const input=JSON.parse(readFileSync(resolve(folder,'storyboard.json')));
const storyPath=resolve(folder,'story.json');
const story=existsSync(storyPath)?JSON.parse(readFileSync(storyPath)):{};
const existing=existsSync(path);
const initial=existing?plan.parse(JSON.parse(readFileSync(path))):fromStoryboard(input,story.title);
if(process.argv[3]==='reel')Object.assign(initial,{width:1080,height:1920});
if(process.argv[3]==='editorial'){
  Object.assign(initial,{width:1280,height:720});
  delete initial.scenes[0].openingFocus;
}
const changes=JSON.parse(readFileSync(0,'utf8')||'{}');
for(const [key,environment] of Object.entries(changes)){
  const index=Number(key);
  if(!Number.isInteger(index)||!initial.scenes[index]||!Object.hasOwn(environments,environment))throw Error('Invalid scene override');
  initial.scenes[index].environment=environment;
  initial.scenes[index].reason='Selected by the viewer. '+environments[environment].reason;
}
const packetPath=resolve(folder,'packet.json');
const packet=existsSync(packetPath)?JSON.parse(readFileSync(packetPath)):{};
const directed=packet.presenter==='mixed'||(!existing&&packet.visual==='reel')?directPresenter(initial):initial;
if(directed.scenes.length===input.length){
  const rate=input[0].fps??24;
  for(const [i,scene] of directed.scenes.entries()){
    const beat=input[i];
    if(!scene.character||Math.abs((beat.end_frame-beat.start_frame)*30/rate-scene.frames)>1)continue;
    const mouth=speechMotion(beat,rate);
    if(mouth.length)scene.mouth=mouth;
  }
}
const timing=resolve(folder,'timing.json');
const cues=existsSync(timing)?JSON.parse(readFileSync(timing)).subtitle_cues:undefined;
writeFileSync(path,JSON.stringify(cues?.length?attachCaptions(directed,cues):plan.parse(directed),null,2));
