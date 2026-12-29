import QRCode from 'qrcode';
import React from 'react';
import {AbsoluteFill, Sequence, Freeze, Img, staticFile, useCurrentFrame, interpolate, spring, useVideoConfig} from 'remotion';
import {RemotionRiveCanvas} from '@remotion/rive';
import {AnimatedSubtitle} from '../subtitles/AnimatedSubtitle';
import {Diagram} from './graphics';
import {PosterArtifact,posterObjectForBackdrop} from './PosterArtifact';
import {TextArtifact,TypedSourceArtifact} from './TextArtifact';
import {typedSourceSteps} from './typed-source.mjs';
import {repeatsPriorOutcome} from './carry.mjs';
import {ProcessStage} from './ProcessStage';
import {v2Tokens,sceneDirection,presenterAt,canStageProcess} from './direction.mjs';
import {BlenderBit} from './blender/BlenderBit';
import {bitGuideCue} from './blender/timeline.mjs';
import {bitGround,bitLanding} from './backdrop-ground.mjs';
import {plan, headingAt, visualEvidenceLayer} from './plan.mjs';
import registry from './assets/manifest.json';

const bitAnimations=registry.assets.find(asset=>asset.id==='bit.riv').animations;

const paper='#fffdf7';
const ease=(f,a,b)=>interpolate(f,[a,b],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});

export function EnvironmentLayer({environment,backdrop,camera,layers,frames,theme,sceneType,editorial,continuityFocus,v2=false}){
  const f=useCurrentFrame();
  const {width,height}=useVideoConfig();
  const t=ease(f,0,frames);
  const editorialDistance=v2?(sceneType==='detail'?1.10:sceneType==='comparison'?1.035:1.018):1.018;
  const zoom=camera==='push'?editorialDistance+.025*t:editorialDistance;
  const pan=camera==='pan'?14*(t-.5):0;
  const room=height>width&&backdrop?backdrop:theme&&height>width&&(['establishing','detail'].includes(sceneType)||continuityFocus)?theme.backdrop:environment;
  return <AbsoluteFill style={{background:'#102e30',overflow:'hidden'}}>
    <Img src={staticFile(room+(height>width?'-reel':'')+'.webp')} style={{width:'100%',height:'100%',transform:'translateX('+pan+'px) scale('+zoom+')'}}/>
    {theme&&<AbsoluteFill style={{background:'linear-gradient(145deg, hsl('+theme.color+' 35% 24% / .54), transparent 78%)'}}/>}
    {layers.lighting&&<AbsoluteFill style={{background:'linear-gradient(180deg,#06152138,transparent 60%,#0a161638)'}}/>}
    {editorial&&<AbsoluteFill style={{background:'linear-gradient(180deg,#07162182,transparent 48%,#07162130 65%,transparent 88%)'}}/>}
    {v2&&<AbsoluteFill style={{background:'radial-gradient(ellipse at 45% 36%,transparent 24%,#071C2944 85%)'}}/>}
    {layers.parallax&&<div style={{position:'absolute',bottom:-75,left:-16,width:1340,height:130,background:'linear-gradient(transparent,#09212655)',transform:'translateX('+pan*1.6+'px)'}}/>}
  </AbsoluteFill>
}

