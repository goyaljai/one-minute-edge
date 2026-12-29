import {readFileSync,writeFileSync,existsSync,renameSync,unlinkSync} from 'node:fs';
import {resolve} from 'node:path';
import {createHash,randomBytes} from 'node:crypto';
import {fromStoryboard,plan,environments,attachCaptions,shiftCuesForPauses,directPresenter,directBlenderPresenter,speechMotion,directEmphasis,retainPickupScenes,retainPhysicalSubject,pacePosterClue,holdPreviewOutcome,holdLateFlowOutcome,stageConceptCloseup,selectTheme,rotateSceneBackdrops,preserveTraceIdentity,retainTraceIdentity,diversifyEvidenceSurfaces,diversifyProcessSurfaces,normalizeWorksheets,timeInvitation,holdClosingInvitation} from './plan.mjs';
import {selectedMascot} from './mascot-policy.mjs';
import {directV2} from './direction.mjs';

const folder=resolve(process.argv[2]);
const path=resolve(folder,'plan.json');
const input=JSON.parse(readFileSync(resolve(folder,'storyboard.json')));
const storyPath=resolve(folder,'story.json');
const story=existsSync(storyPath)?JSON.parse(readFileSync(storyPath)):{};
const existing=existsSync(path);
let initial=existing?plan.parse(JSON.parse(readFileSync(path))):fromStoryboard(input,story.title);
if(existing&&!existsSync(resolve(folder,'visual-feedback.json'))){
  // A visual revision made directly from an audio pickup may inherit artwork
  // from an older worker that re-art-directed the pickup by mistake. Recover
  // the approved pre-pickup surfaces where the spoken words are unchanged;
  // the normal theme and explicit visual edits still run below. A reviewed
  // repair already has an intentional plan; never restore pre-pickup art
  // over its approved corrections.
  const statePath=resolve(folder,'state.json');
  const source=existsSync(statePath)?JSON.parse(readFileSync(statePath)).source:null;
  const parent=source&&resolve(folder,'..',source);
  const parentDraft=parent&&resolve(parent,'draft.json');
  const parentState=parent&&resolve(parent,'state.json');
  if(parentDraft&&existsSync(parentDraft)&&JSON.parse(readFileSync(parentDraft)).audio_retry&&existsSync(parentState)){
    const prior=JSON.parse(readFileSync(parentState)).source;
    const approved=prior&&resolve(folder,'..',prior,'plan.json');
    if(approved&&existsSync(approved))initial=retainPickupScenes(initial,JSON.parse(readFileSync(approved)));
  }
}
if(process.argv[3]==='reel')Object.assign(initial,{width:1080,height:1920});
if(process.argv[3]==='editorial'){
  Object.assign(initial,{width:1280,height:720});
  delete initial.scenes[0].openingFocus;
  delete initial.reelStyle;
}
const changes=JSON.parse(readFileSync(0,'utf8')||'{}');
for(const [key,environment] of Object.entries(changes)){
  const index=Number(key);
  if(!Number.isInteger(index)||!initial.scenes[index]||!Object.hasOwn(environments,environment))throw Error('Invalid scene override');
  initial.scenes[index].environment=environment;
  initial.scenes[index].backdrop=environment;
  initial.scenes[index].reason='Selected by the viewer. '+environments[environment].reason;
}
const packetPath=resolve(folder,'packet.json');
const packet=existsSync(packetPath)?JSON.parse(readFileSync(packetPath)):{};
const policyPath=process.env.STUDIO_DATA&&resolve(process.env.STUDIO_DATA,'visual-policy.json');
const policy=policyPath&&existsSync(policyPath)?JSON.parse(readFileSync(policyPath)):{};
const recoverIncompleteReel=existing&&!existsSync(resolve(folder,'visual-ready.json'))&&packet.visual==='reel'&&(
  policy.reelStyle==='editorial'&&initial.reelStyle!=='editorial'||
  policy.depthStyle===true&&initial.depthStyle!==true||
  policy.productionVersion===2&&initial.productionVersion!==2||
  policy.openingPlate===true&&initial.scenes[0]?.openingPlate!==true||
  (policy.mascot==='rive'||policy.mascot==='blender')&&initial.mascot!==policy.mascot);
