import React from 'react';
import {clamp,ease,smooth} from './design.mjs';
import {Paint,tone as C,Label,Surface} from './StudioSurface';
import {positions,projectedAngle,flatten,stride} from './demonstration.mjs';

const centers=[[-209,-87],[209,-87],[-253,116],[253,116]];
const names=['a1','b1','a2','b2'];

function Materials({prefix:p}){
  return <>
    <Paint id={p+'-shell'} x={.42} y={1} colors={['#FFFDEE','#E6F2EB','#C6D7D8','#89AAB0']}/>
    <Paint id={p+'-arm'} colors={['#E6F6F6','#A8C1C5','#607F89','#1E3B47']}/>
    <Paint id={p+'-under'} colors={['#435F69','#19323D','#101C28']}/>
    <Paint id={p+'-alloy'} x={1} y={0} colors={['#2B404E','#89A6AB','#E2EFF0','#758F94','#1B3643']}/>
    <Paint id={p+'-glass'} radial colors={['#6DE3D3','#1E7474','#17344A','#040E19']}/>
    <Paint id={p+'-blade'} x={1} y={.22} colors={['#7997A2','#F2F2DE','#FFF8E7']}/>
    <Paint id={p+'-swirl'} radial colors={['#9BD5E611','#B7E9F711','#B2D5E533','#D6F9FF55']}/>
    <Paint id={p+'-bodyShadow'} radial colors={['#04101892','#03121B60','#04101800']}/>
  </>;
}

function Chassis({prefix:p}){
  const color=k=>'url(#'+p+'-'+k+')';
  return <>
    {centers.map(([x,y],n)=>{
      const dir=Math.sign(x);
      return <g key={n}>
        <path d={'M'+(x+dir*3)+' '+(y+3)+'l'+(-dir*10)+' 50h'+(-dir*24)}
             fill="none" stroke="#122531" strokeWidth="17" strokeLinecap="round"/>
        <path d={'M'+x+' '+(y+6)+'l'+(-dir*10)+' 35'} stroke="#688088" strokeWidth="7" strokeLinecap="round"/>
        <g transform={'rotate('+(Math.atan2(y,x)*180/Math.PI)+')'}>
          <path d="M62 -21L154 -17L208 -19L220 19L125 24L60 22Z" fill="#152731"/>
          <path d={'M35 6L'+Math.hypot(x,y)+' 6'} stroke="#091820" strokeWidth="42" strokeLinecap="round"/>
          <rect x="35" y="-22" width={Math.hypot(x,y)-36} height="38" rx="15" fill={color('arm')}/>
          <path d={'M72 -15L'+(Math.hypot(x,y)-20)+' -15'} stroke="#D7E8E7" strokeWidth="3"/>
          <rect x="117" y="-24" width="27" height="43" rx="4" fill={color('under')}/>
          <rect x="125" y="-24" width="9" height="40" rx="3" fill="#F5AE43"/>
        </g>
        <g transform={'translate('+x+' '+y+')'}>
          <ellipse cy="11" rx="36" ry="22" fill="#0A151C"/>
          <path d="M-35 -24V13Q0 39 35 13V-24Z" fill={color('alloy')}/>
          <path d="M-35 -12Q0 14 35 -12V1Q0 27 -35 1Z" fill="#1C3442"/>
          <ellipse cy="-22" rx="37" ry="17" fill="#172835" stroke="#99B5BD" strokeWidth="3"/>
          <ellipse cy="-23" rx="29" ry="12" fill="#B37126" stroke="#FFC76B" strokeWidth="4"/>
          <ellipse cy="-25" rx="18" ry="8" fill="#1C3547"/>
        </g>
      </g>;
    })}
    {/* Structural depth: separate belly, folded top shell, side vents, optical pod. */}
    <path d="M-105 -40Q-117 -14 -104 15L-71 99Q-30 120 0 120T71 99L104 15Q115 -14 105 -40Z" fill={color('under')}/>
    <path d="M-81 47L-64 84Q0 106 64 84L81 47" fill="#11212C"/>
    <rect x="-61" y="56" width="122" height="76" rx="26" fill={color('alloy')}/>
    <rect x="-51" y="61" width="102" height="77" rx="24" fill="#0C202B" stroke="#486575" strokeWidth="4"/>
    <circle cy="99" r="32" fill="#040D15" stroke="#839CA8" strokeWidth="4"/>
    <circle cy="99" r="24" fill={color('glass')}/>
    <circle cy="99" r="13" fill="#0B1B29"/>
    <ellipse cx="-8" cy="89" rx="10" ry="5" fill="#E9F8FF" opacity=".8"/>
    <path d="M-103 -67L-53 -106Q0 -117 53 -106L103 -67Q122 -51 111 -15L81 52Q75 73 50 76H-50Q-74 73 -81 52L-111 -15Q-122 -51 -103 -67Z" fill={color('shell')} stroke="#CBDFDE" strokeWidth="3"/>
    <path d="M-95 -59L-46 -91H46L95 -59L69 -1Q0 30 -69 -1Z" fill="#67808C" opacity=".72"/>
    <path d="M-93 -65L-42 -94H42L93 -65L65 -10Q0 17 -65 -10Z" fill={color('shell')}/>
    <path d="M-75 -66L-40 -86H40L67 -69" stroke="#FFFFFF" strokeWidth="5" strokeLinecap="round" fill="none"/>
    {[-1,1].map(d=><g key={d} transform={'scale('+d+' 1)'}>
      <path d="M47 4L81 -13L63 32L35 49Z" fill="#425865"/>
      <path d="M104 -36L67 50L55 59L77 16Z" fill="#63808B"/>
      <path d="M48 8L72 -3L67 8L44 19Z" fill="#FFD068"/>
      <path d="M53 -60L32 -31M38 -61L18 -32M23 -61L4 -32" stroke="#5C737B" strokeWidth="5" strokeLinecap="round"/>
    </g>)}
    <rect x="-25" y="24" width="50" height="15" rx="8" fill="#142833"/>
    <rect x="-15" y="28" width="30" height="6" rx="3" fill="#7CFBD1"/>
  </>;
}

