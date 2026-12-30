import React from 'react';
import {AbsoluteFill} from 'remotion';
import {box,c,cap,clamp,smooth,text} from './design.mjs';
import {cameraAt,cameras,movePhase,viewport,objectLens,panelCamera} from './moves.mjs';

// No heading, captions, actor or product action belongs to this transform tree.
export function Direction({scene,frame,children,previous,customMorph=false}){
  const m=scene.move;
  if(!m)return children;
  const p=movePhase(scene,frame),kind=m.preset;
  const area=viewport(scene);
  if(objectLens(scene,frame))return children;
  const panel=panelCamera(scene,frame);
  if(panel)return <AbsoluteFill data-panel-camera="" style={{
      transformOrigin:'0 0',transform:'matrix('+[panel.scale,0,0,panel.scale,panel.x,panel.y].join(',')+')'}}>
    {children}
  </AbsoluteFill>;
  if(cameras.has(kind)){
    const a=cameraAt(scene,frame);
    const clip='inset('+area.top+'px '+(1080-area.right)+'px '+(1920-area.bottom)+'px '+area.left+'px)';
    const label=kind==='map_dive'&&a.landed&&m.label;
    return <>
      <AbsoluteFill style={scene.preview==='hook'?{clipPath:'inset(548px 0 280px)',maskImage:'linear-gradient(transparent 548px,#000 605px,#000 1554px,transparent 1640px)'}:{clipPath:clip}}>
        <AbsoluteFill data-camera={JSON.stringify(area)} data-move={kind}
            style={{transformOrigin:'0 0',transform:'matrix('+[a.scale,0,0,a.scale,a.x,a.y].join(',')+')'}}>
          {children}
        </AbsoluteFill>
      </AbsoluteFill>
      {label&&<div style={{...box(190,area.bottom-92,700,70),display:'grid',placeItems:'center',
        opacity:smooth((frame-m.start-m.duration)/8)}}>
        <span style={{padding:'10px 23px',...text(35,c.ink),borderRadius:16,background:c.amber}}>{label}</span>
      </div>}
    </>;
  }
  if(kind==='stamp')return <>
    {children}
    <AbsoluteFill style={{background:'#100c0a',opacity:.43*p}}/>
    <div style={{...box(90,619,900,161),display:'grid',placeItems:'center',
      transform:'rotate(-6deg) scale('+(1.43-.43*p)+')',opacity:p}}>
      <span style={{...cap(Math.min(70,1000/Math.max(1,m.label.length)),c.ivory),background:'#a83525',
        padding:'20px 35px',border:'6px solid '+c.paper,borderRadius:27,boxShadow:'0 11px #6f251a'}}>{m.label}</span>
    </div>
  </>;
  if(!previous||customMorph||!['wipe','crossfade','morph','overlay'].includes(kind))return children;
  const styles=kind==='wipe'?{clipPath:'inset(0 '+((1-p)*100)+'% 0 0)'}:
    kind==='crossfade'?{opacity:p}:kind==='overlay'?{transform:'translateX('+((1-p)*53)+'%)',opacity:p}:
    {clipPath:'inset('+((1-p)*42)+'% '+((1-p)*26)+'% round '+(52*(1-p))+'px)',opacity:Math.min(1,p*3)};
  return <>
    {p<1&&<AbsoluteFill data-outgoing="" style={{opacity:kind==='wipe'?1:1-p}}>{previous}</AbsoluteFill>}
    <AbsoluteFill data-slide={kind==='overlay'?'true':undefined} style={styles}>{children}</AbsoluteFill>
  </>;
}
