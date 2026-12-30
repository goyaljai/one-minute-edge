import React from 'react';
import {Phone} from './Phone';
import {box,c,cap,clamp,ease,interval,shadow,smooth,text} from './design.mjs';
import {lerp,movePhase,reading} from './moves.mjs';

// A device bezel opens along its long edge and becomes the rim of a timing instrument.
// Keep the exact same axis and work block between the setup and the measured comparison.
export function FoldingScope({scene,frame}){
  const {diagram:d,move}=scene;
  const counting=move.preset==='count_up';
  const fold=counting?1:movePhase(scene,frame);
  const main=d.lanes[0],hz=d.rates[1],period=interval(hz);
  const span=812;
  const axis=Math.max(d.workMs*1.13,period*1.8);
  const amount=n=>n/axis*span;
  const budget=amount(period);
  const p=counting?movePhase(scene,frame):0;
  const value=reading(period,budget,p);
  const work=amount(d.workMs);
  const bar=counting?1:smooth((frame-move.start-move.duration-10)/33);
  const result=counting?smooth((frame-move.start-move.duration)/12):0;
  const late=(d.workMs-period).toFixed(1);
  const reveal=smooth((fold-.24)/.62);
  const revealWork=smooth((bar-.54)/.46);
  const showLabel=counting?smooth(frame/10):0;
  const glass='linear-gradient(112deg,#fff7df,#f8e6c1 25%,#b6a287 50%,#fff4d7 81%,#b09b83)';
  const titleSize=Math.min(43,Math.floor(1.55*(work-44)/d.task.length));
  return <>
    {fold<.27&&<div style={{opacity:1-smooth(fold/.27)}}>
      <Phone x={321} y={580} width={438} frame={105} hero inside tilt={-12+12*fold} stallAt={45}/>
    </div>}
    <div data-box="scope-rim" style={{...box(lerp(321,66,fold),lerp(580,445,fold),lerp(438,948,fold),lerp(784,616,fold)),
      background:glass,borderRadius:lerp(86,58,fold),border:'2px solid #ffedc7',
      transform:'rotate('+(-12*(1-fold))+'deg)',transformOrigin:'50% 65%',
      boxShadow:'inset 0 4px #fffde3, 0 7px #9c7b54,0 14px #4d3727,'+shadow,
      opacity:smooth(fold/.24),overflow:'hidden'}}>
      <div style={{...box(15,15,'calc(100% - 30px)','calc(100% - 30px)'),
        borderRadius:lerp(70,42,fold),background:'radial-gradient(ellipse at 40% 20%,#323a3b,#141921 82%)',
        boxShadow:'inset 0 8px 18px #0007',overflow:'hidden'}}>
        <div style={{...box(0,0,914,582),opacity:reveal,transformOrigin:'left center',
          transform:'scaleX('+(.75+.25*fold)+')'}}>
          <div style={{...box(52,45,810,48),display:'flex',alignItems:'center',gap:16}}>
            <span style={{width:15,height:15,borderRadius:'50%',background:c.amber}}/>
            <span style={cap(28,c.paper)}>{scene.copy.label}</span>
            <span style={{marginLeft:'auto',...text(41,c.mint),opacity:showLabel}}>{hz} Hz</span>
          </div>
          <div style={{...box(52,130,span,104),display:'flex',alignItems:'center',...text(44,c.ivory)}}>
            <span>{main}</span><span style={{marginLeft:'auto',...text(64,c.amber,1000),opacity:revealWork}}>{d.workMs} ms</span>
          </div>
          <div style={{...box(52,237,span,100),borderRadius:22,background:'#0a1115',boxShadow:'inset 1px 6px 11px #000a,0 2px #e4fde92b'}}>
            <div style={{...box(0,0,work*bar,100),borderRadius:22,overflow:'hidden',background:c.amber,
              boxShadow:'inset 0 4px #ffe3a6,inset 0 -7px #b6702f'}}>
              <div style={{...box(budget,0,work-budget,100),opacity:result,
                background:'repeating-linear-gradient(120deg,#ff9877 0px 13px,#ee7255 13px 24px)',boxShadow:'inset 0 -7px #a94129'}}/>
              <span style={{...box(25,24,work-44,60),opacity:revealWork,whiteSpace:'nowrap',...text(titleSize,c.ink,1000)}}>{d.task}</span>
            </div>
          </div>
          <div style={{...box(52,361,span,37)}}>
            {Array.from({length:41},(_,i)=><div key={i} style={{...box(i*span/40,0,3,i%5===0?24:10),background:i%5===0?'#e9e1ce':'#928f82'}}/>)}
          </div>
          <div style={{...box(52,408,span,120),opacity:showLabel}}>
            <div style={{...box(0,0,span,30),borderRadius:30,background:'#0a1013'}}>
              <div style={{height:30,width:value.width,background:c.mint,borderRadius:30,boxShadow:'inset 0 -4px #498c7b'}}/>
            </div>
            <span style={{...box(0,62,480,60),...text(39,c.paper)}}>{scene.copy.detail}</span>
            <span style={{...box(505,52,307,65),...text(56,c.mint,1000),textAlign:'right'}}>{value.number.toFixed(1)} ms</span>
          </div>
          {counting&&<div style={{...box(50+value.width,217,5,238),opacity:showLabel,
            borderLeft:'5px dashed '+c.ivory,filter:'drop-shadow(0 2px 3px #0a151b)'}}>
            <div style={{...box(-13,-7,22,22),borderRadius:4,transform:'rotate(45deg)',background:c.ivory}}/>
          </div>}
        </div>
      </div>
    </div>
    {!counting&&<div data-box="instrument-note" style={{...box(92,1155,896,162),opacity:ease((frame-move.duration-48)/14),
      textAlign:'center',...text(57,c.amber,1000)}}>
      {scene.copy.result}
      <div style={{...text(39,c.paper),marginTop:15}}>{scene.copy.detail}</div>
    </div>}
    {counting&&<div data-box="amount-left" style={{...box(scene.characters[0]?.position==='left'?410:83,1138,570,210),
      opacity:result,transform:'translateY('+((1-result)*17)+'px)',...text(75,c.coral,1000)}}>
      {late} ms
      <div style={{...text(43,c.paper),marginTop:16}}>{scene.copy.result}</div>
    </div>}
  </>;
}
