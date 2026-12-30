import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {measure,reportPrefix} from './layout.mjs';
import {AbsoluteFill, Img, Sequence, staticFile, useCurrentFrame, useDelayRender} from 'remotion';
import '@fontsource/nunito/latin-800.css';
import '@fontsource/nunito/latin-900.css';
import '@fontsource/nunito/latin-1000.css';
import {at,box,c,cap,ease,motion,radius,shadow,smooth,spacing,step,text,type} from './design.mjs';
import {Phone, Artwork} from './Phone';
import {Trace, Ruler, Result, Evidence, Outcome} from './Instruments';

function Workbench({scene,frame}) {
  const pan=scene.camera==='locked'?0:ease(frame/33);
  const light=scene.set==='terminal'?'#17232a35':scene.set==='phone'?'#6c33161e':'#27160611';
  return <>
    <Img src={staticFile('wall.webp')} style={{...box(-60,-50,1200,2020),transform:'translateX('+(-8*pan)+'px)'}}/>
    <AbsoluteFill style={{background:light}}/>
    <Img src={staticFile('desk.webp')} style={{...box(-60,-50,1200,2020),transform:'translateX('+(-24*pan)+'px)'}}/>
    <AbsoluteFill style={{background:'linear-gradient(transparent 77%,#100d1033 93%,#100d1077)'}}/>
  </>;
}

function Bit({actor,frame,scene}) {
  const flip=actor.position==='right';
  const point=actor.action==='point';
  const anchor=point?(scene.layout==='ruler'?'high':'late'):'compare';
  const elapsed=frame-Math.max(0,at(scene,anchor)-4);
  const active=actor.action!=='idle' && elapsed>=0 && elapsed<(point?48:60);
  const clip=active?(point?'directed-pointup':'celebrate'):'idle';
  const index=active?elapsed:frame%60;
  const size=345;
  const y=1091;
  return <div data-box="presenter" style={{...box(flip?697:38,y,size,size),transform:flip?'scaleX(-1)':'none'}}>
    <div style={{...box(48,287,267,38),background:'radial-gradient(ellipse,#0E0A08df,transparent 70%)'}}/>
    <Img src={staticFile(`bit/${clip}/${String(index).padStart(3,'0')}.webp`)}
      style={{...box(0,0,size,size),filter:'drop-shadow(5px 10px 8px #0c08063f)'}}/>
    <svg viewBox="0 0 100 48" style={{...box('40%',(38.6-.6*Math.sin(index*Math.PI*2/72))+'%','20%','9%')}}>
      <path d={point?'M29 24 Q50 13 71 24':'M23 16 Q50 45 77 16'} fill="none" stroke="#89EFEB" strokeWidth="5.5" strokeLinecap="round"/>
    </svg>
  </div>;
}

function Poster({scene,frame}) {
  const lines=scene.captions.map(g=>g.words.join(' '));
  const size=Math.min(type.poster,Math.floor(1530/Math.max(...lines.map(s=>s.length))));
  const lift=1-ease(frame/14);
  return <>
    <div data-box="hook" style={{...box(82,spacing.top,925,'auto'),...text(size,c.ivory,1000),
       letterSpacing:'-.048em',lineHeight:1.01,textShadow:'0 8px 27px #190a0388',
       transform:'translateY('+lift*10+'px)'}}>
      {lines.map((s,i)=><div key={i} style={{color:i===lines.length-1?c.amber:c.ivory}}>{s}</div>)}
      <svg width="520" height="32" viewBox="0 0 520 32" style={{display:'block',marginTop:-1}}>
        <path d="M6 24 Q207 -5 507 15 Q236 5 14 31Z" fill={c.amber}
          style={{transformOrigin:'0 50%',transform:'scaleX('+ease((frame-2)/13)+')'}}/>
      </svg>
    </div>
    <Phone x={282} y={631+lift*20} width={510} frame={frame} hero tilt={-12+2*lift}
      stallAt={at(scene,'stall')}/>
  </>;
}

function Devices({scene,frame}) {
  return <>{scene.diagram.rates.map((hz,i)=>{
    const x=i?586:107;
    return <React.Fragment key={hz}>
      <div data-box={'rate-'+i} style={{...box(x-12,447,412,75),...text(58,i?c.amber:c.ivory),textAlign:'center'}}>{hz} Hz</div>
      <Phone x={x} y={549} width={382} frame={frame} stallAt={i?at(scene,'stall'):Infinity}
        swipeAt={at(scene,'swipe')}/>
      <div data-box={'status-'+i} style={{...box(x-12,1295,412,72),...text(45,i?c.coral:c.mint),
        opacity:step(scene,i?'stall':'swipe',frame),textAlign:'center'}}>{i?scene.copy.detail:scene.copy.result}</div>
    </React.Fragment>;
  })}</>;
}