export function MascotCharacter({character,words,environment,backdrop,mascot,diagram,frames,mouth,openingFocus,editorial,discovery,openingPlate,openingEvidence=false,detailFocus=false,continuousCharacter=false,v2Scene=null}){
  const f=useCurrentFrame();
  const {fps,height}=useVideoConfig();
  const portrait=height===1920;
  const entrance=mascot==='blender'&&continuousCharacter?1:spring({frame:f,fps,config:{damping:21,stiffness:135,mass:.75}});
  const position=character.position;
  const side=position==='left'?-1:position==='right'?1:0;
  const lead=portrait&&(!!openingFocus||discovery);
  const gesturing=f>=character.cue;
  const cues=diagram?[diagram.beforeCue,diagram.cue,diagram.finalCue,diagram.resultCue,diagram.levelCue,diagram.challenge?.frame,diagram.challenge?.answer,...(diagram.presses??[]),...(diagram.steps??[]).map(step=>step.frame),...(diagram.states??[]).map(state=>state.frame)].filter(Number.isInteger):[];
  const lastCue=Math.max(-Infinity,...cues.filter(cue=>cue<=f));
  const reacting=f-lastCue<Math.round(fps*(mascot==='blender'?1.55:.95));
  const holdResult=diagram?.after&&lastCue===(diagram.finalCue??diagram.cue)&&f-lastCue<fps*3;
  const pointingNow=reacting||holdResult;
  const pointing=character.gesture==='PointLeft'||character.gesture==='PointRight';
  // A guide presenting a timed process can point at its decisive board state.
  // Use an existing finite 3D pose and the scene's frame cues; no wall clock or
  // new character art is needed. A late final cue uses the preceding step so
  // the gesture has time to read before the shot ends.
  const guidedCue=mascot==='blender'?bitGuideCue(character,diagram,frames):null;
  const guidedPoint=Number.isInteger(guidedCue)&&f>=guidedCue&&f<guidedCue+48;
  const gesture=pointing&&cues.length?(pointingNow?character.gesture:'Talk'):gesturing?character.gesture:'Idle';
  const cel=({PointRight:1,PointLeft:2,Celebrate:3,Greet:3})[gesture]??0;
  const time=(f+.5)/fps;
  const sound=mouth?.find(v=>v.start<=time&&v.end>time);
  const talk=mouth?.length?!!sound:words.some(w=>w.start<=time&&w.end>time);
  const shape=sound?.shape;
  const performance=v2Scene&&!openingPlate&&!v2Scene.invitation?presenterAt(v2Scene,f,talk):null;
  const opening=({aa:12,O:11,U:8,E:7,I:5,PP:0,FF:2})[shape]??4;
  const mouthScale=editorial&&mascot==='rive'?1.22:1;
  const spread=shape==='O'||shape==='U'?10:18;
  // Rive supplies the body gesture. The recorded speech controls the mouth
  // independently, including while the pointing animation is held.
  const animation=gesture==='Talk'?'Idle':gesture;
  const blenderGesture=guidedPoint?'PointUp':pointing&&diagram?
    (talk?'Talk':'Idle'):
    gesture==='Talk'?(talk?'Talk':'Idle'):animation;
  const poseFrame=Math.max(0,f-(guidedPoint?guidedCue:pointingNow?lastCue:character.cue));
  const riveFrame=animation==='Idle'?f:Math.min(poseFrame,gesture==='Celebrate'?58:gesture==='Greet'?80:38);
  const mouthAngle=gesture==='Greet'?interpolate(riveFrame,[0,23,46,80],[-.04,.05,-.04,0]):
    pointing&&gesture===character.gesture?(-side)*interpolate(riveFrame,[0,25,90],[0,-.05,0]):0;
  const mouthY=gesture==='Celebrate'?interpolate(riveFrame,[0,16,32,45,58],[0,-43,0,-24,0]):
    animation==='Idle'?(-7*Math.sin(Math.PI*f/60)**2):0;
  const reaction=reacting?Math.sin(Math.PI*ease(f-lastCue,0,18)):lead?Math.sin(Math.PI*ease(f,3,24)):0;
  const tilt=Math.sin(f*.11)*1.3+reaction*side*4;
  const lift=gesture==='Celebrate'?Math.sin(Math.PI*ease(f-character.cue,0,25))*23:0;
  const offset=side*(portrait?42:85)*(1-entrance);
  const aim=portrait&&pointing&&gesture===character.gesture?side*8*ease(f-Math.max(0,lastCue),0,6):0;
  const angle=performance?0:mascot==='blender'?
    Math.sin(f*.10)*1.2+reaction*side*1.8:
    gesture==='Greet'?Math.sin(f*.19)*3:tilt+aim;
  const width=performance&&portrait?390:mascot==='blender'&&portrait?
    openingPlate?(openingEvidence?420:650):detailFocus?410:character.guide?(diagram?.flight||diagram?.subjectFlight)?450:diagram?.type==='flow'?530:570:lead?500:480:
    openingPlate?580:lead?442:character.guide?(portrait?390:230):portrait?(position==='center'?460:348):position==='center'?390:344;
  const landing=mascot==='blender'&&portrait&&v2Scene&&!openingPlate&&!v2Scene.invitation?
    bitLanding[backdrop??environment]?.[position]:undefined;
  const x=landing??(performance&&portrait?(position==='right'?540:90):openingPlate?(openingEvidence?-25:155):detailFocus?95:lead?(side<0?100:side>0?438:272):portrait?(character.guide?230:position==='left'?123:position==='right'?537:265):position==='left'?106:position==='right'?830:445);
  const table={studio:1620,lab:1515,stage:1580,workspace:1575};
  // Backdrop artwork has its own tabletop or ground line. Place the exported
  // Bit silhouette on that plane instead of using the storyboard room name.
  const baseline=performance&&portrait?1710:mascot==='blender'&&portrait?
    (openingPlate?(openingEvidence?1680:1650):bitGround[backdrop??environment]??1600):
    openingPlate?1650:lead?1660:portrait?(position==='center'?935:table[environment]):527;
  return <div style={{position:'absolute',left:x,top:baseline-width,width,height:width}}>
    {mascot!=='blender'&&portrait&&(environment==='stage'||position==='center'||character.guide)&&<div style={{position:'absolute',bottom:0,left:'5%',width:'90%',height:44,background:'linear-gradient(#467072,#152e39)',borderRadius:'50%',boxShadow:'0 7px 0 #102836, 0 14px 18px #08172255'}}/>}
    <div style={{position:'absolute',bottom:mascot==='blender'?width*.09-10:18,left:'18%',width:'64%',height:14,background:'#05142488',filter:'blur(8px)',borderRadius:'50%'}}/>
    <div style={{position:'absolute',inset:0,transform:'translate('+offset+'px,'+(performance?20*(1-entrance)-performance.reaction*2:-lift+20*(1-entrance)-reaction*5)+'px) rotate('+angle+'deg)',opacity:mascot==='blender'||lead?1:.6+.4*ease(f,0,9),transformOrigin:'50% 90%'}}>
      {mascot==='blender'?<BlenderBit gesture={performance?.gesture??blenderGesture} frame={performance?performance.frame:blenderGesture==='Talk'||blenderGesture==='Idle'?f:poseFrame} talking={talk} shape={shape} directed={!!performance} mirror={landing!==undefined&&landing>540}/>:
      mascot==='rive'?<Freeze frame={riveFrame}>
        <RemotionRiveCanvas key={animation} src={staticFile('bit.riv')} artboard="Bit" animation={bitAnimations.indexOf(animation)} fit="fill" enableRiveAssetCdn={false} style={{width:'100%',height:'100%'}}/>
      </Freeze>:
      <div style={{height:'100%',width:'100%',position:'relative',overflow:'hidden'}}>
        <Img src={staticFile('bit.png')} style={{position:'absolute',width:'200%',height:'200%',left:cel%2?-width:0,top:cel>1?-width:0}}/>
      </div>}
      {talk&&mascot!=='blender'&&<div style={{position:'absolute',inset:0,transform:mascot==='rive'?'translateY('+mouthY*width/660+'px) rotate('+mouthAngle+'rad)':undefined}}>
        <svg viewBox="0 0 48 36" style={{position:'absolute',left:[51.36,51.04,48,46.9][cel]+'%',top:'41.4%',transform:'translate(-50%,-50%)',width:width*.082*mouthScale,height:width*.0615*mouthScale}}>
          <ellipse cx="24" cy="18" rx="24" ry="18" fill="#07152f"/>
          <path d={'M'+(24-spread)+' 16 Q24 '+(18-opening)+' '+(24+spread)+' 16 Q24 '+(22+opening)+' '+(24-spread)+' 16Z'} stroke="#6ef1ef" strokeWidth="2.5" fill="#12475a"/>
          {opening>6&&<path d="M17 20 Q24 24 31 20" stroke="#ed9e80" strokeWidth="3" fill="none" strokeLinecap="round"/>}
        </svg>
      </div>}
    </div>
  </div>
}

