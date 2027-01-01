import {instruments} from './registry';
import {Wall} from './StudioSurface';
import {validatePlan} from './demonstration.mjs';
import {readout} from './display.mjs';
import {CodeResult} from './CodeResult.jsx';
import {usableCode} from './code.mjs';
import React, {useContext, useEffect, useLayoutEffect, useRef, useState} from 'react';
import {measure,reportPrefix} from './layout.mjs';
import {AbsoluteFill, Img, Sequence, staticFile, useCurrentFrame, useDelayRender} from 'remotion';
import '@fontsource/nunito/latin-800.css';
import '@fontsource/nunito/latin-900.css';
import '@fontsource/nunito/latin-1000.css';
import {at,box,c,cap,ease,motion,radius,shadow,smooth,spacing,step,text,type} from './design.mjs';
import {Phone, Artwork} from './Phone';
import {Presenter} from './Presenter';
import {nameLayout} from './brand.mjs';
import {Lesson} from './Lesson';
import {StudioAssets, Story, StageProp} from './Story';
import {Trace, Ruler, Result, Evidence, Outcome} from './Instruments';
import {Direction} from './Direction';
import {panelCamera,coverSlot,handoffEnd} from './moves.mjs';
import {FoldingScope} from './FoldingScope';
import {NightBackground} from './NightBackground';
import {carriedPhases} from './outcomes.mjs';

const bareWall='#1f1b1a';

function Workbench({scene,frame,scenery}) {
  const art=useContext(StudioAssets)[scenery];
  const pan=scene.camera==='locked'?0:ease(frame/33);
  const light=scene.set==='terminal'?'#17232a35':scene.set==='phone'?'#6c33161e':'#27160611';
  return <>
    <Img src={staticFile('wall.webp')} style={{...box(-60,-50,1200,2020),transform:'translateX('+(-8*pan)+'px)'}}/>
    {art?.parts&&<div style={{...box(-116-pan*14,-48,1460,1196),opacity:.8,filter:'blur(2px)'}}>
      {art.parts.map(part=><Img key={part.name} src={part.image} style={{...box(part.dx*pan,part.dy*pan,1460,1196)}}/>)}
    </div>}
    {art?.parts&&<AbsoluteFill style={{background:'linear-gradient(#1313167a,#14101699 20%,#1b14182d 39%,#1b1418 60%,transparent 66%)'}}/>}
    <AbsoluteFill style={{background:light}}/>
    {!art?.parts||['phone','office'].includes(scene.set)?
      <Img src={staticFile('desk.webp')} style={{...box(-60,-50,1200,2020),transform:'translateX('+(-24*pan)+'px)'}}/>:
      <div style={{...box(-66,1090,1212,845),background:
        'linear-gradient(161deg,#fff5dc10,transparent 37%),linear-gradient(#18191600,'+
        ({street:'#564134',classroom:'#705137',server:'#253c41',terminal:'#253138'}[scene.set]??'#40352e')+
        ' 14%,#161514 95%)',transform:'translateX('+(-24*pan)+'px)'}}/>}
    <AbsoluteFill style={{background:'linear-gradient(transparent 77%,#100d1033 93%,#100d1077)'}}/>
  </>;
}

function Headline({scene,frame}) {
  const lines=scene.captions.map(g=>g.words.join(' '));
  const size=Math.min(type.poster,Math.floor(1710/Math.max(...lines.map(s=>s.length))));
  const lift=1-ease(frame/14);
  return <>
    <div data-box="hook" style={{...box(82,spacing.top,925,'auto'),...text(size,c.ivory,1000),
       letterSpacing:'-.048em',lineHeight:1.01,textShadow:'0 8px 27px #190a0388',
       transform:scene.move?'none':'translateY('+lift*10+'px)'}}>
      {lines.map((s,i)=><div key={i} style={{color:i===lines.length-1?c.amber:c.ivory}}>{s}</div>)}
      <svg width="520" height="32" viewBox="0 0 520 32" style={{display:'block',marginTop:-1}}>
        <path d="M6 24 Q207 -5 507 15 Q236 5 14 31Z" fill={c.amber}
          style={{transformOrigin:'0 50%',transform:'scaleX('+ease((frame-2)/13)+')'}}/>
      </svg>
    </div>
  </>;
}

