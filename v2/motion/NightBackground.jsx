import React from 'react';
import {AbsoluteFill} from 'remotion';

const back='#080406';
const hash=(value)=>{let n=2166136261;for(const ch of value){n^=ch.charCodeAt(0);n=Math.imul(n,16777619)}return n>>>0};
const smooth=(t)=>t*t*(3-2*t);
const mix=(a,b,t)=>a.map((value,i)=>Math.round(value+(b[i]-value)*t));
const rgb=(hex)=>[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16));
const color=(v)=>'#'+v.map(x=>x.toString(16).padStart(2,'0')).join('');
function mood(scene){
  if(scene.preview==='hook')return 'problem';
  if(scene.layout==='end'||scene.id==='cta'||scene.preview==='result')return 'reveal';
  if(scene.preview==='diagnosis')return 'problem';
  return 'explain';
}
export function NightBackground({scenes,palette,seed,frame,overlay=false}){
  const current=scenes.findIndex((s,i)=>frame>=s.start&&frame<s.start+s.duration);
  const index=Math.max(0,current);
  const scene=scenes[index];
  const prior=scenes[Math.max(0,index-1)];
  const alpha=index===0?1:smooth(Math.min(1,(frame-scene.start)/8));
  const tint=color(mix(rgb(palette[mood(prior)]),rgb(palette[mood(scene)]),alpha));
  const rad=2*Math.PI*frame/300;
  const x=540+55*Math.sin(rad);
  const y=810+55*Math.cos(rad);
  const shade=s=>s.diagram?.kind==='story'&&s.layout!=='end'&&s.preview!=='hook'?.38:1;
  const dim=shade(prior)+(shade(scene)-shade(prior))*alpha;
  const dots=Array.from({length:76},(_,i)=>{
    const h=hash(seed+':'+i);
    const speed=25+(h%26);
    const startY=(h>>>8)%1990;
    const progress=(startY-speed*frame/30+1990*10)%1990;
    const px=((h>>>17)%1080)+15*Math.sin(frame/48+i*1.75);
    const size=3+((h>>>5)%8);
    const opacity=(.24+((h>>>11)%65)/100)*dim*(overlay?0.65:1);
    return <div key={i} style={{position:'absolute',left:px,top:progress-35,width:size,height:size,
      borderRadius:'50%',background:'#fbe9c0',opacity,pointerEvents:'none'}}/>;
  });
  return <AbsoluteFill aria-hidden="true" style={{background:overlay?'transparent':back,pointerEvents:'none'}}>
    <AbsoluteFill style={{background:overlay?
      `radial-gradient(ellipse 72% 59% at ${x}px ${y}px, ${tint} 0%, transparent 100%)`:
      `radial-gradient(ellipse 72% 59% at ${x}px ${y}px, ${tint} 0%, ${back} 100%)`,
      opacity:overlay?0.3:1,mixBlendMode:overlay?'screen':'normal'}}/>
    {dots}
  </AbsoluteFill>;
}