function Spinner({i,deg,prefix:p,primary}){
  const [x,y]=centers[i],r=i<2?143:155;
  const k=r/155;
  const part=names[i];
  const blade="M14 -9Q44 -21 90 -16L147 -10Q154 -9 154 -2L150 8Q70 23 14 11Z";
  return <g transform={'translate('+x+' '+(y-39)+')'} data-hub={primary?part:undefined}>
    <g transform={'scale('+k+' '+(k*flatten)+')'}>
      <circle r="156" fill={'url(#'+p+'-swirl)'} stroke="#B6D9DF" strokeWidth="2" strokeOpacity=".46"/>
      <g data-part={primary?part:'reference-'+part} data-travel="angular"
         data-actuator={primary?'body':'reference'} data-channel={i%2}
         data-direction={i===0||i===3?1:-1} data-phase={deg} transform={'rotate('+projectedAngle(deg)+')'}>
        {[0,180].map(d=><g key={d} transform={'rotate('+d+')'}>
          <path d="M146 -51A154 154 0 0 0 45 -147" fill="none" stroke="#BBE7F6" strokeWidth="4" strokeOpacity=".55"/>
          <path d={blade} fill="#F7F9E8" opacity=".13" transform="rotate(-10)"/>
          <path d={blade} fill={'url(#'+p+'-blade)'} stroke="#1C2B39" strokeWidth="4"/>
          <path d="M116 -15L147 -10Q154 -9 154 -2L150 9L116 15Z" fill={d?'#F8BA48':'#FF7841'}/>
          <path d="M105 -15L109 16" stroke="#27414C" strokeWidth="7"/>
          <path d="M32 -3L98 -9" stroke="white" strokeWidth="4"/>
        </g>)}
      </g>
      <circle r="25" fill="#0F222C" stroke="#F6E5C2" strokeWidth="5"/>
    </g>
    <ellipse rx="15" ry="9" fill={'url(#'+p+'-alloy)'}/>
    <ellipse cy="-2" rx="7" ry="5" fill="#192D38"/>
  </g>;
}