function Poster({scene,frame,cover}){
  const lift=1-ease(frame/14);
  const settle=scene.move?smooth((frame-(scene.duration-20))/19):0;
  return <>{scene.layout==='teaser'?<StageProp slot={cover} row={scene.diagram.steps?.[0]} x={94} y={633} width={892} frame={frame} hero heroDuration={scene.duration}/>:
     <Phone x={282+39*settle} y={631+lift*20-51*settle} width={510-72*settle} frame={frame} hero tilt={-12+2*lift}
      stallAt={at(scene,'stall')}/>}
  </>;
}

function Devices({scene,frame}) {
  const hold=at(scene,'stall');
  return <>{scene.diagram.rates.map((hz,i)=>{
    const x=i?606:116;
    const color=i?c.coral:c.mint;
    return <React.Fragment key={hz}>
      <div data-box={'rate-'+i} style={{...box(x-12,397,380,76),...text(56,i?c.amber:c.ivory),textAlign:'center'}}>{hz} Hz</div>
      <Phone x={x} y={489} width={354} frame={frame} stallAt={i?hold:Infinity}
        hold={hold} swipeAt={at(scene,'swipe')}/>
      <div data-box={'status-'+i} style={{...box(i?702:78,1175,300,93),...text(44,c.ink),
        padding:'17px 4px',background:color,borderRadius:25,boxShadow:shadow,
        opacity:step(scene,i?'stall':'swipe',frame),textAlign:'center'}}>{i?scene.copy.detail:scene.copy.result}</div>
    </React.Fragment>;
  })}</>;
}

function EndCard({scene,frame,name,logo}) {
  const reveal=.9+.1*step(scene,'invite',frame);
  const mark=step(scene,'mark',frame,16);
  const brand=step(scene,'brand',frame+1,14);
  const {size,lines}=React.useMemo(()=>{
    const ctx=document.createElement('canvas').getContext('2d');
    ctx.font=type.heavy+' 72px '+type.family;
    return nameLayout(name,s=>ctx.measureText(s).width);
  },[name]);
  return <div data-box="brand" style={{...box(90,441,900,574),borderRadius:radius.panel,
    background:'linear-gradient(130deg,#fffaf0,#ffeac9)',padding:38,
    boxShadow:'inset 2px 3px #ffffffba,0 9px #b99b73,0 16px #6a4b33,'+shadow,textAlign:'center',
    transform:'perspective(1800px) rotateX('+((1-brand)*10)+'deg) translateY('+((1-brand)*28)+'px)'}}>
    <div style={{height:200,display:'grid',placeItems:'center'}}>
      {logo?<Img data-check="logo" src={logo} style={{width:600,height:194,objectFit:'contain',
        transform:'scale('+(.86+.14*brand)+')'}}/>:<div style={{...cap(32,'#963816'),
        padding:26,border:'3px dashed #c1885f',borderRadius:24}}>Draft · Logo pending</div>}
    </div>
    <div data-check="brand-name" style={{...text(size,c.ink,type.heavy),marginTop:12,height:116,
      lineHeight:lines.length>1?'58px':'116px',whiteSpace:'nowrap'}}>
      {lines.map((part,i)=><div key={i}>{part}</div>)}
    </div>
    <div data-check="brand-action" style={{...text(46,c.paper),textWrap:'balance',marginTop:13,padding:'25px 22px',
      background:c.ink,borderRadius:24,opacity:reveal,transform:'translateY('+(1-reveal)*18+'px)'}}>{scene.line}</div>
    <div style={{width:370,height:10,borderRadius:8,margin:'26px auto',background:c.orange,
      transform:'scaleX('+mark+')',transformOrigin:'left'}}/>
  </div>;
}