function Draft({scene,frame,name}) {
  const reveal=step(scene,'invite',frame);
  return <div data-box="placeholder" style={{...box(90,502,900,537),borderRadius:radius.panel,
    background:c.paper,padding:48,boxShadow:shadow,textAlign:'center'}}>
    <div style={cap(29,'#953E1B')}>Draft · App artwork pending</div>
    <div style={{...text(80,c.ink,type.heavy),marginTop:60}}>{name}</div>
    <div style={{...text(48,c.paper),marginTop:50,padding:'23px 26px',background:c.ink,
      borderRadius:24,opacity:reveal,transform:'translateY('+(1-reveal)*18+'px)'}}>{scene.line}</div>
    <div style={{width:310,height:9,borderRadius:8,margin:'24px auto',background:c.orange,
      transform:'scaleX('+step(scene,'mark',frame,16)+')',transformOrigin:'left'}}/>
  </div>;
}

function Captions({scene,frame}) {
  const group=scene.captions.find(g=>frame>=g.start&&frame<g.start+g.duration);
  if(!group)return null;
  const size=Math.min(type.caption,Math.floor(1390/group.words.join(' ').length));
  return <div style={{...box(0,spacing.caption,1080,0),display:'flex',justifyContent:'center',alignItems:'center'}}>
    <div data-box="caption" style={{padding:'15px 21px',background:c.ivory,display:'flex',gap:9,
      alignItems:'center',borderRadius:25,boxShadow:shadow,...text(size,c.ink),whiteSpace:'nowrap'}}>
      {group.words.map((word,i)=><span key={i} style={{padding:'4px '+(i===group.highlight?'11px':'2px'),
        background:i===group.highlight?c.amber:'transparent',borderRadius:radius.small}}>{word}</span>)}
    </div>
  </div>;
}

const components={hero:Poster,split:Devices,ruler:Ruler,scope:Trace,focus:Trace,
  lanes:Trace,replay:Result,receipts:Evidence,end:Draft};

function Scene({scene,appName}) {
  const frame=useCurrentFrame();
  const container=useRef(null);
  useLayoutEffect(()=>{
    console.log(reportPrefix+JSON.stringify(measure(container.current,scene,frame)));
  },[scene,frame]);
  const Visual=components[scene.layout];
  const intro=ease(frame/motion.transition);
  const wipe=scene.transition==='wipe';
  const titleSize=Math.min(type.title,scene.title.length>21?65:scene.title.length>15?76:85);
  return <AbsoluteFill ref={container} style={{fontFamily:type.family,background:c.night,overflow:'hidden',fontVariantNumeric:'tabular-nums'}}>
    <Workbench scene={scene} frame={frame}/>
    {scene.layout!=='hero'&&<div data-box="title" style={{...box(spacing.edge,spacing.top,936,'auto'),
      ...text(titleSize,c.ivory,1000),textWrap:'balance',maxHeight:196,paddingBottom:18,
      transform:'translateY('+((1-intro)*13)+'px)',textShadow:'0 3px 20px #0e090787'}}>
      {scene.title}
    </div>}
    <AbsoluteFill style={{transform:scene.transition==='focus'?'scale('+(1-.045*(1-intro))+')':'none'}}>
      <Visual scene={scene} frame={frame} name={appName}/>
      {['ruler','focus','replay'].includes(scene.layout)&&<Outcome scene={scene} frame={frame}>
        <div style={{fontSize:Math.min(60,Math.floor(1000/Math.max(1,scene.copy.result.length)))}}>{scene.copy.result}</div>
        <div style={{...text(37,c.paper,800),marginTop:12}}>{scene.copy.detail}</div>
      </Outcome>}
    </AbsoluteFill>
    {scene.characters.map(actor=><Bit actor={actor} key={actor.id} scene={scene} frame={frame}/>)}
    {!['hero','end'].includes(scene.layout)&&<Captions scene={scene} frame={frame}/>}
    {wipe&&frame<motion.transition&&<AbsoluteFill style={{background:'linear-gradient(90deg,#a44b22,#ffbd59 97%,#ffdf96 97%)',opacity:.92,
       transform:`translateX(${smooth(frame/motion.transition)*120}%) skewX(-6deg)`}}/>}
  </AbsoluteFill>;
}

export function Film({scenes,appName,artwork}) {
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
  return <Artwork.Provider value={artwork}><AbsoluteFill style={{background:c.night}}>
    {scenes.map(s=><Sequence key={s.id} from={s.start} durationInFrames={s.duration}>
      <Scene scene={s} appName={appName}/>
    </Sequence>)}
  </AbsoluteFill></Artwork.Provider>;
}
