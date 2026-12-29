import React from 'react';
import {useCurrentFrame,interpolate} from 'remotion';

const progress=(f,a,b)=>interpolate(f,[a,b],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
function wrap(text){
  const rows=[];let row='';
  for(const word of text.split(/\s+/)){
    if((row+' '+word).trim().length>27&&row){rows.push(row);row=word;}
    else row=(row+' '+word).trim();
  }
  if(row)rows.push(row);return rows;
}

// A connected process keeps its earlier evidence visible. Labels are always
// the approved labels, revealed on the original frame, not guessed categories.
export function ProcessStage({diagram}){
  const f=useCurrentFrame();
  const steps=diagram.steps;
  const spacing=steps.length===2?246:166;
  const top=steps.length===2?80:34;
  const height=steps.length===2?162:124;
  return <svg viewBox="0 0 864 650" width="100%" height="100%" aria-label="Connected demonstration">
    <defs><linearGradient id="stage-paper" x2="0.8" y2="1"><stop stopColor="#FFFDF7"/><stop offset="1" stopColor="#DFEBE5"/></linearGradient></defs>
    {steps.map((step,i)=>{
      const y=top+i*spacing;
      const visible=f>=step.frame;
      const next=steps[i+1];
      const active=visible&&(!next||f<next.frame);
      const text=visible?step.label:i===0&&diagram.setup&&f>=diagram.setup.frame?diagram.setup.label:null;
      const rows=text?wrap(text):[];
      const size=rows.length>2?32:40;
      const p=next?progress(f,Math.max(step.frame,next.frame-12),next.frame):0;
      const tone=diagram.accents?.[i];
      const fill=visible?({green:'#C4E7D4',yellow:'#F7DDAC',red:'#F5C5B8',blue:'#C8E1ED',neutral:'#E3EAE5'}[tone]??'url(#stage-paper)'):'#173C47';
      return <g key={i}>
        <ellipse cx="425" cy={y+height+16} rx="340" ry="17" fill="#031821" opacity=".28"/>
        <rect x="65" y={y+9} width="734" height={height} rx="24" fill="#0A2732"/>
        <rect x="56" y={y} width="734" height={height} rx="24" fill={fill} stroke={active?'#F5A77E':'#628B8B'} strokeWidth={active?4:2}/>
        <path d={`M80 ${y+3}H765`} stroke="#FFFFFF" strokeOpacity={visible?'.7':'.12'} strokeWidth="3"/>
        <circle cx="101" cy={y+height/2} r="24" fill={visible?'#173D35':'#365763'}/>
        <text x="101" y={y+height/2+10} fill="#FFFDF7" fontSize="29" fontWeight="800" textAnchor="middle">{i+1}</text>
        {rows.length?<text x="158" fill={visible?'#173D35':'#FFFDF7'} fontSize={size} fontWeight="800">
          {rows.map((row,j)=><tspan key={j} x="158" y={y+height/2+(j-(rows.length-1)/2)*size*1.14+size*.34}>{row}</tspan>)}
        </text>:<path d={`M160 ${y+height/2}H655`} stroke="#6D9094" strokeWidth="6" strokeLinecap="round"/>}
        {next&&<g>
          <path d={`M424 ${y+height+13}V${y+spacing-13}`} stroke="#6B9295" strokeWidth="5" opacity=".55"/>
          {visible&&<path d={`M424 ${y+height+13}V${y+height+13+(spacing-height-26)*p}`} stroke="#F5A77E" strokeWidth="6"/>}
          {p>0&&p<1&&<circle cx="424" cy={y+height+13+(spacing-height-26)*p} r="8" fill="#FFFDF7"/>}
          {p===1&&<path d={`M414 ${y+spacing-23}l10 10 10-10`} stroke="#F5A77E" strokeWidth="5" fill="none"/>}
        </g>}
      </g>;
    })}
  </svg>;
}