function Captions({scene,frame}) {
  const group=scene.captions.find(g=>frame>=g.start&&frame<g.start+g.duration);
  if(!group)return null;
  // The silent rehearsal cue follows the phrase clock. There is no TTS alignment.
  const active=group.highlight;
  const size=Math.min(type.caption,Math.floor(1390/group.words.join(' ').length));
  return <div style={{...box(0,spacing.caption,1080,0),display:'flex',justifyContent:'center',alignItems:'center'}}>
    <div data-box="caption" style={{padding:'15px 21px',background:c.ivory,display:'flex',gap:9,
      alignItems:'center',borderRadius:25,boxShadow:shadow,...text(size,c.ink),whiteSpace:'nowrap'}}>
      {group.words.map((word,i)=><span key={i} style={{padding:scene.move?'4px 5px':'4px '+(i===active?'11px':'2px'),
        background:i===active?c.amber:'transparent',borderRadius:radius.small}}>{word}</span>)}
    </div>
  </div>;
}

const components={hero:Poster,split:Devices,ruler:Ruler,scope:Trace,focus:Trace,
  lanes:Trace,replay:Result,receipts:Evidence,end:EndCard,teaser:Poster};

function Scene({scene,appName,logo,index,placements,previous,retest,language,scenes,appearance,palette,seed}) {
  const frame=useCurrentFrame();
  scene=readout(scene,placements,!!placements.requirements);
  previous=previous&&readout(previous,placements,!!placements.requirements);
  const assets=useContext(StudioAssets);
  const assignment=(key,s)=>s&&placements[key]?.scene===s.id?assets[placements[key].slot]:null;
  const container=useRef(null);
  useLayoutEffect(()=>{
    console.log(reportPrefix+JSON.stringify(measure(container.current,scene,frame)));
  },[scene,frame]);
  const instrument=(scene.layout==='scope'&&scene.move?.preset==='morph')||
                   (scene.layout==='focus'&&scene.move?.preset==='count_up');
  const code=scene.preview!=='hook'&&scene.layout!=='end'&&usableCode(scene);
  const rig=placements.instruments?.[scene.id];
  const handoff=handoffEnd(scene,rig);
  const oldRig=placements.instruments?.[previous?.id];
  // Older films shared the first instrument wall across the entire movie.
  const family=rig?.kind??(placements.observations?undefined:Object.values(placements.instruments??{})[0]?.kind);
  validatePlan(scene,rig);
  if(rig)scene={...scene,language};
  const Visual=rig?instruments[rig.kind]:code?CodeResult:instrument?FoldingScope:components[scene.layout]??(scene.diagram.kind==='story'?Story:Lesson);
  const Prior=previous&&(oldRig?instruments[oldRig.kind]:usableCode(previous)?CodeResult:components[previous.layout]??(previous.diagram.kind==='story'?Story:Lesson));
  const cover=coverSlot(scene.diagram,placements.cover,assets);
  const example=placements.gallery?.[1];
  const shown=scene.layout==='replay'&&scene.diagram.presentation;
  const ticks=shown&&scene.copy.result.replaceAll(' ','')===shown.before+'→'+shown.after;
  const comparison=s=>s?.layout==='receipts'&&s.start<retest&&assets[example]?.parts?example:null;
  const intro=ease(frame/motion.transition);
  const wipe=!scene.move&&scene.transition==='wipe';
  const title=scene.move?.preset==='map_dive'&&panelCamera(scene,frame)?.landed&&scene.move.label||scene.title;
  const titleSize=Math.min(type.title,scene.title.length>21?65:scene.title.length>15?76:85);
  const priorPhases=carriedPhases(scenes,index,placements.observations);
  const showScenery=appearance.scenery||!!family;
  return <AbsoluteFill ref={container} style={{fontFamily:type.family,background:showScenery?c.night:bareWall,overflow:'hidden',fontVariantNumeric:'tabular-nums'}}>
    {appearance.animation&&!showScenery&&<NightBackground scenes={scenes} palette={palette} seed={seed} frame={scene.start+frame}/>}
    {showScenery&&(family?<Wall family={family} frame={frame} scene={scene}/>:<Workbench scene={scene} frame={frame} scenery={placements.scenery}/>)}
    {appearance.animation&&showScenery&&<NightBackground scenes={scenes} palette={palette} seed={seed} frame={scene.start+frame} overlay/>}
    {scene.preview==='hook'&&<Headline scene={scene} frame={frame}/>}
    {scene.preview!=='hook'&&<div data-box="title" style={{...box(spacing.edge,spacing.top,936,'auto'),
      ...text(titleSize,c.ivory,1000),textWrap:'balance',maxHeight:196,paddingBottom:18,
      transform:scene.move?'none':'translateY('+((1-intro)*13)+'px)',textShadow:'0 3px 20px #0e090787'}}>
      {title}
    </div>}
    <AbsoluteFill style={{transform:!scene.move&&scene.transition==='focus'?'scale('+(1-.045*(1-intro))+')':'none'}}>
      <Direction scene={scene} frame={frame} handoff={handoff}
        previous={Prior&&<Prior scene={{...previous,language}} rig={oldRig} requirement={placements.requirements?.[previous?.id]} frame={previous.duration-1} name={appName} logo={logo}
          observation={placements.observations?.[previous.id]} priorPhases={carriedPhases(scenes,index-1,placements.observations)} stepIndex={index-2} cover={cover} view={placements.views?.[previous.id]} comparison={comparison(previous)} schematic={assignment('diagram',previous)}/>}>
      <Visual scene={scene} frame={frame} name={appName} logo={logo} rig={rig} requirement={placements.requirements?.[scene.id]}
        observation={placements.observations?.[scene.id]} priorPhases={priorPhases} stepIndex={index-1} cover={cover} view={placements.views?.[scene.id]} comparison={comparison(scene)} schematic={assignment('diagram',scene)}/>
      </Direction>
      {!rig&&!code&&!instrument&&['ruler','focus','replay','receipts'].includes(scene.layout)&&<Outcome scene={scene} frame={frame}>
        <div style={{fontSize:Math.min(60,Math.floor(1000/Math.max(1,scene.copy.result.length)))}}>{scene.copy.result}</div>
        <div style={{...text(37,c.paper,800),marginTop:12}}>{ticks?'Refresh intervals':scene.copy.detail}</div>
      </Outcome>}
    </AbsoluteFill>
    {scene.characters.map(actor=><Presenter actor={actor} key={actor.id} scene={scene} frame={frame}
        enterAt={handoff} compact={placements.compactPresenters?.includes(scene.id)}
        program={assignment('performance',scene)?.program}/>)}
    {scene.preview!=='hook'&&scene.layout!=='end'&&<Captions scene={scene} frame={frame}/>}
    {wipe&&frame<motion.transition&&<AbsoluteFill style={{background:'linear-gradient(90deg,#a44b22,#ffbd59 97%,#ffdf96 97%)',opacity:.92,
       transform:`translateX(${smooth(frame/motion.transition)*120}%) skewX(-6deg)`}}/>}
  </AbsoluteFill>;
}