function ListingCode({url,size}){
  const modules=React.useMemo(()=>QRCode.create(url,{errorCorrectionLevel:'M'}).modules,[url]);
  const cells=[];
  for(let row=0;row<modules.size;row++)for(let col=0;col<modules.size;col++){
    if(modules.get(row,col))cells.push(`M${col+4} ${row+4}h1v1h-1z`);
  }
  return <svg width={size} height={size} viewBox={`0 0 ${modules.size+8} ${modules.size+8}`} shapeRendering="crispEdges">
    <rect width="100%" height="100%" fill="white"/><path d={cells.join(' ')} fill="black"/>
  </svg>
}
function DownloadInvitation({invitation,portrait}){
  const frame=useCurrentFrame();
  const cue=invitation.cue??0;
  const enter=invitation.simple?1:cue ? .85+.15*ease(frame,cue,cue+7) : ease(frame,0,9);
  const questionEnter=invitation.simple?1:ease(frame,cue+3,cue+12);
  const appEnter=invitation.simple?1:ease(frame,cue+10,cue+19);
  const codeEnter=invitation.simple?1:ease(frame,cue+17,cue+26);
  if(invitation.simple)return <div style={{position:'absolute',left:portrait?98:660,top:portrait?310:92,
      width:portrait?804:540,boxSizing:'border-box',display:'grid',justifyItems:'center',gap:portrait?24:16,
      textAlign:'center',padding:portrait?'42px 38px 38px':'22px 24px',borderRadius:portrait?34:24,
      background:paper,color:'#173D35',boxShadow:'0 20px 44px #0615217a',opacity:enter,
      transform:'translateY('+(1-enter)*18+'px)'}}>
    <div style={{fontSize:portrait?39:25,lineHeight:1.12,color:'#397365',opacity:questionEnter,
      transform:'translateY('+(1-questionEnter)*9+'px)'}}>
      {invitation.language==='hinglish'?'Aise aur content chahiye?':'Want more content like this?'}
    </div>
    <div style={{fontSize:portrait?71:42,lineHeight:1.05,letterSpacing:'-0.025em',overflowWrap:'anywhere',
      opacity:appEnter,transform:'translateY('+(1-appEnter)*11+'px)'}}>{invitation.app}</div>
    <div style={{width:'100%',height:portrait?9:6,borderRadius:8,background:'#F5A77E'}}/>
    <div style={{display:'flex',alignItems:'center',justifyContent:'center',gap:portrait?18:12,
      width:'100%',boxSizing:'border-box',padding:portrait?'21px 24px':'15px 18px',borderRadius:portrait?24:18,
      background:'#173D35',color:paper,fontSize:portrait?40:25,lineHeight:1.15,
      opacity:appEnter,transform:'translateY('+(1-appEnter)*9+'px)'}}>
      <svg width={portrait?37:27} height={portrait?37:27} viewBox="0 0 40 40" fill="none" stroke="currentColor" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M20 4v21M10 16l10 10 10-10M5 27v9h30v-9"/>
      </svg>
      {invitation.language==='hinglish'?'Google Play se download kijiye':'Download on Google Play'}
    </div>
    {invitation.url&&<div style={{display:'grid',justifyItems:'center',gap:portrait?9:6,opacity:codeEnter}}>
      <ListingCode url={invitation.url} size={portrait?245:145}/>
      <div style={{fontSize:portrait?26:17,color:'#397365'}}>
        {invitation.language==='hinglish'?'Ya doosre device se scan karein':'Or scan from another device'}
      </div>
    </div>}
  </div>
  const action=invitation.language==='hinglish'?'Download karo':'Download';
  return <div style={{position:'absolute',left:portrait?126:816,top:portrait?1280:255,
      width:portrait?732:400,padding:portrait?'28px 24px':'22px 18px',borderRadius:32,
      background:paper,color:'#173D35',textAlign:'center',boxShadow:'0 12px 26px #071a2844',
      opacity:enter,transform:'translateY('+(1-enter)*16+'px)'}}>
    <div style={{fontSize:portrait?44:32,lineHeight:1.15}}>{invitation.app}</div>
    <div style={{background:'#174D42',color:paper,borderRadius:22,marginTop:16,padding:'12px 18px',
      fontSize:portrait?48:34,display:'flex',alignItems:'center',justifyContent:'center',gap:18}}>
      <svg width="40" height="40" viewBox="0 0 40 40" fill="none" stroke="currentColor" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round">
        <path d="M20 4v21M10 16l10 10 10-10M5 27v9h30v-9"/>
      </svg>
      {action}
    </div>
  </div>
}

