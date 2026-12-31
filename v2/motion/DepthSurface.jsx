import React,{useId} from 'react';
import {box} from './design.mjs';
import {lighting,platform} from './depth.mjs';

// A matte floor with a visible front edge. Type never inherits perspective.
export function DepthSurface({height}){
  const p=platform(height);
  const id=useId();
  const top=`${p.inset},${p.far} ${940-p.inset},${p.far} ${p.right},${p.front} ${p.left},${p.front}`;
  return <svg aria-hidden="true" viewBox={'0 0 940 '+height} style={{...box(0,0,940,height),pointerEvents:'none'}}>
    <defs>
      <linearGradient id={id} x1="0" y1="0" x2=".8" y2="1">
        <stop offset="0" stopColor={lighting.floorLight}/><stop offset="1" stopColor={lighting.floorDark}/>
      </linearGradient>
    </defs>
    <ellipse cx="479" cy={p.edge-4} rx="408" ry="16" fill={lighting.shadow} opacity=".42"/>
    <path d={`M${p.left} ${p.front}H${p.right}V${p.edge}H${p.left}Z`} fill={lighting.floorEdge}/>
    <polygon points={top} fill={'url(#'+id+')'}/>
    <path d={`M${p.left} ${p.front}H${p.right}`} stroke={lighting.rim} strokeWidth="2" opacity=".7"/>
    <path d={`M${p.inset} ${p.far}H${940-p.inset}`} stroke="#c5c8bc" strokeWidth="2" opacity=".18"/>
  </svg>;
}

export function GroundShadow({x,y,width,phase=1}){
  return <div aria-hidden="true" style={{...box(x,y,width,width*.13),borderRadius:'50%',pointerEvents:'none',
    opacity:.65+.35*phase,background:'radial-gradient(ellipse,#050a0db0 5%,#050a0d47 43%,transparent 72%)'}}/>;
}