export function Film({scenes,appName,artwork,logo,language="english",assets={},placements={},
                      appearance={scenery:true,animation:false},palette=null,seed=''}) {
  const {delayRender,continueRender,cancelRender}=useDelayRender();
  const [ready,setReady]=useState(false);
  const [handle]=useState(()=>delayRender('Loading the local Nunito family'));
  useEffect(()=>{
    Promise.all([800,900,1000].map(w=>document.fonts.load(w+' 72px Nunito'))).then(faces=>{
      if(faces.some(set=>!set.length))throw Error('Missing local Nunito face');
      setReady(true);
    }).catch(cancelRender);
  },[handle]);
  useLayoutEffect(()=>{if(ready)continueRender(handle)},[ready,handle]);
  if(!ready)return null;
  const retest=scenes.find(s=>s.layout==='replay')?.start;
  return <Artwork.Provider value={artwork}><StudioAssets.Provider value={assets}><AbsoluteFill style={{background:c.night}}>
    {scenes.map((s,i)=><Sequence key={s.id} from={s.start} durationInFrames={s.duration}>
      <Scene scene={s} language={language} appName={appName} logo={logo} placements={placements} index={i} previous={scenes[i-1]} retest={retest}
        scenes={scenes} appearance={appearance} palette={palette} seed={seed}/>
    </Sequence>)}
  </AbsoluteFill></StudioAssets.Provider></Artwork.Provider>;
}