const initializeStyle=!existing||recoverIncompleteReel;
if(process.argv[3]==='reel'){
  if(policy.reelStyle==='editorial'&&initializeStyle)initial.reelStyle=policy.reelStyle;
  if(policy.depthStyle===true&&initializeStyle)initial.depthStyle=true;
  if((policy.productionVersion===2&&initializeStyle)||packet.production_version===2)initial.productionVersion=2;
  const mascot=selectedMascot(policy,packet,!initializeStyle);
  if(mascot)initial.mascot=mascot;
  if(packet.topic&&((policy.topicThemes&&!initial.theme)||(packet.run_id&&packet.refresh_theme===packet.run_id))){
    const seed=createHash('sha256').update(packet.topic.trim().toLowerCase()).digest();
    initial.theme=selectTheme(packet.topic,seed);
  }
}else delete initial.theme;
const refreshTheme=packet.run_id&&packet.refresh_theme===packet.run_id;
initial=preserveTraceIdentity(initial);
if(initial.productionVersion===2){
  const statePath=resolve(folder,'state.json');
  let source=existsSync(statePath)?JSON.parse(readFileSync(statePath)).source:null;
  const seen=new Set();
  while(/^[a-f0-9]{32}$/.test(source)&&!seen.has(source)){
    seen.add(source);
    const parent=resolve(folder,'..',source);
    const previous=resolve(parent,'plan.json');
    if(existsSync(previous)){
      initial=retainTraceIdentity(initial,JSON.parse(readFileSync(previous)));
      if(initial.scenes.some(shot=>shot.diagram?.traceBack))break;
    }
    const state=resolve(parent,'state.json');
    if(!existsSync(state))break;
    source=JSON.parse(readFileSync(state)).source;
  }
}
const staged=normalizeWorksheets((initializeStyle||refreshTheme)&&initial.theme&&packet.visual==='reel'?
  diversifyProcessSurfaces(diversifyEvidenceSurfaces(rotateSceneBackdrops(initial,packet.topic))):initial);
let directed=packet.presenter==='mixed'||(initializeStyle&&packet.visual==='reel')?directPresenter(staged):staged;
if(initializeStyle||refreshTheme)directed=stageConceptCloseup(retainPhysicalSubject(directed));
const draftPath=resolve(folder,'draft.json');
if(!existing&&existsSync(draftPath)&&JSON.parse(readFileSync(draftPath)).audio_retry){
  let source=JSON.parse(readFileSync(resolve(folder,'state.json'))).source;
  const seen=new Set();
  while(/^[a-f0-9]{32}$/.test(source)&&!seen.has(source)){
    seen.add(source);
    const parent=resolve(folder,'..',source);
    const previous=resolve(parent,'plan.json');
    if(existsSync(previous)){
      directed=retainPickupScenes(directed,JSON.parse(readFileSync(previous)));
      break;
    }
    const state=resolve(parent,'state.json');
    if(!existsSync(state))break;
    source=JSON.parse(readFileSync(state)).source;
  }
}
// Audio pickups may restore a prior scene. Apply the current mascot's
// direction after that merge so the recorded plan matches the renderer.
directed=directBlenderPresenter(directed);
if(directed.scenes.length===input.length){
  const rate=input[0].fps??24;
  for(const [i,scene] of directed.scenes.entries()){
    const beat=input[i];
    if(Math.abs((beat.end_frame-beat.start_frame)*30/rate-scene.frames)>1)continue;
    if(directed.reelStyle){
      scene.emphasis=directEmphasis(scene,beat,rate);
      timeInvitation(scene);
    }
    if(!scene.character)continue;
    const mouth=speechMotion(beat,rate);
    if(mouth.length)scene.mouth=mouth;
  }
}
if(packet.discovery){
  const first=directed.scenes[0];
  first.discovery=process.argv[3]==='reel';
  if(first.discovery&&directed.reelStyle==='editorial'&&
    (packet.opening_plate===true||(initializeStyle&&policy.openingPlate===true)))first.openingPlate=true;
  if(first.openingPlate&&!first.posterObject){
    const objects={phone:'phone',chat:'phone',chip:'chip',book:'book',box:'box',target:'target',quad:'quad',stack:'folder',folder:'folder'};
    first.posterObject=input.slice(0,4).map(beat=>objects[beat.prop]).find(Boolean);
  }
  const last=directed.scenes.at(-1);
  last.invitation={app:packet.app,language:packet.language,hook:'',simple:true,cue:0};
  if(packet.store_url)last.invitation.url=packet.store_url;
}
if(packet.discovery&&packet.visual==='reel')directed=holdClosingInvitation(directed);
for(const scene of directed.scenes){
  const flight=scene.diagram?.flight;
  if(flight!=='spin'&&flight!=='assembly')continue;
  const reverse=scene.words.find(word=>/^revers/i.test(word.text));
  if(!reverse)continue;
  const cue=Math.min(scene.frames-1,Math.round(reverse.start*30));
  if(flight==='spin'&&scene.diagram.previewCue===undefined)scene.diagram.previewCue=cue;
  if(flight==='assembly'&&scene.diagram.diagonalCue===undefined)scene.diagram.diagonalCue=cue;
}
const timing=resolve(folder,'timing.json');
const cues=existsSync(timing)?JSON.parse(readFileSync(timing)).subtitle_cues:undefined;
directed=holdPreviewOutcome(pacePosterClue(directed));
directed=holdLateFlowOutcome(directed);
directed=directV2(directed);
const captioned=cues?.length?attachCaptions(directed,shiftCuesForPauses(directed,cues)):plan.parse(directed);
// A worker retry must be able to replace a plan left by a different process.
// Keep the replacement in the same directory so rename is atomic on the VPS.
const temporary=path+'.'+process.pid+'.'+randomBytes(4).toString('hex')+'.tmp';
try{
  writeFileSync(temporary,JSON.stringify(captioned,null,2),{mode:0o600});
  renameSync(temporary,path);
}catch(error){
  try{unlinkSync(temporary)}catch{}
  throw error;
}