function ContrastCarry({clue,opacity}){
  const label=value=>{
    const [name,...parts]=value.split('·');
    return parts.length?{name:name.trim(),value:parts.join('·').trim()}:{name:'',value};
  };
  const pair=[label(clue.before),label(clue.after)];
  return <div style={{position:'absolute',left:92,top:262,width:896,height:70,
    display:'grid',gridTemplateColumns:'1fr 68px 1fr',alignItems:'center',gap:7,
    opacity,pointerEvents:'none'}}>
    {pair.map((item,i)=><div key={i} style={{gridColumn:i?3:1,gridRow:1,height:66,boxSizing:'border-box',display:'flex',
      flexDirection:'column',alignItems:'center',justifyContent:'center',padding:'8px 12px',
      borderRadius:18,background:i?'#F5A77E':'#FFFDF7',color:'#173D35',
      boxShadow:'0 12px 24px #06152177',textAlign:'center',overflow:'hidden'}}>
      {item.name&&<div style={{fontSize:18,lineHeight:1.05,textTransform:'uppercase'}}>{item.name}</div>}
      <div style={{fontSize:Math.min(39,700/item.value.length),lineHeight:1.06,fontWeight:900}}>{item.value}</div>
    </div>)}
    <div style={{gridColumn:2,gridRow:1,textAlign:'center',fontSize:55,color:'#F5A77E',
      textShadow:'0 3px 8px #071a28',fontWeight:900}}>≠</div>
  </div>;
}