function Platform({x,y,z,body,id,primary=true,horizon=true,ghost=false}){
  const [a,b]=[body.left,body.right];
  return <g transform={'translate('+x+' '+y+') scale('+z+')'}>
    {horizon&&<g data-reference={primary?'body':'reference'}>
      <path d="M-480 0H480" stroke="#E7F8F7" strokeWidth="3" strokeOpacity=".56" strokeDasharray="19 15"/>
      {[-1,1].map(d=><path key={d} d={'M'+(d*462)+' 0h'+(-d*52)} stroke="#B5D2DA" strokeWidth="7" strokeLinecap="round"/>)}
    </g>}
    <ellipse cy="223" rx="382" ry="44" fill={'url(#'+id+'-bodyShadow)'}/>
    <g data-part={primary?'body':'reference'} data-output={JSON.stringify([a,b])}
       transform={'rotate('+body.bank+')'} opacity={ghost?.55:1}>
      <Chassis prefix={id}/>
      {body.turns.map((deg,i)=><Spinner primary={primary} key={i} deg={deg} i={i} prefix={id}/>)}
    </g>
  </g>;
}

function Pair({x,y,value,ink,height=153,wide=27}){
  return <g transform={'translate('+x+' '+y+')'}>
    {[-1,1].map(d=><g key={d} transform={'translate('+(d*(wide+9)/2)+' 0)'}>
      <rect x={-wide/2-3} y={-height-3} width={wide+6} height={height+6} rx="9" fill="#122029" stroke="#86A1A7" strokeWidth="3"/>
      <rect x={-wide/2} y={-height*value} width={wide} height={height*value} rx="7" fill={ink}/>
      <path d={'M'+(-wide/2)+' '+(-height*value+4)+'h'+wide} stroke="#FFF8E9" strokeWidth="4"/>
    </g>)}
    <path d={'M'+(-wide-18)+' '+(-height-13)+'H'+(wide+18)} stroke={C.chalk} strokeWidth="4" strokeLinecap="round"/>
  </g>;
}

function GaugePair({body,y=411,inset=69,height=170}){
  return <>{[-1,1].map((d,i)=>{
    const value=i?body.right:body.left;
    return <Pair key={d} x={480+d*(480-inset)} y={y} value={value}
      height={height} ink={value<body.full-.01?C.sun:C.mint}/>;
  })}</>;
}

function Stick({x,y,t,dy=0,dx=0}){
  return <g transform={'translate('+x+' '+y+')'}>
    <circle data-anchor="handle" r="104" fill={C.ink} stroke="#46606B" strokeWidth="5"/>
    <circle r="91" fill="#15242D" stroke="#607F86" strokeWidth="3"/>
    <path d="M-80 0H80M0 -80V80" stroke="#58777E" strokeWidth="4" strokeDasharray="9 9"/>
    <path d={'M0 0L'+(dx*t)+' '+(dy*t)} stroke="#ABC2C3" strokeWidth="17" strokeLinecap="round"/>
    <g transform={'translate('+(dx*t)+' '+(dy*t)+')'}>
      <ellipse cy="8" rx="32" ry="33" fill="#0C1924"/>
      <circle r="32" fill={C.sun} stroke="#AF783A" strokeWidth="4"/>
      <circle r="19" fill="#623D25" stroke="#FFDC78" strokeWidth="3"/>
    </g>
  </g>;
}

// A controller supplies one signed request. Individual channel values
// belong downstream, on the allocator. A filled arrow is a request, not RPM.
function Request({side,x,y,width,progress}){
  const span=width*progress;
  const tip=Math.min(29,span*.5);
  return <g transform={'translate('+x+' '+y+') scale('+side+' 1)'}>
    <path d={'M0 0H'+width} stroke={C.muted} strokeWidth="15" strokeLinecap="round"/>
    <path d="M0 -24V24" stroke={C.ice} strokeWidth="5"/>
    {span>2&&<path d={'M0 -9H'+(span-tip)+'V-25L'+span+' 0L'+(span-tip)+' 25V9H0Z'} fill={C.sun}/>}
  </g>;
}

