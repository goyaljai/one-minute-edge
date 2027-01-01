import React from 'react';
import {Img} from 'remotion';
import {box,c,text} from './design.mjs';
import {layerOpacity} from './kinetics.mjs';
import {queuePose} from './queue.mjs';

// The first pose is a stable reference. Never reveal a processed state
// (or the generic pass/fail symbol) just because a new item has arrived.
function Still({asset,target=false}){
  if(asset?.parts?.some(p=>layerOpacity(p,0)>0)){
    return asset.parts.filter(p=>layerOpacity(p,0)>0).map(p=>
      <Img key={p.name} src={p.image} style={box(0,0,'100%','100%')}/>);
  }
  return <svg viewBox="0 0 140 114" style={box(0,0,'100%','100%')}>
    {target?<g stroke={c.ink} strokeWidth="5" strokeLinejoin="round">
      <path d="M24 98V41H116V98" fill="#d1e6dc"/>
      <path d="M12 40L24 14H116L128 40Z" fill={c.amber}/>
      <path d="M39 98V56H101V98Z" fill="#395057"/>
      <path d="M16 98H124" stroke={c.ivory}/>
    </g>:<g stroke={c.ink} strokeWidth="6" strokeLinejoin="round">
      <rect x="17" y="17" width="106" height="80" rx="14" fill={c.paper}/>
      <path d="M36 42H102M36 61H83M36 76H64" strokeLinecap="round"/>
    </g>}
  </svg>;
}

export function WaitingLine({scene,row,frame,assets}){
  const compact=scene.characters.length>0;
  const {items,size,y,inlet,gate}=queuePose(scene,frame);
  const width=compact?282:384;
  const height=width*336/410;
  const top=compact?14:44;
  const rail=compact?184:226;
  const source=assets[row.source];
  return <>
    {[row.source,row.target].map((slot,i)=>{
      const mid=i?705:235;
      const label=i?row.targetLabel:row.sourceLabel;
      return <React.Fragment key={slot}>
        <div style={{...box(mid-width/2,top,width,height),filter:'drop-shadow(0 9px 6px #080c1070)'}}>
          <Still asset={assets[slot]} target={i===1}/>
        </div>
        <div data-check="prop-label" style={{...box(mid-213,top+height+10,426,68),
          display:'grid',placeItems:'center',textAlign:'center',whiteSpace:'nowrap',
          ...text(Math.min(46,622/label.length),i?c.ivory:c.amber)}}>{label}</div>
      </React.Fragment>;
    })}
    <div style={{...box(22,y-rail/2,896,rail),background:'linear-gradient(#161f27,#263943)',
       borderRadius:rail/2,boxShadow:'inset 0 8px 14px #090e13ad, inset 0 -3px #7b949a, 0 9px #11191e, 0 17px 17px #04091177'}}/>
    <svg viewBox="0 0 940 156" style={box(0,y-78,940,156)}>
      <path d={'M'+inlet+' 78H'+gate} fill="none" stroke="#8DA3AD" strokeWidth="4" strokeDasharray="12 12"/>
      <g transform="translate(824 78)" strokeLinecap="round" strokeLinejoin="round">
        <circle r="65" fill="#0a141c" cy="6"/>
        <circle r="64" fill="#624225" stroke={c.amber} strokeWidth="7"/>
        <circle r="53" fill={c.paper}/>
        <path d="M0 -34V0L23 13" stroke={c.ink} fill="none" strokeWidth="10"/>
        <circle r="7" fill={c.ink}/>
      </g>
    </svg>
    {items.map(({x,opacity},i)=><div key={i} style={{
      ...box(x-size/2,y-size/2,size,size),opacity,borderRadius:size*.24,
      background:'linear-gradient(145deg,#ffedc2,#ffbd59 80%)',
      boxShadow:'inset 0 3px #fff5d7,0 6px #a15f26,0 11px 9px #020708aa'}}>
      <div style={{...box(size*.05,size*.13,size*.9,size*.74),filter:'drop-shadow(0 3px 2px #44270c55)'}}>
        <Still asset={source}/>
      </div>
    </div>)}
  </>;
}