export function VisualScene({scene,layers,mascot,theme,editorial,depthStyle=false,motionOffset=0,continuityFocus=false,continuousCharacter=false,carryPoster=null,priorScene=null,traceEvidence=null,productionVersion}){
  const f=useCurrentFrame();
  const typedSteps=typedSourceSteps(scene);
  const stagedInput=scene.artifact?.phase==='input'&&scene.diagram&&
    Number.isInteger(scene.artifact.revealCue)&&scene.artifact.revealCue>0;
  const inputCue=stagedInput?scene.artifact.revealCue:0;
  const evidenceLayer=visualEvidenceLayer(scene,f);
  const showArtifact=evidenceLayer==='artifact';
  const showDiagram=evidenceLayer==='diagram';
  const contextRow=stagedInput&&showArtifact&&scene.diagram?.type==='comparison'?
    scene.diagram.states?.filter(item=>item.frame<=inputCue).at(-1)?.rows?.[0]:null;
  const expectedRow=scene.artifact?.phase==='output'&&scene.artifact.outputText.length<=70&&scene.diagram?.type==='comparison'?
    scene.diagram.states?.filter(item=>item.frame<=scene.artifact.revealCue).at(-1)?.rows?.[1]:null;
  const portrait=useVideoConfig().height===1920;
  const v2=productionVersion===2&&portrait;
  const poster=!!(editorial&&portrait&&scene.openingPlate);
  const posterObject=scene.posterObject||posterObjectForBackdrop(scene.backdrop||theme?.backdrop||scene.environment);
  const openingEvidence=poster&&(posterObject==='quad'&&v2||posterObject==='phone'&&scene.posterClue?.kind==='contrast'||scene.artifact?.phase==='preview');
  const carry=Boolean(editorial&&portrait&&carryPoster?.posterClue?.kind==='contrast'&&carryPoster.posterObject==='phone'&&
    scene.diagram?.type==='flow'&&scene.diagram?.steps?.length>=2&&scene.diagram?.setup);
  const firstStep=scene.diagram?.steps?.[0]?.frame;
  const lastStep=scene.diagram?.steps?.at(-1)?.frame;
  const carryEnd=carry?(Number.isInteger(lastStep)?Math.min(scene.frames-5,lastStep):
    Number.isInteger(firstStep)?Math.min(scene.frames-10,Math.max(18,firstStep)):Math.min(40,scene.frames-10)):0;
  const carryLeave=carry?ease(f,Math.max(0,carryEnd-8),carryEnd+4):1;
  const enter=scene.type==='establishing'?1:.85+.15*ease(f,0,9);
  const position=scene.character?.position;
  const diagramFocus=scene.discovery||continuityFocus||scene.type==='detail'&&(depthStyle||!!scene.diagram?.flight);
  const physicalFlow=Boolean(scene.diagram?.subjectFlight);
  const flightDiagram=Boolean(scene.diagram?.flight||physicalFlow);
  const detailFocus=Boolean(portrait&&depthStyle&&scene.type==='detail'&&scene.diagram&&!flightDiagram);
  const diagramTop=v2?v2Tokens.diagramTop:detailFocus?305:portrait&&depthStyle?(flightDiagram?(scene.type==='detail'||physicalFlow?390:420):330):portrait?(diagramFocus?395:448):144;
  const diagramHeight=v2?v2Tokens.diagramHeight:detailFocus?610:portrait&&depthStyle?(flightDiagram?(scene.type==='detail'||physicalFlow?610:520):480):portrait?(diagramFocus?620:475):354;
  const resultCue=scene.diagram?.states?.at(-1)?.frame??scene.diagram?.finalCue??scene.diagram?.resultCue??
    (scene.diagram?.after||scene.diagram?.afterFlight?scene.diagram?.cue:undefined);
  const priorStep=priorScene?.diagram?.steps?.at(-1);
  const priorHold=priorStep&&priorScene.frames-priorStep.frame;
  const outcomeCarry=Boolean(editorial&&portrait&&scene.type==='comparison'&&priorScene?.diagram?.type==='flow'&&
    priorScene.diagram.setup&&priorStep?.label&&!priorStep.label.includes('←')&&priorHold>0&&priorHold<36&&
    !repeatsPriorOutcome(priorScene,scene));
  const outcomeFrames=outcomeCarry?Math.min(30,36-priorHold):0;
  const stageResult=v2?sceneDirection(scene).result:resultCue;
  const resultEmphasis=depthStyle&&Number.isInteger(stageResult)?ease(f,stageResult,stageResult+10):0;
  const title=scene.invitation?.hook||headingAt(scene,f);
  const width=v2?v2Tokens.diagramWidth:detailFocus?930:portrait?840:position?680:860;
  const left=v2?v2Tokens.diagramLeft:detailFocus?75:portrait?72:position==='left'?495:position==='right'?105:210;
  const titleLeft=portrait?80:left;
  const titleWidth=portrait?824:scene.diagram?width:1280;
  const cues=[];
  let words=[];
  for(const [i,word] of scene.words.entries()){
    words.push(word);
    if(words.length>=7||/[.!?]$/.test(word.text)||i===scene.words.length-1){
      cues.push({start:words[0].start,end:word.end,words});
      words=[];
    }
  }
  return <AbsoluteFill style={{fontFamily:'Nunito, Arial, sans-serif',fontWeight:800,color:paper}}>
    <EnvironmentLayer {...scene} camera={openingEvidence?'locked':poster?'push':scene.camera} layers={layers} theme={theme} sceneType={scene.type} editorial={editorial} continuityFocus={continuityFocus} v2={v2}/>
    {v2&&!poster&&(scene.diagram||scene.artifact)&&<div style={{position:'absolute',left:left+25,top:diagramTop+diagramHeight-25,width:width-50,height:38,borderRadius:'50%',background:'#04192355',filter:'blur(18px)'}}/>}
    {!scene.discovery&&scene.openingFocus&&<div style={{position:'absolute',left:80,top:172,width:824,height:58,
      textAlign:'center',fontSize:Math.min(42,1140/scene.openingFocus.length),lineHeight:'58px',
      color:theme?'hsl('+theme.color+' 75% 86%)':'#ffdc9d',textShadow:'0 2px 8px #081a25',whiteSpace:'nowrap',
      opacity:.85+.15*ease(f,0,8),transform:'translateY('+(1-ease(f,0,8))*6+'px)'}}>
      {scene.openingFocus}
    </div>}
    {poster&&<div style={{position:'absolute',left:0,top:245,width:'100%',height:1040,background:'linear-gradient(180deg,#081a2500,#081a2588 30%,#081a2599 72%,#081a2500)',pointerEvents:'none'}}/>}
    {poster&&<div style={{position:'absolute',left:110,top:400,width:108,height:8,borderRadius:8,background:'#F5A77E',boxShadow:'0 3px 18px #08182566'}}/>}
    {poster&&scene.artifact&&<div style={{position:'absolute',left:64,top:742,width:952,height:525,
      filter:'drop-shadow(0 22px 20px #04131b77)'}}><TextArtifact artifact={scene.artifact}/></div>}
    {poster&&!scene.artifact&&<PosterArtifact backdrop={scene.backdrop||theme?.backdrop}
      object={posterObject} clue={scene.posterClue} premium={v2}/>}
    {carry&&<ContrastCarry clue={carryPoster.posterClue} opacity={1-carryLeave}/>}
    {(!scene.invitation||(!scene.invitation.simple&&scene.invitation.hook))&&<div style={{position:'absolute',left:poster?110:portrait||scene.diagram?titleLeft:0,width:poster?860:titleWidth,top:poster?450:portrait?depthStyle?190:245:scene.diagram?68:46,textAlign:poster?'left':'center',fontSize:poster?(title.length>62?61:title.length>42?70:82):portrait?(title.length>50?46:title.length>=28?52:68):title.length>30?43:54,lineHeight:poster?1.07:1.13,letterSpacing:poster?'-0.025em':undefined,whiteSpace:'pre-line',textWrap:'balance',textShadow:poster?'0 4px 18px #06152188':'0px 3px 12px #0E202455',transform:'translateY('+(1-enter)*14+'px)',opacity:enter}}>{title}</div>}
    {!poster&&typedSteps&&<div style={{position:'absolute',left,top:diagramTop,width,height:diagramHeight,opacity:enter,
      transform:'translateY('+(1-enter)*10+'px)',filter:'drop-shadow(0 12px 16px #04131b66)'}}>
      <TypedSourceArtifact artifact={scene.artifact} steps={typedSteps}/></div>}
    {!poster&&!typedSteps&&showArtifact&&<div style={{position:'absolute',left,top:diagramTop,width,height:diagramHeight,opacity:enter,
      transform:'translateY('+(1-enter)*10+'px)',filter:'drop-shadow(0 12px 16px #04131b66)'}}><TextArtifact artifact={scene.artifact} expectedRow={expectedRow} v2={v2}/></div>}
    {contextRow&&<div style={{position:'absolute',left:left+16,top:diagramTop-53,maxWidth:width-32,padding:'9px 16px',borderRadius:12,
      background:'#FFDC8A',color:'#173D35',fontSize:22,fontWeight:900,boxShadow:'0 8px 16px #04131b55'}}>{contextRow}</div>}
    {!poster&&!typedSteps&&showDiagram&&<div style={{position:'absolute',left,top:diagramTop,width,height:diagramHeight,opacity:enter,
      transform:'translateY('+(1-enter)*10+'px) scale('+(1+(v2?.012:.035)*resultEmphasis)+')',transformOrigin:'50% 50%',
      filter:editorial?'drop-shadow(0 3px 0 #0b2734) drop-shadow(0 15px 12px #04131b66)':'drop-shadow(0 10px 16px #08182544)'}}>{v2&&canStageProcess(scene.diagram)?<ProcessStage diagram={scene.diagram}/>:<Diagram diagram={scene.diagram} focus={diagramFocus} motionOffset={motionOffset} words={scene.words} editorial={editorial} traceEvidence={traceEvidence} v2={v2}/>}</div>}
    {outcomeCarry&&f<outcomeFrames&&<div style={{position:'absolute',left:110,top:265,width:860,height:90,
      boxSizing:'border-box',display:'grid',gridTemplateColumns:'1fr 1fr',gap:10,
      opacity:1-ease(f,Math.max(0,outcomeFrames-6),outcomeFrames)}}>
      {priorScene.diagram.steps.slice(-2).map((step,i)=>{
        const [heading,...valueParts]=step.label.split(':');
        const value=valueParts.length?valueParts.join(':').trim():heading;
        return <div key={i} style={{display:'flex',flexDirection:'column',alignItems:'center',justifyContent:'center',
          padding:'5px 10px',borderRadius:14,background:i?'#F5A77E':'#A1DAC7',
          boxShadow:'0 8px 16px #06152155',color:'#173D35',fontWeight:900,textAlign:'center',overflow:'hidden'}}>
          {valueParts.length>0&&<div style={{fontSize:19,lineHeight:1.1,textTransform:'uppercase'}}>{heading}</div>}
          <div style={{fontSize:Math.min(43,680/value.length),lineHeight:1.05}}>{value}</div>
        </div>;
      })}
    </div>}
    {scene.invitation&&f>=(scene.invitation.cue??0)&&<DownloadInvitation invitation={scene.invitation} portrait={portrait}/>}
    {scene.character&&<div>
      <MascotCharacter {...scene} discovery={!!scene.discovery||continuityFocus} detailFocus={detailFocus} openingEvidence={openingEvidence} character={poster?{...scene.character,position:'left',gesture:openingEvidence&&scene.posterClue?'PointRight':'Greet',cue:scene.posterClue?.cue??0}:scene.invitation?.simple?{...scene.character,position:'left',guide:true}:scene.character} mascot={mascot} editorial={editorial} continuousCharacter={continuousCharacter} v2Scene={v2?scene:null}/>
    </div>}
    {layers.captions&&!poster&&!scene.invitation?.simple&&<AnimatedSubtitle cues={scene.captions??cues} settings={{
      highlightWords:scene.wordHighlights,
      ...(portrait?{fontSize:54,verticalPosition:flightDiagram ? .525 : detailFocus ? .535 : depthStyle ? .475 : .545,horizontalCenter:492/1080,safeMargin:120/1080,maxWordsPerLine:5}:{fontSize:49,verticalPosition:.852,maxWordsPerLine:6}),
      ...(editorial?{editorial:true,emphasis:scene.emphasis,fontSize:scene.openingFocus?66:58,
        backgroundColor:'#102432f5',textColor:paper,highlightColor:'#f9ce96',highlightDuration:.14,
        borderRadius:22,maxWordsPerLine:4}:{}),
      ...(v2?{fontSize:v2Tokens.captionSize,verticalPosition:v2Tokens.captionCenter,
        horizontalCenter:504/1080,backgroundColor:v2Tokens.paper,textColor:v2Tokens.ink,
        highlightColor:v2Tokens.accent,emphasisOnly:true,highlightDuration:.16,
        borderRadius:20,maxWordsPerLine:5}:{}),
    }}/>}
  </AbsoluteFill>
}

