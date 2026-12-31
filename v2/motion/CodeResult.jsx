import React from 'react';
import {box,c,text,cap,shadow,ease} from './design.mjs';
import {codeClock} from './code.mjs';

// Fixed typography and framing: long code is rejected, never shrunk on phones.
export function CodeResult({scene,frame}){
  const clock=codeClock(scene,frame);
  if(!clock)return null;
  const p=scene.code;
  return <div data-box="stage" style={{...box(70,440,940,611),borderRadius:38,
    background:'linear-gradient(145deg,#343a3b,#192226)',border:'2px solid #64706a',
    boxShadow:'inset 0 2px #f5edcf40,0 9px #12191b,'+shadow,padding:36}}>
    <div data-check="code-label" style={{...cap(28,c.amber),height:42}}>Pseudocode · Illustrative</div>
    <div style={{height:242,paddingTop:14}}>
      {p.lines.map((line,i)=><div key={i} data-check="code-line" style={{...text(40,c.ivory,800),
        height:65,lineHeight:'65px',whiteSpace:'pre',letterSpacing:0,padding:'0 14px',
        borderRadius:12,background:clock.active===i?'#ffbd591b':'transparent',
        borderLeft:'4px solid '+(clock.active===i?c.amber:'transparent'),
        opacity:i<clock.shown?1:.15,transform:'translateX('+(i<clock.shown?0:8)+'px)'}}>{line}</div>)}
    </div>
    <div style={{height:24,display:'grid',placeItems:'center',color:c.amber,fontSize:31,opacity:clock.progress}}>↓</div>
    <div data-check="code-result" style={{marginTop:12,padding:'18px 24px',borderRadius:22,
      border:'2px solid '+(clock.progress?c.mint:'#64706a'),background:clock.progress?'#d8f0da':'#253136',
      minHeight:172,opacity:.3+.7*clock.progress,transform:'translateY('+(1-ease(clock.progress))*10+'px)'}}>
      <div style={{...cap(26,clock.progress?c.ink:c.muted),marginBottom:12}}>{p.resultLabel}</div>
      {p.result.map((line,i)=><div key={i} data-check="code-output" style={{...text(40,c.ink,900),lineHeight:'60px',
        whiteSpace:'pre',letterSpacing:0,visibility:clock.progress?'visible':'hidden'}}>{line}</div>)}
    </div>
  </div>;
}