function Feedback({t,body,id,tags}){
  // Establish the error, apply a differential command, then plot its response.
  const command=smooth(t.phase/.18);
  const follow=clamp((t.phase-.35)/.65);
  const x=32+338*follow,y=263-173*smooth(follow);
  const curve=Array.from({length:33},(_,i)=>{
    const u=i*follow/32;
    return (i?'L':'M')+(32+338*u)+' '+(263-173*smooth(u));
  }).join(' ');
  return <>
    <g transform="translate(58 132)">
      <path data-connector="" d="M0 0V298H382" stroke="#52727F" strokeWidth="4" fill="none" />
      <path data-connector="" d="M0 45H376" stroke={C.sun} strokeWidth="6" fill="none" strokeDasharray="18 12"/>
      <path data-connector="" d={'M0 263H32 '+curve} fill="none" stroke={C.mint} strokeLinecap="round" strokeWidth="10"/>
      <path data-connector="" d={'M'+x+' 45V'+y+' M'+(x-9)+' 56l9 -11l9 11 M'+(x-9)+' '+(y-12)+'l9 11l9 -11'}
        stroke={C.chalk} strokeWidth="5" fill="none"/>
      <circle cx={x} cy={y} r="9" fill={C.mint}/>
      <Label x={8} y={-2} align="start" width={386} color={C.sun}>{tags[0]}</Label>
      <Label x={8} y={348} align="start" width={386} color={C.mint}>{tags[1]}</Label>
    </g>
    <path data-connector="" d="M409 203H495l-16 -15M495 203l-16 15" strokeWidth="6" fill="none" stroke={C.chalk} opacity={command} strokeLinecap="round"/>
    <Platform {...{id,body}} x={708} y={240} z={.50}/>
    <Request side={body.side} x={708-body.side*143} y={412} width={286} progress={command}/>
    <Label linkedTo="body" x={708} y={497} width={419} alpha={command}>{tags[2]}</Label>
  </>;
}

function Mixer({t,body,id,tags,lang}){
  const incoming=smooth(t.phase*3.4);
  const outgoing=smooth((t.phase-.26)*2.65);
  const x=683,y=323,z=.554;
  const a=body.bank*Math.PI/180;
  return <>
    {centers.map(([cx,cy],i)=>{
      const first=116+i*122;
      const tx=x+z*(cx*Math.cos(a)-(cy-39)*Math.sin(a));
      const ty=y+z*(cx*Math.sin(a)+(cy-39)*Math.cos(a));
      const ink=i%2?C.mint:C.ice;
      return <g key={i}>
        <Label x={48} y={first} width={185} align="start" size={36}>{tags[i]}</Label>
        <path data-connector="" d={'M210 '+first+'C264 '+first+' 253 298 320 298'} stroke={C.muted} strokeWidth="7" fill="none"/>
        <path data-connector="" d={'M210 '+first+'C264 '+first+' 253 298 320 298'} stroke={i===0?C.sun:C.ice} strokeWidth="6" fill="none"
          pathLength="1" strokeDasharray="1" strokeDashoffset={1-incoming} strokeLinecap="round"/>
        <path data-connector="" d={'M356 303C416 303 410 '+ty+' '+tx+' '+ty} stroke={ink} strokeWidth="5" opacity=".77" fill="none"
          pathLength="1" strokeDasharray="1" strokeDashoffset={1-outgoing} strokeLinecap="round"/>
        <circle cx={tx} cy={ty} r="43" stroke={ink} strokeWidth="6" fill="none" opacity={outgoing}/>
      </g>;
    })}
    <circle data-anchor="mix-point" cx="340" cy="298" r="56" stroke={C.ice} strokeWidth="5" fill="#223C49"/>
    <path data-connector="" d="M361 275H318L341 298L318 321H361" fill="none" stroke={C.chalk} strokeWidth="8"/>
    <g opacity={incoming}>
      <path data-connector="" d="M340 172V236" stroke={C.ice} strokeWidth="4"/>
      <rect x="269" y="106" width="239" height="61" rx="17" fill={C.body}/>
      <Label linkedTo="mix-point" x={388} y={136} width={222} size={33}>{tags[4]}</Label>
    </g>
    <Platform {...{x,y,z,id,body}} horizon={false}/>
    <g opacity={outgoing}>
      <Label x={682} y={68} width={424} size={32} color={C.dim}>{sceneExample(lang)}</Label>
      {[body.left,body.right].map((value,i)=><g key={i}>
        <Pair x={548+i*272} y={534} height={72} value={value} wide={21} ink={i?C.mint:C.ice}/>
        <Label linkedTo="body" x={548+i*272} y={567} width={180} size={35}>{Math.round(100*value)+'%'}</Label>
      </g>)}
    </g>
  </>;
}