export function VisualFilm(props){
  const settings=plan.parse(props);
  let start=0;
  let spinOffset=0;
  let wasSpinning=false;
  return <AbsoluteFill>{settings.scenes.map((scene,i)=>{
    const from=start;
    start+=scene.frames;
    const prior=settings.scenes[i-1];
    const spinning=scene.diagram?.flight==='spin';
    // A physical yaw does not reset when the next shot begins reversing motors.
    // Carry its frame clock through the overhead assembly view; the later side
    // view deliberately changes camera axis at its recorded cue.
    const carrySpin=settings.productionVersion===2&&scene.diagram?.flight==='assembly'&&prior?.diagram?.flight==='spin';
    const continuityFocus=spinning&&i>0&&settings.scenes[i-1].discovery&&settings.scenes[i-1].diagram?.flight==='spin';
    const motionOffset=(spinning&&wasSpinning||carrySpin)?spinOffset:0;
    spinOffset=spinning||carrySpin?motionOffset+scene.frames:0;
    wasSpinning=spinning||carrySpin;
    const continuousCharacter=Boolean(prior?.character&&scene.character&&prior.character.id===scene.character.id&&
      prior.character.position===scene.character.position);
    return <Sequence key={i} from={from} durationInFrames={scene.frames}><VisualScene scene={scene} layers={settings.layers} mascot={settings.mascot} theme={settings.theme} editorial={settings.reelStyle==='editorial'} depthStyle={settings.depthStyle} motionOffset={motionOffset} continuityFocus={continuityFocus} continuousCharacter={continuousCharacter} carryPoster={i===1?prior:null} priorScene={prior} traceEvidence={settings.scenes[0]?.posterClue?.kind==='contrast'?settings.scenes[0].posterClue:null} productionVersion={settings.productionVersion}/></Sequence>;
  })}</AbsoluteFill>
}
