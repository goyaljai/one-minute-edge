import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
import {plan} from './plan.mjs';

const directory=resolve(process.argv[2]);
const source=JSON.parse(readFileSync(resolve(directory,'storyboard.json')));
const chapters=[
  {title:'Why does a drone spin?',type:'establishing',environment:'studio',camera:'push',frames:160,reason:'The quiet studio makes room for a question and a greeting.',character:{id:'bit',position:'left',gesture:'Greet'},diagram:{type:'rotors',labels:['Propellers','Body spins back']}},
  {title:'The frame twists back',type:'explanation',environment:'lab',camera:'locked',frames:250,reason:'The clean lab wall isolates the four motors and their net torque.',diagram:{type:'rotors',labels:['Same direction','Twists add up']}},
  {title:'Opposite pairs cancel',type:'comparison',environment:'lab',camera:'pan',frames:255,reason:'Keep the same viewpoint to make the two reversed motors easy to spot.',character:{id:'bit',position:'right',gesture:'PointLeft',cue:12},diagram:{type:'balance',labels:['Motor pairs','Twists add up','Torque cancels'],cue:30}},
  {title:'Lift without the spin',type:'conclusion',environment:'stage',camera:'push',frames:235,reason:'The warm stage leaves a clear space around the final takeaway.',character:{id:'bit',position:'left',gesture:'Celebrate',cue:137},diagram:{type:'lift',labels:['Air down','Lift up'],cue:40}},
];
const parts=[];
const target=900;
let excess=source.at(-1).end_frame-target;
if(excess<0)throw Error('Add dialogue instead of padding the video with silence');
for(const [i,scene] of chapters.entries()){
  const beats=i===3?source.slice(3):[source[i]];
  const first=beats[0].start_frame/30;
  const end=beats.at(-1).end_frame/30;
  scene.words=beats.flatMap(b=>b.words.map(w=>({...w,start:w.start-first,end:w.end-first})));
  const available=Math.floor((scene.words[0].start-.05)*30);
  const trim=Math.min(excess,Math.max(0,available));
  excess-=trim;
  scene.frames=Math.round((end-first)*30)-trim;
  for(const word of scene.words){
    word.start-=trim/30;
    word.end-=trim/30;
  }
  if(i===2){
    scene.diagram.cue=Math.floor(scene.words[3].start*30);
    scene.diagram.resultCue=Math.floor(scene.words.find(word=>word.text.includes('cancel')).start*30);
  }
  if(i===3){
    scene.character.cue=beats[0].end_frame-beats[0].start_frame-trim;
    scene.diagram.cue=Math.floor(scene.words.find(w=>w.text.includes('rise')).start*30);
  }
  parts.push('[0:a]atrim=start_sample='+(beats[0].start_frame+trim)*800+':end_sample='+beats.at(-1).end_frame*800+',asetpts=PTS-STARTPTS[v'+i+']');
}
if(excess)throw Error('Dialogue exceeds the available time');
const props=plan.parse({version:1,fps:30,width:1280,height:720,scenes:chapters});
writeFileSync(resolve(directory,'plan.json'),JSON.stringify(props,null,2));
const filter=parts.join(';')+';[v0][v1][v2][v3]concat=n=4:v=0:a=1[voice]';
execFileSync('ffmpeg',['-v','error','-y','-i',resolve(directory,'narration.wav'),'-filter_complex',filter,'-map','[voice]','-t','30',resolve(directory,'dialogue.wav')],{timeout:20000});
