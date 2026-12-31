import React,{useLayoutEffect,useRef} from 'react';
import {AbsoluteFill} from 'remotion';
import {box,c,clamp,ease,smooth,text} from './design.mjs';
import {beat} from './demonstration.mjs';
import {fitLabel} from './label.mjs';

export const tone={mint:'#78F0C9',ice:'#ACDEFF',sun:'#FFC463',chalk:'#FFF7E6',red:'#FF8067',
  ink:'#10191F',body:'#162732',nickel:'#7A939E',dim:'#A9C2CA',edge:'#496977',muted:'#2F4752'};
export function Paint({id,colors,radial=false,x=0,y=1}){
  const Shape=radial?'radialGradient':'linearGradient';
  return <Shape id={id} {...(radial?{}:{x1:0,y1:0,x2:x,y2:y})}>
    {colors.map((color,i)=><stop key={i} offset={i/(colors.length-1)} stopColor={color}/>)}
  </Shape>;
}
export function Label({x,y,children,size=39,width=400,color=tone.chalk,align='middle',alpha=1,linkedTo,fit=false}) {
  const node=useRef(null);
  useLayoutEffect(()=>{
    fitLabel(node.current,width,fit);
  },[children,size,width,fit]);
  // Browser QA measures these exact glyphs, even when a parent transition is active.
  return <text ref={node} lengthAdjust="spacingAndGlyphs" data-public="" data-for={linkedTo} data-limit={width} x={x} y={y} textAnchor={align}
    dominantBaseline="central" fontWeight={950} fontSize={size} fill={color} letterSpacing="-.025em"
    opacity={alpha}>{children}</text>;
}

export function Wall({family,frame,scene}){
  const mobile=family==='capacity';
  const step=smooth(frame/Math.min(76,scene.duration));
  const pane=mobile?'#13675F':'#1E6380';
  return <AbsoluteFill style={{background:mobile?'#101A1D':'#121D28'}}>
    <svg width="1080" height="1920" viewBox="0 0 1080 1920">
      <defs>
        <Paint id="window" colors={mobile?['#387968','#223935','#17212A']:['#507588','#304955','#162634']}/>
        <Paint id="floor" colors={mobile?['#29423F','#131F24','#091315']:['#364F5B','#142534','#0C161F']}/>
        <Paint id="vignette" radial colors={['#00000000','#00000000','#00000070']}/>
        <Paint id="falloff" colors={['#0A141DF2','#0A141D80','#09121A00','#08101575']}/>
        <Paint id="halo" radial colors={[pane+'88',pane+'33',pane+'00']}/>
      </defs>
      <rect width="1080" height="1450" fill="url(#window)"/>
      <g transform={'translate('+(-12*step)+' 0)'} opacity=".28">
        {[-1,0,1,2,3].map(i=><g key={i} transform={'translate('+(i*362)+' 0)'}>
          <path d="M12 106V1342H355V110Z" fill="#21313E" stroke="#597482" strokeWidth="4"/>
          <path d="M15 170L338 55L255 1100L12 1286Z" fill="#E2FAFF" opacity=".08"/>
          <path d="M3 532H360M3 562H360" stroke="#0B1923" strokeWidth="8"/>
          {!mobile&&<path d="M12 1176L355 611" stroke="#10222C" strokeWidth="14"/>}
        </g>)}
      </g>
      <ellipse cx="560" cy="900" rx="780" ry="620" fill="url(#halo)"/>
      <path d="M0 1196Q570 1166 1080 1196V1920H0Z" fill="url(#floor)"/>
      <g stroke="#97B5C3" strokeWidth="2" opacity=".12">
        {Array.from({length:15},(_,i)=><path key={i} d={'M'+(540+(i-7)*125)+' 1196L'+(540+(i-7)*450)+' 1920'}/>)}
        {[1220,1270,1340,1450,1610,1830].map(y=><path key={y} d={'M0 '+y+'H1080'}/>)}
      </g>
      <rect width="1080" height="1920" fill="url(#falloff)"/>
      <rect width="1080" height="1920" fill="url(#vignette)"/>
    </svg>
  </AbsoluteFill>;
}

export function Surface({scene,frame,rig,requirement,children}){
  const t=beat(scene,frame,requirement.holdFrames);
  const hero=scene.preview==='hook';
  const actor=!!scene.characters.length;
  const top=hero?523:actor?439:470;
  const height=hero?810:actor?602:832;
  const width=hero?1060:988;
  const warm=rig.kind==='rotating';
  const paint=warm?['#294052','#182934','#0F1B22']:['#25403F','#142C30','#102126'];
  const id='visual-'+scene.id;
  return <div data-box="instrument" style={{...box((1080-width)/2,top,width,height),overflow:'hidden',
     borderRadius:hero?0:49,background:hero?'transparent':'linear-gradient(147deg,'+paint.join(',')+')',
     boxShadow:hero?'none':'inset 1px 3px #A2D8DC44, inset -2px -3px #192932, 0 4px #12222A,0 12px #091419,0 29px 49px #060D124D'}}>
    <svg width={width} height={height} viewBox="0 0 960 600" overflow="visible"
         data-subject={rig.view} data-states={JSON.stringify([rig.kind,rig.direction,rig.view])}
         style={{position:'absolute',left:0,top:0}}>
      <defs>
        <Paint id={id+'-shade'} radial colors={['#021017C0','#05121677','#05121600']}/>
        <Paint id={id+'-rim'} colors={[tone.chalk,'#C9DDDE','#65828F']}/>
        <Paint id={id+'-shine'} colors={['#DAF6FA3A','#687E8E00']}/>
      </defs>
      {!hero&&<g opacity=".12" stroke={tone.ice} strokeWidth="1.5">
        {Array.from({length:15},(_,i)=><path key={i} d={'M'+(60+i*60)+' -130V760'}/>)}
        {Array.from({length:14},(_,i)=><path key={i} d={'M0 '+(-60+i*60)+'H960'}/>)}
      </g>}
      {children(t,id)}
    </svg>
  </div>;
}