function Mechanical({id,rig,body,t,lang}){
  const {view,tags}=rig;
  const p=t.action, late=t.effect;
  const shadowAxes=body.aim;
  const ink=body.side>0?C.mint:C.sun;
  const ref={...body,bank:0,left:1,right:1,turns:[1,-1,-1,1].map(q=>q*stride(1)*(t.f+1))};
  if(view==='saturation')return <>
    <Platform {...{body,id}} x={480} y={266} z={.77+.028*p}/>
    <GaugePair body={body} height={192} y={377} inset={82}/>
    {body.side!==0&&<g transform={body.side<0?'':'translate(960 0) scale(-1 1)'} opacity={p}>
      <path data-connector="" d="M140 418V486M120 466L140 486L160 466" stroke={C.sun} strokeWidth="12" strokeLinecap="round" strokeLinejoin="round" fill="none"/>
    </g>}
  </>;
  if(view==='demand')return <>
    <Stick x={178} y={280} dx={body.side*61} t={smooth(t.phase*2.4)}/>
    <path data-connector="" d="M302 280H360l-17 -18M360 280l-17 18" strokeWidth="7" stroke={C.ice} fill="none"/>
    <path data-connector="" d="M374 279H916" transform={'rotate('+(shadowAxes*smooth(t.phase*2.4))+' 645 279)'} stroke={C.sun} strokeWidth="8" strokeDasharray="15 11" opacity={.35+.65*p}/>
    <Platform x={645} y={279} z={.64} body={body} id={id}/>
    <Label linkedTo="handle" x={172} y={494} width={280}>{tags[0]}</Label>
    <Label linkedTo="body" x={641} y={494} width={472} color={C.sun}>{tags[1]}</Label>
  </>;
  if(view==='common')return <>
    <Platform {...{body,id}} x={480} y={229-17*p} z={.79}/>
    <GaugePair body={body} height={181} y={334} inset={96}/>
    <path data-connector="" d="M157 444H803" stroke="#485F6A" strokeWidth="24" strokeLinecap="round"/>
    <path data-connector="" d={'M157 444H'+(157+646*p)} stroke={C.mint} strokeWidth="17" strokeLinecap="round"/>
    <circle cx={157+646*p} cy="444" r="25" stroke="#172C35" strokeWidth="6" fill={C.chalk}/>
    <Label linkedTo="body" x={480} y={522} width={160} size={41}>{Math.round(body.left*100)+'%'}</Label>
    <Label x={55} y={522} width={319} align="start" color={C.dim}>{tags[0]}</Label>
    <Label x={902} y={522} width={319} align="end" color={C.mint} alpha={.5+.5*late}>{tags[1]}</Label>
  </>;
  if(view==='error'){
    const angles=[body.bank,body.aim];
    const end=deg=>[472+body.side*349*Math.cos(deg*Math.PI/180),288+body.side*349*Math.sin(deg*Math.PI/180)];
    const [aa,bb]=angles.map(end);
    return <>
      <path data-connector="" d={'M472 288L'+aa.join(' ')+' A349 349 0 0 '+(body.side>0?1:0)+' '+bb.join(' ')+'Z'} fill={C.sun} opacity=".19"/>
      {angles.map((v,i)=><path data-connector="" key={i} d="M70 288H874" transform={'rotate('+v+' 472 288)'} stroke={i?C.sun:C.mint} strokeWidth="6" strokeDasharray={i?'18 12':'none'}/>)}
      <path data-connector="" d={'M'+aa.join(' ')+' A349 349 0 0 '+(body.side>0?1:0)+' '+bb.join(' ')}
        stroke={C.sun} strokeWidth="12" fill="none" strokeLinecap="round"/>
      <Platform x={472} y={288} z={.63} body={body} id={id} horizon={false}/>
      <Label linkedTo="body" x={55} y={47} align="start" width={408} size={36} color={C.mint}>{tags[0]}</Label>
      <Label x={906} y={47} align="end" width={408} size={36} color={C.sun}>{tags[1]}</Label>
      <g opacity={smooth(t.phase*5)}>
        <path transform={'translate('+bb.join(' ')+') rotate('+body.aim+')'} d="M0 8L-25 -34H25Z" fill={C.sun}/>
        <Label x={452} align="end" y={531} width={377} color={C.sun}>{tags[2]}</Label>
        <Request side={body.side} x={668-145*body.side} y={531} width={290}
          progress={Math.abs((body.aim-body.bank)/body.aim)}/>
      </g>
    </>;
  }
  if(view==='feedback')return <Feedback {...{id,body,t,tags}}/>;
  if(view==='distribute')return <Mixer {...{id,body,t,tags,lang}}/>;
  if(view==='headroom')return <>
    <Platform {...{body,id}} x={480} y={266} z={.715}/>
    <path data-connector="" d="M44 123H916" stroke={C.chalk} strokeDasharray="10 12" strokeOpacity=".6" strokeWidth="3"/>
    <GaugePair body={body} inset={99} height={259} y={395}/>
    <Label x={480} y={63} width={694} size={35} color={C.chalk}>{(lang==='hinglish'?'Misaal · ':'Example · ')+tags[2]+' 100%'}</Label>
    {[0,1].map(i=><Label linkedTo="body" key={i} x={i?915:45} y={506} width={415} size={38} align={i?'end':'start'}
      color={(i?body.right:body.left)<1?C.sun:C.mint}>{tags[i]+'  '+Math.round((i?body.right:body.left)*100)+'%'}</Label>)}
  </>;
  if(view==='contrast')return <>
    <Label x={480} y={33} width={650} size={31} color={C.dim}>{sceneExample(lang)}</Label>
    <path data-connector="" d="M480 78V550" stroke="#7F9EAB" opacity=".45" strokeWidth="3"/>
    {[ref,body].map((b,i)=>{
      const x=241+i*477;
      return <g key={i}>
        <Platform x={x} y={206} z={.495} primary={!!i} body={b} id={id}/>
        <Pair x={x-100} y={452} value={b.left} ink={b.left<1?C.sun:C.mint} height={123} wide={32}/>
        <Pair x={x+100} y={452} value={b.right} ink={b.right<1?C.sun:C.mint} height={123} wide={32}/>
        {[b.left,b.right].map((value,q)=><Label linkedTo={i?'body':'reference'} key={q} x={x+(q?100:-100)} y={488} size={33} width={185}
          color={value<1?C.sun:C.mint}>{Math.round(value*100)+'%'}</Label>)}
        <Label linkedTo={i?'body':'reference'} x={x} y={549} width={407} size={36} alpha={i?smooth(t.action*4):1}>{tags[i]}</Label>
      </g>;
    })}
  </>;
  throw Error('Missing actuator view');
}

const sceneExample=lang=>lang==='hinglish'?'Misaal · motor output':'Example · motor output';
export function RotaryPlatform({scene,frame,rig,requirement}) {
  const track=React.useMemo(()=>positions(scene,rig,requirement.holdFrames),[scene,rig,requirement]);
  const body=track[frame];
  return <Surface {...{scene,frame,rig,requirement}}>
    {(t,id)=><><Materials prefix={id}/><Mechanical {...{id,t,body,rig}} lang={scene.language}/></>}
  </Surface>;
}
