import React from 'react';
import {TeachingVisual} from './TeachingVisual';
import {useCurrentFrame,useVideoConfig,interpolate,staticFile} from 'remotion';
import {transmissionAt,routeScope,comparisonViewAt,comparisonFallbackAccent,incompleteComparisonLabel,comparisonLines,comparisonTooDense,deviceDisplayRow,measurementRows,rollMotion,controlIsDisabled,processRowsAt} from './plan.mjs';

const ink='#10293A', paper='#FFFDF7', green='#167566', orange='#D55427';
const surfaces={blue:'#AFD8F6',gold:'#FFDC8A',red:'#FFA89C',green:'#A4E1B3',mint:'#A1E5C8',yellow:'#F9E298',neutral:'#E1EDE8'};
const markers={blue:'#2F679A',gold:'#806010',red:'#A23F31',green:'#257342',mint:'#177565',yellow:'#806010',neutral:ink};
const ease=(f,a,b)=>interpolate(f,[a,b],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
const label={fontFamily:'Nunito, Arial',fontSize:28,fontWeight:800,fill:ink,textAnchor:'middle'};

function Rotor({x,y,dir,frame}){
  const spin=dir*frame*12;
  return <g transform={'translate('+x+' '+y+')'}>
    <circle r="65" fill="#DDEEE9"/>
    <path d="M -42 33 A 54 54 0 1 1 51 13" transform={dir<0?'scale(-1 1)':''}
      fill="none" stroke={dir>0?green:orange} strokeWidth="7" strokeLinecap="round"/>
    <path d="M 37 6 L 51 25 L 63 1" fill={dir>0?green:orange} transform={dir<0?'scale(-1 1)':''}/>
    <g transform={'rotate('+spin+')'}>
      <path d="M -44 -8 Q -21 -20 0 -5 Q 15 12 43 6 Q 18 20 0 6 Q -14 -11 -44 -8Z" fill={ink}/>
      <ellipse rx="45" ry="6" fill={ink}/>
    </g>
    <circle r="9" fill={paper} stroke={ink} strokeWidth="5"/>
  </g>
}

function FlightDiagram({diagram,focus,motionOffset=0,words=[],v2=false}){
  const frame=useCurrentFrame();
  const {durationInFrames}=useVideoConfig();
  const wordCue=pattern=>{const word=words.find(part=>pattern.test(part.text));return word?Math.round(word.start*30):undefined};
  const speedCue=wordCue(/^speed/i)??0;
  const slowCue=wordCue(/^slow/i)??speedCue;
  const reference=diagram.reference;
  const horizonStory=reference?.kind==='horizon-drift';
  const referenceCue=reference?.compareCue;
  const fixedCue=reference?.horizonCue;
  const changed=diagram.afterFlight&&frame>=diagram.cue;
  const phase=changed?diagram.afterFlight:diagram.flight;
  const inAssembly=diagram.flight==='assembly'&&['assembly','flow'].includes(phase);
  const roll=(phase==='controller'&&diagram.afterFlight==='roll'||phase==='roll'&&changed)?rollMotion({...diagram,speedCue,slowCue},frame,durationInFrames):null;
  const start=changed?diagram.cue:0;
  const end=!changed&&diagram.afterFlight?diagram.cue:durationInFrames;
  const elapsed=frame-start;
  const t=ease(frame,start,Math.max(start+1,end-1));
  const lowLeft=diagram.lowSide==='left';
  const side=horizonStory||['lift','roll','gust','tilt','controller','boost'].includes(phase);
  const slowing=phase==='slow';
  const spinning=phase==='spin'||slowing;
  const coasting=phase==='coast';
  const challenge=diagram.challenge;
  const asking=challenge&&frame>=challenge.frame;
  const answer=asking&&frame>=challenge.answer;
  const reducing=diagram.flight==='spin'&&diagram.afterFlight==='slow';
  const fastFrames=reducing?Math.min(frame,diagram.cue):0;
  const spinTime=motionOffset+(reducing?fastFrames+.5*(frame-fastFrames):frame*(slowing?.5:1));
  const reverseCue=wordCue(/^revers/i);
  const assemblyCue=diagram.diagonalCue??reverseCue;
  const previewCue=diagram.previewCue??reverseCue;
  const assemblyChanged=inAssembly&&(assemblyCue!==undefined?frame>=assemblyCue:diagram.afterFlight==='balanced');
  const bladeCue=wordCue(/^blade/i);
  const airCue=wordCue(/^down/i);
  const bladeChanged=assemblyChanged&&bladeCue!==undefined&&frame>=bladeCue;
  const airDown=inAssembly&&airCue!==undefined&&frame>=airCue;
  const previewing=phase==='spin'&&previewCue!==undefined&&frame>=previewCue;
  const proposedBalance=diagram.flight==='spin'&&diagram.afterFlight==='balanced'&&changed;
  const carryingYaw=v2&&diagram.flight==='assembly'&&phase==='assembly'&&motionOffset>0;
  const coastCue=diagram.coastCue??durationInFrames;
  const coastEnd=diagram.coastEnd??durationInFrames;
  const coastTravel=Math.min(frame,coastCue)*.12+
    Math.max(0,Math.min(frame,coastEnd)-coastCue)*.055+
    Math.max(0,frame-coastEnd)*.012;
  const angle=asking?(challenge.side==='left'?-12:12)*ease(frame,challenge.frame,challenge.frame+6):
    horizonStory&&['balanced','flow'].includes(phase)?8*(1-ease(frame,reference.horizonCue,reference.levelCue)):
    proposedBalance?-.16*(motionOffset+diagram.cue):carryingYaw?-.16*spinTime:coasting?-coastTravel:
    spinning?-.16*spinTime:phase==='gust'?(lowLeft?-12:12)*ease(t,0,.35):
    ['tilt','controller','boost'].includes(phase)?(lowLeft?-12:12):roll?roll.tilt*(lowLeft?-1:1):0;
  const drift=phase==='flow'&&horizonStory?60*ease(frame,diagram.cue??0,durationInFrames-1):0;
  const rise=phase==='lift'?54*ease(frame,start,start+35):
    phase==='boost'?30*ease(frame,start,start+35):0;
  const hubs=side?(v2?[[-104,-66],[104,-66],[-104,5],[104,5]]:[[-92,-63],[92,-63],[-92,4],[92,4]]):
    (v2?[[-104,-77],[104,-77],[-104,82],[104,82]]:[[-92,-92],[92,-92],[-92,92],[92,92]]);
  const actionActive=diagram.actionCue===undefined||frame>=diagram.actionCue;
  const caption=asking?(answer?challenge.side==='left'?'Left pair':'Right pair':challenge.side==='left'?'Left side drops':'Right side drops'):roll?.level?'Level attitude':proposedBalance?'Opposing pairs':phase==='boost'?'Equal lift • same tilt':phase==='controller'?(actionActive?(frame>=slowCue?'Low faster · high slower':'Lift the low side'):diagram.labels[0]):phase==='tilt'&&diagram.actionCue!==undefined&&actionActive&&frame<(diagram.labelCue??durationInFrames)?'Motor speed increases':airDown?'Air down from all four':bladeChanged?'Opposite-pitch blades':diagram.labels[frame>=(diagram.labelCue??diagram.cue??durationInFrames)&&diagram.afterFlight?1:0];
  return <svg width="100%" height="100%" viewBox={focus?(v2?"165 25 430 335":"130 0 500 420"):"0 0 760 420"} aria-label={caption}>
    <defs><linearGradient id="flight-surface" x2="0" y2="1"><stop stopColor="#244550"/><stop offset="1" stopColor="#102934"/></linearGradient></defs>
    {!focus&&<g><rect x="2" y="7" width="756" height="409" rx="28" fill="#081d25"/>
    <rect x="2" y="1" width="756" height="403" rx="28" fill="url(#flight-surface)" stroke="#52717a"/></g>}
    <ellipse cx={380+drift} cy={side?327:230} rx={side?152:155} ry={side?17:105} fill="#071b23" opacity={focus?".25":".65"} style={focus?{filter:"blur(9px)"}:undefined}/>
    {side&&<path d="M138 207H622" fill="none" stroke="#8AE2D4" strokeWidth="5" strokeDasharray="14 10" opacity={diagram.afterFlight==='roll'?'.9':'.55'}/>}
    {!side&&<g stroke="#fffdf7" fill="none" strokeLinecap="round">
      <path d="M380 46v71" strokeWidth="4" strokeDasharray="9 8" opacity=".85"/>
      <path d="M367 49l13-17 13 17" strokeWidth="5" strokeLinejoin="round"/>
    </g>}
    <g transform={'translate('+(380+drift)+' '+(207-rise)+') rotate('+angle+')'}>
      <image href={staticFile(v2?(side?'quad-industrial-side.webp':'quad-industrial-top.webp'):
        side?'quad-side.png':'quad.png')} x="-170" y={v2&&side?"-190":"-170"} width="340" height="340"/>
      {!side&&<path d="M0 -67l-20 35h40z" fill="#ffea00" stroke="#13222a" strokeWidth="4"/>}
      {hubs.map(([x,y],i)=>{
        const clockwise=spinning||inAssembly&&!assemblyChanged||i===0||i===3;
        const physicalSide=x<0?'left':'right';
        const low=asking?physicalSide===challenge.side:physicalSide===(lowLeft?'left':'right');
        const speedGain=phase==='tilt'&&diagram.actionCue!==undefined&&low&&actionActive?Math.max(0,frame-diagram.actionCue)*9:0;
        const turn=inAssembly?0:(roll?roll[physicalSide]:spinning?spinTime*10:frame*(phase==='boost'?15:10)+speedGain)*(clockwise?1:-1);
          const boosted=roll?roll.highlight===physicalSide&&actionActive:
            ['controller','tilt'].includes(phase)&&diagram.actionCue!==undefined&&low&&actionActive;
        const color=clockwise?'#FFDA8A':'#8AE2D4';
        return <g key={i} transform={'translate('+x+' '+y+')'}>
          <image href={staticFile('blade.png')} x="-71" y="-71" width="142" height="142" transform={'scale(1 '+(side?.4:1)+') rotate('+turn+')'}/>
          {!side&&<g transform={clockwise?'':'scale(-1 1)'}>
            <path d="M -52 16 A 54 54 0 1 1 53 12 L 43 3 M 53 12 L 63 2" fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"/>
          </g>}
          {side&&boosted&&<circle r={27+5*Math.sin(elapsed*.25)} stroke="#FFDA8A" strokeWidth="4" fill="none"/>}
          {phase==='controller'&&actionActive&&frame>=slowCue&&physicalSide!==(lowLeft?'left':'right')&&<circle r={27+5*Math.sin(elapsed*.25)} stroke="#8AE2D4" strokeWidth="4" fill="none"/>}
          {coasting&&frame>=coastCue&&[1,2].includes(i)&&<circle r={27+5*Math.sin(elapsed*.25)} stroke="#8AE2D4" strokeWidth="4" fill="none"/>}
          {inAssembly&&assemblyChanged&&!clockwise&&<circle r="57" stroke="#8AE2D4" strokeWidth="5" fill="none"/>}
          {inAssembly&&bladeChanged&&!clockwise&&<path d="M-27-13Q0-27 27-13M-27 13Q0 27 27 13" stroke="#8AE2D4" strokeWidth="5" strokeLinecap="round" fill="none"/>}
          {inAssembly&&airDown&&<path d="M0 63v28m-9-9 9 9 9-9" stroke="#8AE2D4" strokeWidth="5" strokeLinecap="round" fill="none"/>}
          {previewing&&[1,2].includes(i)&&<circle r="57" stroke="#8AE2D4" strokeWidth="5" strokeDasharray="12 9" fill="none"/>}
          {phase==='motor'&&i===0&&<circle r="65" fill="none" stroke="#FFDA8A" strokeWidth="5"/>}
        </g>;
      })}
    </g>
    {side&&referenceCue!==undefined&&fixedCue!==undefined&&fixedCue>=referenceCue&&
      frame>=referenceCue&&<g strokeLinecap="round" fill="none">
        <path d="M152 207H608" transform={`translate(${drift} 0) rotate(${angle} 380 207)`}
          stroke="#FFDA8A" strokeWidth="6" strokeDasharray="17 11"/>
        {frame>=fixedCue&&<path d="M152 207H608" stroke="#8AE2D4" strokeWidth="6"/>}
      </g>}
    {phase==='lift'&&<g stroke="#8AE2D4" fill="none" strokeWidth="6">
      {[-1,1].map(sign=><path key={sign} transform={'translate('+(380+sign*92)+' '+(244-rise)+')'} d="M0 0V64L-10 53M0 64L10 53"/>)}
      <path d="M380 70V24L368 37M380 24L392 37" stroke="#FFDA8A" opacity={rise/54}/>
    </g>}
    {phase==='boost'&&<g stroke="#FFDA8A" fill="none" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round">
      {[-1,1].map(sign=>{
        const radians=angle*Math.PI/180;
        const x=380+sign*154;
        const y=207-rise+sign*92*Math.sin(radians);
        return <path key={sign} d={`M${x} ${y+54}V${y-2}m-11 12 11-12 11 12`}/>;
      })}
      <path d="M170 318H590" stroke="#8AE2D4" strokeDasharray="14 12" opacity=".7"/>
    </g>}
    {phase==='gust'&&<path transform={lowLeft?'translate(760 0) scale(-1 1)':undefined} d="M47 168H184L165 151M184 168L165 185" fill="none" stroke="#8AE2D4" strokeWidth="8"/>}
    {phase==='flow'&&!inAssembly&&<path d="M60 356H700" strokeDasharray="20 32" strokeDashoffset={-elapsed*2} strokeWidth="5" stroke="#8AE2D4"/>}
    {focus&&phase==='tilt'&&diagram.actionCue!==undefined&&actionActive&&<g>
      <rect x="175" y={v2?302:343} width="410" height="52" rx="15" fill="#102934" stroke="#F5A77E" strokeWidth="3"/>
      <text {...label} x="380" y={v2?337:378} fontSize={Math.min(27,740/(diagram.labels[1]?.length??20))} fill={paper}>
        {frame<(diagram.labelCue??durationInFrames)?'Motor speed increases':diagram.labels[1]}
      </text>
    </g>}
    {!focus&&<text {...label} x="380" y="399" fontSize={Math.min(33,660/caption.length)} fill={paper}>{caption}</text>}
  </svg>;
}

function PhysicalFlightProcess({diagram,motionOffset}){
  const frame=useCurrentFrame();
  const active=[...(diagram.setup?[diagram.setup]:[]),...diagram.steps]
    .filter(step=>frame>=step.frame).at(-1);
  const name=active?.label;
  const lines=name?splitLabel(name,29):[];
  const coast={flight:'coast',labels:[diagram.setup?.label??diagram.steps[0].label,
    diagram.steps.at(-1).label],coastCue:diagram.steps[1]?.frame??diagram.steps[0].frame,
    coastEnd:diagram.steps.at(-1).frame};
  return <div style={{position:'relative',width:'100%',height:'100%'}}>
    <div style={{position:'absolute',inset:'-60px 0 155px'}}>
      <FlightDiagram diagram={coast} focus motionOffset={motionOffset}/>
    </div>
    {name&&<div style={{position:'absolute',left:'9%',right:'9%',bottom:105,minHeight:100,
      padding:'14px 24px',boxSizing:'border-box',display:'grid',alignContent:'center',
      textAlign:'center',borderRadius:22,background:'#102934f2',border:'2px solid #81aaa9',
      boxShadow:'0 14px 25px #05192377, inset 0 2px 0 #b5e0d033',
      color:paper,fontFamily:'Nunito, Arial',fontWeight:900,fontSize:lines.length>1?35:41,
      lineHeight:1.05}}>
      {lines.map((line,index)=><div key={index}>{line}</div>)}
    </div>}
  </div>;
}

export function RotorDiagram({diagram}){
  const f=useCurrentFrame();
  const changing=diagram.type==='balance';
  const cue=diagram.cue??30;
  const reversed=changing&&f>=cue;
  const resolved=reversed&&f>=(diagram.resultCue??cue);
  const turn=changing?0:-Math.min(15,f*.1);
  const rotors=[[-124,-88],[124,-88],[-124,88],[124,88]];
  return <svg viewBox="0 0 760 420" width="100%" height="100%" aria-label="Overhead motor diagram">
    <rect width="760" height="420" rx="28" fill={paper}/>
    <g transform={'translate(235 205) rotate('+turn+')'}>
      <path d="M -124 -88 L 124 88 M 124 -88 L -124 88" stroke={ink} strokeWidth="23" strokeLinecap="round"/>
      <rect x="-48" y="-35" width="96" height="70" rx="15" fill={ink}/>
      <path d="M -13 8 L 0 -13 L 13 8" stroke="#63E0D1" strokeWidth="6" fill="none"/>
      {rotors.map(([x,y],i)=><Rotor key={i} x={x} y={y} dir={reversed&&[0,3].includes(i)?-1:1} frame={f}/>)}
    </g>
    <rect x="460" y="52" width="268" height="316" rx="22" fill="#EEF3EF"/>
    <text {...label} x="594" y="103" fontSize={Math.min(32,410/diagram.labels[0].length)}>{diagram.labels[0]}</text>
    {[-1,1].map((dir,i)=><g key={dir} transform={'translate('+(i===0?531:657)+' 200) scale('+dir+' 1)'}>
      <path d="M -39 18 A 43 43 0 1 1 39 18" stroke={i===0?orange:green} fill="none" strokeWidth="8" strokeLinecap="round"/>
      <path d="M 23 8 L 37 32 L 54 10" fill={i===0?orange:green}/>
    </g>)}
    <text {...label} x="531" y="271" fontSize="30">{reversed?'Pair A':'Frame'}</text>
    <text {...label} x="657" y="271" fontSize="30">{reversed?'Pair B':'Rotors'}</text>
    <text {...label} x="594" y="326" fontSize="29" fill={resolved?green:orange}>{resolved?diagram.labels[2]:reversed?'Equal torque?':diagram.labels[1]}</text>
  </svg>
}

export function LiftDiagram({diagram}){
  const f=useCurrentFrame();
  const rise=ease(f,diagram.cue,diagram.cue+56);
  const y=190-75*rise;
  return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect width="760" height="420" rx="28" fill={paper}/>
    <g transform={'translate(0 '+y+')'}>
      <path d="M 155 30 L 605 30 M 295 30 L 273 76 L 307 76 M 465 30 L 487 76 L 453 76" stroke={ink} strokeWidth="14" strokeLinecap="round" fill="none"/>
      <rect x="300" y="0" width="160" height="62" rx="24" fill={ink}/>
      <circle cx="380" cy="31" r="16" fill="#57E8F1"/>
      {[172,588].map(x=><g key={x}>
        <rect x={x-26} y="-4" width="52" height="48" rx="10" fill={ink}/>
        <ellipse cx={x} cy="-10" rx={98+8*Math.sin(f*.7)} ry="7" fill={green}/>
        {[0,1,2].map(k=><path key={k} d={'M '+(x-47+k*47)+' 65 v 58 l -9 -12 m 9 12 l 9 -12'} stroke={green} strokeWidth="6" fill="none" opacity={.7+.25*Math.sin(f*.14-k)}/>)}
      </g>)}
      <path d="M 380 -19 V -79 l -14 15 M 380 -79 l 14 15" fill="none" stroke={orange} strokeWidth="9" strokeLinecap="round" opacity={rise}/>
      <text {...label} x="470" y="-53" fill={orange} opacity={rise}>{diagram.labels[1]}</text>
      <text {...label} x="380" y="134" fill={green}>{diagram.labels[0]}</text>
    </g>
    <path d="M 65 364 H 695" stroke="#B9C9C8" strokeWidth="3"/>
    <ellipse cx="380" cy="365" rx={168-55*rise} ry="9" fill="#13293a" opacity={.2-.12*rise}/>
  </svg>
}

function EndpointName({name,x}){
  const lines=splitLabel(name,11);
  const longest=Math.max(...lines.map(text=>text.length));
  const size=Math.min(29,236/longest);
  return <text {...label} x={x} fontSize={size}>
    {lines.map((text,i)=><tspan key={i} x={x} y={54+size*(.35+(i-(lines.length-1)/2)*1.13)}
      textLength={Math.min(144,text.length*size*.57)} lengthAdjust="spacingAndGlyphs">{text}</tspan>)}
  </text>;
}

function Transmission({route,frame}){
  const {visible:sending,returning,progress:travel,lost}=transmissionAt(route,frame);
  // An unstarted route must not imply that a conditional branch was chosen.
  if(!sending)return null;
  const onDevice=routeScope(route)==='device';
  const location=returning?488-(route.lost?111:216)*travel:272+216*travel;
  return <g>
    {onDevice&&<g>
      <rect x="19" y="3" width="722" height="106" rx="20" fill="#E8F1EB" stroke="#83AAA0" strokeWidth="3"/>
      <text x="380" y="101" textAnchor="middle" fill="#326057" fontSize="14" fontWeight="900" fontFamily="Nunito, Arial">ON THIS DEVICE</text>
    </g>}
    <rect x="46" y="15" width="46" height="76" rx="10" fill={ink}/>
    <rect x="51" y="22" width="36" height="59" rx="5" fill={paper}/>
    <path d="M60 85H78" stroke={paper} strokeWidth="3" strokeLinecap="round"/>
    <EndpointName x={175} name={route.from}/>
    <EndpointName x={585} name={route.to}/>
    {onDevice?<g>
      <rect x="672" y="28" width="48" height="48" rx="9" fill={ink}/>
      <rect x="683" y="39" width="26" height="26" rx="4" fill={surfaces.mint}/>
      {[0,1,2].map(i=><g key={i} stroke={ink} strokeWidth="4" strokeLinecap="round">
        <path d={`M${680+i*14} 22v6 M${680+i*14} 76v6`}/>
      </g>)}
    </g>:[0,1,2].map(i=><g key={i}>
      <rect x="669" y={19+i*24} width="52" height="20" rx="5" fill={ink}/>
      <circle cx="710" cy={29+i*24} r="4" fill={surfaces.mint}/>
    </g>)}
    <path d="M272 53H488" stroke="#93B2AD" strokeWidth="4" strokeDasharray="7 9"/>
    {sending&&<g transform={'translate('+location+' 53)'}>
      {lost?<path d="M-10 -10L10 10 M10 -10L-10 10" stroke={orange} strokeWidth="6" strokeLinecap="round"/>:
        <rect x="-14" y="-10" width="28" height="20" rx="6" fill={returning?orange:green}/>}
    </g>}
  </g>;
}

function ComparisonText({row,icon,dark=false}){
  const {lines,hasLabel}=comparisonLines(row);
  const available=icon?174:286;
  const longest=Math.max(...lines.map(line=>line.length));
  const size=Math.min(44,465/longest,available/(lines.length*1.22));
  const middle=icon?252:186;
  const leading=size*1.2;
  return <g>
    {lines.map((text,i)=><text key={i} {...label} x="172" y={middle+(i-(lines.length-1)/2)*leading+size*.35}
        fontSize={size} fill={dark?paper:i===0&&hasLabel?'#356158':ink}>{text}</text>)}
  </g>;
}

function EvidenceBoard({surface,rows,initialRows,accents,editorial,control,active,disabled,hits=[],frame=0,v2=false,layout}){
  const metrics=surface==='metrics'&&measurementRows(rows);
  if(surface==='metrics'&&layout==='pair')return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect x="10" y="12" width="740" height="396" rx="30" fill="#102E35"/>
    {rows.map((row,i)=>{
      const x=i?392:34;
      const parts=row.split(/\s+[·•]\s+/u);
      const name=metrics?.[i]?.name??(parts.length>1?parts[0]:'');
      const value=metrics?.[i]?.display??(parts.length>1?parts.slice(1).join(' · '):row);
      const lines=splitLabel(value,19);
      const size=Math.min(43,282/(.57*Math.max(...lines.map(line=>line.length))),105/lines.length);
      const color=surfaces[accents?.[i]]??surfaces.neutral;
      return <g key={i}>
        <rect x={x+5} y="47" width="330" height="326" rx="25" fill="#061D23" opacity=".55"/>
        <rect x={x} y="39" width="330" height="326" rx="25" fill="#FFFDF7"/>
        <rect x={x+18} y="55" width="294" height="7" rx="4" fill={color}/>
        {name&&<text x={x+165} y="112" textAnchor="middle" fill="#326057" fontFamily="Nunito, Arial"
          fontWeight="900" fontSize={Math.min(32,278/(.56*name.length))}>{name}</text>}
        <rect x={x+20} y="143" width="290" height="173" rx="19" fill={color}/>
        {lines.map((line,j)=><text key={j} x={x+165} y={230+size*(j-(lines.length-1)/2)*1.1+size*.34}
          textAnchor="middle" fill="#173D35" fontFamily="Nunito, Arial" fontWeight="900" fontSize={size}>{line}</text>)}
        {metrics?.[i]&&<g><rect x={x+35} y="333" width="260" height="14" rx="7" fill="#DDE8E2"/>
          <rect x={x+35} y="333" width={260*metrics[i].ratio} height="14" rx="7" fill={color}/></g>}
      </g>;
    })}
  </svg>;
  if(metrics)return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect width="760" height="420" rx="28" fill={paper}/>
    {metrics.map((metric,i)=>{
      const y=70+i*177;
      const state=accents?.[i];
      const color=!state||state==='neutral'?(i===0?'#81BBE3':'#54BC9B'):surfaces[state];
      return <g key={i} transform={'translate(0 '+y+')'}>
        <text {...label} textAnchor="start" x="46" y="0" fontSize={Math.min(34,596/metric.name.length)}>{metric.name}</text>
        <text {...label} textAnchor="end" x="714" y="0" fontSize={Math.min(46,360/metric.display.length)}>{metric.display}</text>
        <rect x="46" y="29" width="668" height="52" rx="12" fill="#E4EBE8"/>
        <rect x="46" y="29" width={668*metric.ratio} height="52" rx="12" fill={color}/>
        <path d="M46 19V91" stroke={ink} strokeWidth="4"/>
      </g>;
    })}
  </svg>;
  if(surface==='diagnostic')return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <defs>
      <linearGradient id="diagnostic-paper" x2="0" y2="1"><stop stopColor="#FFFDF7"/><stop offset="1" stopColor="#E6EEE8"/></linearGradient>
      <linearGradient id="diagnostic-shell" x2="1" y2="1"><stop stopColor="#315E58"/><stop offset=".52" stopColor="#173D35"/><stop offset="1" stopColor="#0D292C"/></linearGradient>
    </defs>
    <ellipse cx="380" cy="405" rx="355" ry="14" fill="#03191D" opacity=".35"/>
    <rect x="8" y="12" width="752" height="408" rx="28" fill="#061D23" opacity=".8"/>
    <rect width="760" height="408" rx="28" fill="url(#diagnostic-shell)" stroke="#7EA79A" strokeWidth="2"/>
    <path d="M31 21H729" stroke="#8EBCAC" strokeWidth="3" opacity=".5"/>
    <rect x="49" y="43" width="305" height="350" rx="37" fill="#061B23" opacity=".65"/>
    <rect x="42" y="35" width="305" height="350" rx="37" fill="#092A2B" stroke="#79A89B" strokeWidth="3"/>
    <rect x="57" y="49" width="275" height="323" rx="25" fill="url(#diagnostic-paper)"/>
    <rect x="146" y="56" width="98" height="10" rx="5" fill="#173D35"/>
    <text x="84" y="107" fill="#326057" fontFamily="Nunito, Arial" fontWeight="900" fontSize="22">DEVICE</text>
    <rect x="77" y="131" width="235" height="204" rx="20" fill={surfaces[accents?.[0]]??'#AFD8F6'}/>
    {splitLabel(rows[0],14).map((line,i,all)=><text key={i} x="195" y={234+(i-(all.length-1)/2)*42}
      textAnchor="middle" fill="#173D35" fontFamily="Nunito, Arial" fontWeight="900"
      fontSize={Math.min(32,205/(.57*Math.max(...all.map(text=>text.length))))}>{line}</text>)}
    <rect x="383" y="49" width="341" height="345" rx="25" fill="#061B23" opacity=".48"/>
    <rect x="375" y="40" width="341" height="345" rx="25" fill="#FFFDF7"/>
    <path d="M397 50H694" stroke="#FFFFFF" strokeWidth="4" opacity=".8" strokeLinecap="round"/>
    <path d="M407 104H686" stroke="#D7E4DD" strokeWidth="4"/>
    <text x="405" y="86" fill="#326057" fontFamily="Nunito, Arial" fontWeight="900" fontSize="24">VERIFY</text>
    <circle cx="422" cy="209" r="24" fill={surfaces[accents?.[1]]??'#F5A77E'}/>
    {(!['mint','green'].includes(accents?.[1]))?<text x="422" y="219" textAnchor="middle" fill="#173D35" fontFamily="Nunito, Arial"
      fontWeight="900" fontSize="30">?</text>:<path d="m411 208 8 8 15-18" fill="none" stroke="#173D35"
      strokeWidth="5" strokeLinecap="round" strokeLinejoin="round"/>}
    {splitLabel(rows[1],14).map((line,i,all)=><text key={i} x="581" y={219+(i-(all.length-1)/2)*41}
      textAnchor="middle" fill="#173D35" fontFamily="Nunito, Arial" fontWeight="900"
      fontSize={Math.min(32,220/(.57*Math.max(...all.map(text=>text.length))))}>{line}</text>)}
    <path d="M406 301H681" stroke="#D7E4DD" strokeWidth="3"/>
    <path d="M406 326H615" stroke="#E6EEE8" strokeWidth="3"/>
  </svg>;
  if(surface==='device'&&layout==='stack')return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <defs>
      <linearGradient id="device-focus-paper" x2="0" y2="1"><stop stopColor="#FFFDF7"/><stop offset="1" stopColor="#E9F0EA"/></linearGradient>
      <linearGradient id="device-focus-shell" x2="1" y2="1"><stop stopColor="#2A5552"/><stop offset=".48" stopColor="#12393C"/><stop offset="1" stopColor="#09272E"/></linearGradient>
    </defs>
    <ellipse cx="380" cy="405" rx="328" ry="20" fill="#061923" opacity=".3"/>
    <rect x="50" y="-28" width="676" height="484" rx="59" fill="#061A21" opacity=".6"/>
    <rect x="42" y="-38" width="676" height="484" rx="59" fill="url(#device-focus-shell)" stroke="#7EA7A0" strokeWidth="4"/>
    <path d="M72 16V360" stroke="#B6DED2" strokeWidth="4" opacity=".32" strokeLinecap="round"/>
    <rect x="61" y="-16" width="638" height="456" rx="43" fill="url(#device-focus-paper)"/>
    <rect x="290" y="12" width="180" height="15" rx="8" fill="#173D35"/>
    <text x="100" y="68" fill="#326057" fontFamily="Nunito, Arial" fontWeight="900" fontSize="23">PHONE</text>
    {rows.map((row,i)=>{
      const y=control?82+i*113:83+i*139;
      const h=control?101:124;
      const color=incompleteComparisonLabel(row)?surfaces.neutral:(surfaces[accents?.[i]]??
        (editorial?surfaces[comparisonFallbackAccent(row,initialRows[i],true)]:(i?'#A1E5C8':'#AFD8F6')));
      const lines=row.split('\n').flatMap(line=>splitLabel(line,27));
      const size=Math.min(40,500/(.58*Math.max(...lines.map(line=>line.length))),82/lines.length);
      return <g key={i}>
        <rect x="91" y={y+5} width="578" height={h} rx="19" fill="#0B303344"/>
        <rect x="86" y={y} width="578" height={h} rx="19" fill={color}/>
        <circle cx="121" cy={y+h/2} r="13" fill="#173D35"/>
        {lines.map((line,j)=><text key={j} x="413" y={y+h/2+size*(j-(lines.length-1)/2)*1.09+size*.32}
          fill="#173D35" fontFamily="Nunito, Arial" fontWeight="900" fontSize={size} textAnchor="middle">{line}</text>)}
      </g>;
    })}
    {control&&(()=>{
      const lines=splitLabel(control,26);
      const size=Math.min(38,70/lines.length,500/(.58*Math.max(...lines.map(line=>line.length))));
      return <g>
        <rect x="86" y="319" width="578" height="78" rx="20" fill={disabled?'#BAC9CC':active?'#F5A77E':'#1B6252'}/>
        {lines.map((line,i)=><text key={i} x="380" y={356+size*(i-(lines.length-1)/2)*1.03+size*.34}
          fill={disabled?'#354655':active?'#173D35':'#FFFDF7'} fontFamily="Nunito, Arial"
          fontWeight="900" fontSize={size} textAnchor="middle">{line}</text>)}
      </g>;
    })()}
  </svg>;
  if(surface==='device')return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <defs><linearGradient id="device-well" x2="0" y2="1"><stop stopColor="#E7EFEB"/><stop offset="1" stopColor="#C9D9D2"/></linearGradient></defs>
    <rect width="760" height="420" rx="28" fill="url(#device-well)"/>
    {rows.map((row,i)=>{
      const x=56+i*368;
      const color=incompleteComparisonLabel(row)?surfaces.neutral:(surfaces[accents?.[i]]??(editorial?surfaces[comparisonFallbackAccent(row,initialRows[i],true)]:(i?'#A1E5C8':'#AFD8F6')));
      // A newline is an explicit information hierarchy: the observed value
      // stays large, while the verification note sits below it. Do not flatten
      // both into the tiny context line above the result.
      // A compact expected/result label is common in generated comparisons.
      // Give its actual value the same hierarchy as an explicitly authored
      // two-line result, so an early prediction is legible on a phone too.
      const displayRow=deviceDisplayRow(row);
      const [primary,...details]=displayRow.split('\n');
      const layered=details.length>0;
      const identified=!layered&&primary.match(/^([^:]{1,16}):\s+(.+)$/u);
      const parts=row.split(/\s+•\s+/u);
      const context=parts.length>1?parts[0]:null;
      const outcome=parts.length>1?parts.slice(1).join(' • '):row;
      const lines=outcome.split(/,\s*/u).flatMap(line=>splitLabel(line,context?12:9));
      const size=Math.min(context?44:46,context?390/Math.max(...lines.map(line=>line.length)):228/(.55*Math.max(...lines.map(line=>line.length))),context?82/lines.length:128/lines.length);
      const main=splitLabel(identified?identified[2]:primary,identified?12:10);
      const detail=splitLabel(details.join(' ').trim(),18);
      const mainSize=Math.min(52,230/(.57*Math.max(...main.map(line=>line.length))),88/main.length);
      const detailSize=Math.min(30,230/(.56*Math.max(...detail.map(line=>line.length))),60/detail.length);
      const phoneHeight=control?315:373;
      return <g key={i}>
        <rect x={x+4} y="23" width="288" height={phoneHeight} rx="37" fill="#183E43" opacity=".18"/>
        <rect x={x} y="18" width="288" height={phoneHeight} rx="37" fill="#173D35"/>
        <rect x={x+11} y="29" width="266" height={control?293:349} rx="27" fill="#FFFDF7"/>
        <rect x={x+98} y="39" width="92" height="10" rx="5" fill="#173D35"/>
        <circle cx={x+32} cy="72" r="7" fill={color}/>
        <path d={`M${x+52} 72h150`} stroke="#B7CBC2" strokeWidth="5" strokeLinecap="round"/>
        <rect x={x+30} y={control?126:112} width="228" height={control?158:184} rx="20" fill={color} opacity={v2?1:.58}/>
        <path d={`M${x+30} ${control?299:316}h228`} stroke="#C5D5CF" strokeWidth="4"/>
        {identified?<>
          <text {...label} x={x+144} y="109" fontSize="30" fill="#326057">{identified[1]}</text>
          {main.map((line,k)=><text key={'value-'+k} {...label} x={x+144} y={216+mainSize*(k-(main.length-1)/2)*1.12} fontSize={mainSize}>{line}</text>)}
        </>:layered?<>
          {main.map((line,k)=><text key={'main-'+k} {...label} x={x+144} y={180+mainSize*(k-(main.length-1)/2)*1.12} fontSize={mainSize}>{line}</text>)}
          {detail.map((line,k)=><text key={'detail-'+k} {...label} x={x+144} y={263+detailSize*(k-(detail.length-1)/2)*1.12} fontSize={detailSize} fill="#326057">{line}</text>)}
        </>:<>
          {context&&<text {...label} x={x+144} y="154" fontSize={Math.min(30,180/(.62*context.length))} fill="#326057">{context}</text>}
          {lines.map((line,k)=><text key={k} {...label} x={x+144} y={(context?226:204)+size*(k-(lines.length-1)/2)*1.17} fontSize={size}>{line}</text>)}
        </>}
        <rect x={x+75} y={control?306:338} width="138" height={control?8:17} rx="8" fill={color}/>
      </g>;
    })}
    {control&&<g>
      <rect x="126" y="344" width="508" height="69" rx="21" fill="#FFFDF7" opacity=".94"/>
      <rect x="232" y={active?356:351} width="296" height="55" rx="16" fill={disabled?'#D3DADF':active?'#F5A77E':'#1B6252'}/>
      <text {...label} x="380" y={active?392:387} fontSize={Math.min(30,480/control.length)}
        fill={disabled?'#354655':active?ink:paper}>{control}</text>
      {active&&<circle cx="501" cy="379" r={10+3*(frame-hits.at(-1))} fill="none" stroke={ink} strokeWidth="3"/>}
    </g>}
  </svg>;
  if(surface==='blueprint')return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <defs><pattern id="blueprint-grid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M32 0H0V32" fill="none" stroke="#5F91A2" strokeWidth="1" opacity=".28"/></pattern></defs>
    <rect width="760" height="420" rx="28" fill="#153744"/>
    <rect width="760" height="420" rx="28" fill="url(#blueprint-grid)"/>
    <path d="M380 82v246" stroke="#95C5C9" strokeWidth="4" strokeDasharray="10 9"/>
    <path d="m367 313 13 16 13-16" stroke="#95C5C9" strokeWidth="4" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
    {rows.map((row,i)=>{
      const y=46+i*177;
      const color=incompleteComparisonLabel(row)?surfaces.neutral:(surfaces[accents?.[i]]??(editorial?surfaces[comparisonFallbackAccent(row,initialRows[i],true)]:(i?'#A1E5C8':'#AFD8F6')));
      const lines=row.split('\n').flatMap(line=>splitLabel(line,28));
      const size=Math.min(39,610/Math.max(...lines.map(line=>line.length))*1.5,94/lines.length);
      return <g key={i}>
        <rect x="53" y={y+5} width="654" height="131" rx="13" fill="#214959" stroke={color} strokeWidth="3"/>
        <path d={`M80 ${y+36}h34v-16h24 M680 ${y+104}h-34v16h-24`} stroke={color} strokeWidth="4" fill="none" strokeLinecap="round"/>
        <circle cx="122" cy={y+94} r="10" fill={color}/>
        {lines.map((line,k)=><text key={k} {...label} fill="#FFFDF7" x="380" y={y+74+size*(k-(lines.length-1)/2)*1.12} fontSize={size}>{line}</text>)}
      </g>;
    })}
  </svg>;
  const consoleView=surface==='console';
  const receipt=surface==='receipt';
  const timeline=surface==='timeline';
  const document=surface==='document';
  const tone=consoleView?paper:ink;
  const background=consoleView?'#172F3A':paper;
  const side=receipt||document||timeline;
  const top=consoleView?82:58;
  const x=side?158:60;
  const w=704-x;
  return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect x="14" y="10" width="732" height="400" rx={receipt?6:26} fill={background}/>
    {receipt&&<path d="M38 38H722 M38 382H722" stroke="#8A9D95" strokeWidth="3" strokeDasharray="10 8"/>}
    {document&&<g fill="#2D6271">
      <circle cx="83" cy="104" r="40" fill="#D9E9E7"/>
      <circle cx="83" cy="94" r="12"/>
      <path d="M61 124 Q63 105 83 105 Q103 105 105 124Z"/>
      <path d="M50 175 H115 M50 195 H107 M50 215 H93 M50 235 H116" stroke="#A4B8B8" strokeWidth="7" strokeLinecap="round"/>
    </g>}
    {timeline&&<path d="M84 110 V300" stroke="#A5B7BC" strokeWidth="5" fill="none"/>}
    {consoleView&&<g>
      <path d="M14 65H746" stroke="#40606A" strokeWidth="3"/>
      <path d="M48 30L62 40L48 50 M70 50H93" stroke="#87DBCF" strokeWidth="5" fill="none" strokeLinecap="round"/>
    </g>}
    {rows.map((row,i)=>{
      const y=top+i*154;
      const color=surfaces[accents?.[i]]??surfaces.neutral;
      const lines=row.split('\n').flatMap(line=>splitLabel(line,25));
      const size=Math.min(44,w*1.52/Math.max(...lines.map(line=>line.length)),104/lines.length);
      return <g key={i}>
        {timeline&&<circle cx="84" cy={y+60} r="21" fill={color} stroke={ink} strokeWidth="4"/>}
        {receipt&&<path d={'M50 '+(y+28)+'h64v64h-64z M50 '+(y+48)+'h64 M82 '+(y+28)+'v20'} stroke="#49706C" strokeWidth="4" fill="none"/>}
        {i===1&&<path d={'M'+x+' '+(y-17)+'H704'} stroke={consoleView?'#40606A':'#BCCDC8'} strokeWidth="2"/>}
        {v2&&<rect x={x+4} y={y+6} width={w} height="120" rx="13" fill="#071E2933"/>}
        <rect x={x} y={y} width={w} height="120" rx="13" fill={color} opacity={v2?(consoleView?.25:1):consoleView?.13:.42}/>
        <rect x={x} y={y} width="10" height="120" rx="5" fill={color}/>
        {lines.map((line,k)=><text key={k} {...label} fill={tone} fontFamily={consoleView?'monospace':label.fontFamily}
          x={x+w/2} y={y+60+size*(.34+(k-(lines.length-1)/2)*1.12)} fontSize={size}>{line}</text>)}
      </g>;
    })}
  </svg>;
}

export function ComparisonBoard({diagram,editorial=false,v2=false}){
  const f=useCurrentFrame();
  const {rows,accents,changed,settled}=comparisonViewAt(diagram,f);
  const identifiers=settled&&diagram.finalIdentifiers?diagram.finalIdentifiers:changed&&diagram.afterIdentifiers?diagram.afterIdentifiers:diagram.identifiers;
  const hits=(diagram.presses??[]).filter(frame=>frame<=f);
  const disabled=controlIsDisabled(diagram,f);
  const active=hits.length>0&&f-hits.at(-1)<7;
  if(diagram.surface){
    const diagnosing=diagram.surfaceAfter&&f>=diagram.surfaceCue;
    return <EvidenceBoard surface={diagnosing?diagram.surfaceAfter:diagram.surface} rows={rows} initialRows={diagram.labels} accents={accents} editorial={editorial}
      control={diagnosing?undefined:diagram.control} active={diagnosing?false:active} disabled={disabled}
      hits={diagnosing?[]:hits} frame={f} v2={v2} layout={diagram.layout}/>;
  }
  if(v2&&rows.length===2&&!diagram.route&&diagram.layout!=='pair')return <svg width="100%" height="100%" viewBox="0 0 864 650">
    <defs><linearGradient id="board-depth" x2=".8" y2="1"><stop stopColor="#2A5158"/><stop offset="1" stopColor="#102C38"/></linearGradient></defs>
    <rect x="15" y="24" width="834" height="607" rx="34" fill="#061D29"/>
    <rect x="8" y="12" width="834" height="607" rx="34" fill="url(#board-depth)" stroke="#719393" strokeWidth="2"/>
    <path d="M42 16H806" stroke="#CCE3D8" strokeOpacity=".5" strokeWidth="3"/>
    {diagram.icon&&<image href={staticFile(diagram.icon+'.png')} x="39" y="27" width="67" height="58"/>}
    <path d="M126 56H782" stroke="#688B8D" strokeOpacity=".65" strokeWidth="3"/>
    {rows.map((row,index)=>{
      const y=108+index*177;
      const lines=row.split('\n').flatMap(line=>splitLabel(line,28));
      const size=Math.min(48,1080/Math.max(...lines.map(line=>line.length)),124/(1.12*lines.length));
      const fill=incompleteComparisonLabel(row)?surfaces.neutral:(surfaces[accents?.[index]]??surfaces[comparisonFallbackAccent(row,diagram.labels[index],editorial)]);
      const marker=surfaces[identifiers?.[index]];
      return <g key={index}>
        <rect x="43" y={y+8} width="770" height="151" rx="22" fill="#051A2666"/>
        <rect x="37" y={y} width="770" height="151" rx="22" fill={fill}/>
        <path d={`M63 ${y+3}H781`} stroke="#FFFDF7" strokeOpacity=".65" strokeWidth="3"/>
        {marker&&<circle cx="68" cy={y+75} r="12" fill={marker} stroke={ink} strokeWidth="3"/>}
        {lines.map((line,i)=><text key={i} {...label} x="423" y={y+75+size*(.35+(i-(lines.length-1)/2)*1.12)} fontSize={size}>{line}</text>)}
      </g>;
    })}
    {diagram.control&&<g>
      <rect x="171" y="512" width="512" height="90" rx="24" fill="#061B2688"/>
      <rect x="165" y={active?511:503} width="512" height="90" rx="24" fill={disabled?'#BAC9CC':active?'#F5A77E':'#FFFDF7'}/>
      <text {...label} fill={disabled?'#354655':ink} x="421" fontSize="35">
        {splitLabel(diagram.control,22).map((line,i,lines)=><tspan key={i} x="421" y={(active?8:0)+(lines.length===1?559:540+i*35)}>{line}</tspan>)}
      </text>
      {active&&<circle cx="636" cy="549" r={10+3*(f-hits.at(-1))} fill="none" stroke={ink} strokeWidth="3"/>}
    </g>}
  </svg>;
  const top=diagram.icon||diagram.route?114:24;
  const height=((diagram.control?306:401)-top)/rows.length;
  const dense=comparisonTooDense(diagram);
  const paired=diagram.layout==='pair'&&rows.length===2&&!diagram.control&&!diagram.route&&!dense;
  return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect width="760" height="420" rx="28" fill={paper}/>
    {diagram.route&&<Transmission route={diagram.route} frame={f}/>}
    {!paired&&!diagram.route&&diagram.icon&&<image href={staticFile(diagram.icon+'.png')} x="307" y="18" width="146" height="92"/>}
    {rows.map((row,index)=>{
      const y=top+height*index;
      const lines=row.split('\n').flatMap(line=>splitLabel(line,30));
      const size=Math.min(40,(identifiers?860:1030)/Math.max(...lines.map(line=>line.length)),(height-14)/(1.12*lines.length));
      const fill=incompleteComparisonLabel(row)?surfaces.neutral:(surfaces[accents?.[index]]??surfaces[comparisonFallbackAccent(row,diagram.labels[index],editorial)]);
      const marker=surfaces[identifiers?.[index]];
      if(paired){
        const x=28+index*360;
        return <g key={index} transform={'translate('+x+' 24)'}>
          <rect width="344" height="372" rx="26" fill={fill}/>
          {marker&&<circle cx="34" cy="34" r="14" fill={marker} stroke={ink} strokeWidth="2"/>}
          {diagram.icon&&<image href={staticFile(diagram.icon+'.png')} x="90" y="26" width="164" height="140"/>}
          <ComparisonText row={row} icon={diagram.icon}/>
        </g>;
      }
      return <g key={index}>
        <rect x="40" y={y} width="680" height={height-10} rx="22" fill={fill}/>
        {marker&&<circle cx="70" cy={y+(height-10)/2} r="14" fill={marker} stroke={ink} strokeWidth="2"/>}
        {lines.map((line,i)=><text key={i} {...label} x="380" y={y+(height-10)/2+size*(.35+(i-(lines.length-1)/2)*1.12)} fontSize={size}>{line}</text>)}
      </g>;
    })}
    {diagram.control&&<g>
      <rect x="165" y={active?323:315} width="430" height="94" rx="23" fill={disabled?'#D3DADF':active?'#F5A77E':'#1B6252'}/>
      <text {...label} fill={disabled?'#354655':active?ink:paper} x="380"
        fontSize={diagram.control.length>18?34:35}>
        {splitLabel(diagram.control,18).map((line,i,lines)=><tspan key={i} x="380" y={(active?8:0)+(lines.length===1?370:351+i*35)}>{line}</tspan>)}
      </text>
      {hits.map((hit,i)=><circle key={hit} cx={585+i*35} cy="363" r="10" fill={green}/>)}
      {active&&<circle cx="516" cy="361" r={12+4*(f-hits.at(-1))} fill="none" stroke={ink} strokeWidth="4"/>}
    </g>}
  </svg>
}

function splitLabel(name,limit){
  if(name.length<=limit)return [name];
  const breaks=Array.from(name.matchAll(/\s+/g),match=>match.index)
    .filter(pos=>!/^\s*_{2,}|^\s+[•/]/.test(name.slice(pos)));
  if(!breaks.length)return [name];
  const middle=name.length/2;
  const separator=name.indexOf(' • ');
  const split=separator>0&&name.length-separator-3<=limit
    ?separator
    :breaks.reduce((best,next)=>Math.abs(next-middle)<Math.abs(best-middle)?next:best);
  return [name.slice(0,split),name.slice(split).trim().replace(/^•\s*/,'')];
}

function StepLabel({name,y}){
  const lines=splitLabel(name,24);
  if(lines.length===1){
    return <text {...label} x="406" y={y+12} fontSize={Math.min(36,750/name.length)}>{name}</text>;
  }
  const size=Math.min(32,750/Math.max(...lines.map(line=>line.length)));
  return <text {...label} x="406" fontSize={size}>
    <tspan x="406" y={y-size*.24}>{lines[0]}</tspan>
    <tspan x="406" y={y+size*.86}>{lines[1]}</tspan>
  </text>;
}

function ProcessStepLabel({name,y,frame,cue}){
  const parts=name.split(' → ');
  if(parts.length!==2||parts.some(part=>part.length>18))return <StepLabel name={name} y={y}/>;
  const progress=ease(frame,cue,cue+8);
  return <g>
    <text {...label} x="406" y={y-11} fontSize="32">{parts[0]}</text>
    <text {...label} x="406" y={y+27} fontSize="32"
      opacity={.55+.45*progress}>{parts[1]}</text>
  </g>;
}

function DecisionDiagram({steps,accents}){
  const frame=useCurrentFrame();
  const [question,...outcomes]=steps;
  if(frame<question.frame)return null;
  if(frame<outcomes[0].frame)return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <ellipse cx="380" cy="293" rx="286" ry="16" fill="#03191D" opacity=".22"/>
    <rect x="84" y="139" width="592" height="141" rx="25" fill="#173D35"/>
    <rect x="84" y="126" width="592" height="141" rx="25" fill={paper} stroke="#7EA79A" strokeWidth="2"/>
    <g transform="translate(-26 123)"><StepLabel name={question.label} y={73}/></g>
  </svg>;
  return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect width="760" height="420" rx="28" fill={paper}/>
    <rect x="84" y="24" width="592" height="98" rx="22" fill="#DDEEE9"/>
    <g transform="translate(-26 0)"><StepLabel name={question.label} y={73}/></g>
    {outcomes.map(({label:name,frame:cue},i)=>{
      if(frame<cue)return null;
      const x=i?560:200;
      const lines=splitLabel(name,17);
      const size=Math.min(32,510/Math.max(...lines.map(line=>line.length)));
      return <g key={i}>
        <path d={'M380 122 V158 H'+x+' V192 m-9 -9 l9 9 l9 -9'} fill="none" stroke={green} strokeWidth="5" strokeLinejoin="round"/>
        <rect x={x-164} y="204" width="328" height="176" rx="22" fill={surfaces[accents?.[i]]??surfaces.blue}/>
        <text {...label} x={x} fontSize={size}>
          {lines.map((line,j)=><tspan key={j} x={x} y={292+size*(.35+1.18*(j-(lines.length-1)/2))}>{line}</tspan>)}
        </text>
      </g>;
    })}
  </svg>;
}

function BacktraceDiagram({diagram,evidence,v2=false}){
  const frame=useCurrentFrame();
  const steps=diagram.steps;
  const part=(label,side)=>String(label).split('←')[side==='right'?1:0]?.trim()||'';
  const answer=diagram.traceAnswer||part(steps[0].label,'left');
  const model=part(steps[0].label,'right')||'Model input';
  const modelStep=step=>(part(step.label,'right')||step.label).trim();
  const modelValue=diagram.traceBack?(frame<steps[0].frame?diagram.setup?.label??'Model input':
    frame<steps[1].frame?modelStep(steps[0]):frame<steps.at(-1).frame?
      modelStep(steps[1]):modelStep(steps.at(-1))):model;
  const sourceStep=steps[1];
  const last=steps.at(-1);
  const sourceLabel=frame>=last.frame?last.label:sourceStep.label;
  const source=(part(sourceLabel,'right')||sourceLabel).replace(/^source:\s*/i,'');
  const enterAt=cue=>frame<cue?0:.55+.45*ease(frame,cue,cue+9);
  const modelIn=enterAt(diagram.traceBack?diagram.setup?.frame??steps[0].frame:steps[0].frame);
  const modelActive=enterAt(steps[0].frame);
  const sourceIn=enterAt(sourceStep.frame);
  const valueIn=enterAt(last.frame);
  const sourceTrace=ease(frame,last.frame,last.frame+22);
  const current=evidence?.before||'';
  const text=(value,x,y,max,size=31,color=ink,available=150)=>{
    const lines=splitLabel(value,max);
    return <text x={x} y={y} fill={color} fontFamily="Nunito, Arial" fontSize={size} fontWeight="900" textAnchor="middle">
      {lines.map((line,i)=><tspan key={i} x={x} dy={i?size*1.14:0}
        textLength={Math.min(available,line.length*size*.55)} lengthAdjust="spacingAndGlyphs">{line}</tspan>)}
    </text>;
  };
  if(v2)return <svg width="100%" height="100%" viewBox="0 0 864 650" aria-label="Trace an answer back to its source">
    <defs>
      <linearGradient id="trace-v2-body" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#214B50"/><stop offset="1" stopColor="#0B2834"/></linearGradient>
      <linearGradient id="trace-v2-sheet" x1="0" x2=".9" y1="0" y2="1"><stop stopColor="#FFFDF7"/><stop offset="1" stopColor="#E5E8DE"/></linearGradient>
    </defs>
    <rect x="14" y="12" width="836" height="626" rx="35" fill="#071E28" stroke="#557C7F" strokeWidth="2"/>
    <text x="58" y="57" fill="#B8DED2" fontFamily="Nunito, Arial" fontWeight="900" fontSize="27" letterSpacing="2">TRACE THE ANSWER</text>
    <rect x="60" y="98" width="744" height="137" rx="28" fill="#041721"/>
    <rect x="54" y="90" width="744" height="137" rx="28" fill="url(#trace-v2-body)" stroke="#78A7A3" strokeWidth="3"/>
    <rect x="82" y="116" width="91" height="88" rx="16" fill="#09242F" stroke="#9BC5BC" strokeWidth="3"/>
    <rect x="112" y="124" width="31" height="4" rx="2" fill="#9BC5BC"/>
    <circle cx="128" cy="189" r="4" fill="#9BC5BC"/>
    <text x="204" y="135" fill="#A7D5CA" fontFamily="Nunito, Arial" fontWeight="900" fontSize="25" letterSpacing="1">ANSWER</text>
    {text(answer,499,187,22,54,'#FFD0AA',555)}
    <path d="M432 230V260m-11 -10 11 11 11-11" stroke="#F5A77E" strokeWidth="6" fill="none" strokeLinecap="round" opacity={modelIn}/>
    <rect x="97" y="279" width="675" height="114" rx="24" fill="#041721"/>
    <rect x="90" y="270" width="675" height="114" rx="24" fill="#DDEDE5" stroke="#8AB6A8" strokeWidth="3"/>
    <circle cx="148" cy="327" r="29" fill="#173D35"/>
    <circle cx="148" cy="327" r={12+4*modelActive} fill={modelActive?'#F5A77E':'#A7B8AD'}/>
    <text x="205" y="314" fill="#4A756D" fontFamily="Nunito, Arial" fontWeight="900" fontSize="24" letterSpacing="1">MODEL INPUT</text>
    {modelIn>0&&text(modelValue,478,359,36,modelValue.length>25?33:42,ink,525)}
    <path d="M432 386V419m-11 -11 11 11 11-11" stroke="#F5A77E" strokeWidth="6" fill="none" strokeLinecap="round" opacity={sourceIn}/>
    <rect x="67" y="439" width="744" height="184" rx="21" fill="#041721"/>
    <rect x="60" y="430" width="744" height="184" rx="21" fill="url(#trace-v2-sheet)" stroke="#D2DCCF" strokeWidth="3"/>
    <path d="M90 471H772" stroke="#CBD9CF" strokeWidth="4"/>
    <text x="90" y="462" fill="#4B746C" fontFamily="Nunito, Arial" fontWeight="900" fontSize="25" letterSpacing="1">SOURCE DOCUMENT</text>
    {!sourceIn&&<text x="432" y="557" fill="#9CB9AF" fontFamily="Nunito, Arial" fontWeight="900" fontSize="67" textAnchor="middle">?</text>}
    {sourceIn>0&&<g opacity={sourceIn}>
      <rect x="88" y="485" width="688" height="62" rx="12" fill={valueIn>.5?'#F5A77E':'#D7E8DB'}/>
      {text(source,432,528,32,43,ink,646)}
    </g>}
    {current&&<g><rect x="90" y="551" width="684" height="52" rx="12" fill="#173D35"/>
      <text x="432" y="589" fill="#D4EEE3" fontFamily="Nunito, Arial" fontWeight="900" fontSize="37" textAnchor="middle"
        textLength={Math.min(640,(9+current.length)*37*.55)} lengthAdjust="spacingAndGlyphs">CURRENT: {current}</text></g>}
    {valueIn>0&&<g opacity={valueIn}>
      <path d="M804 510H825V164H798" fill="none" stroke="#456D70" strokeWidth="5" strokeLinecap="round"/>
      <path d="M804 510H825V164H798" fill="none" stroke="#F5A77E" strokeWidth="7" strokeLinecap="round"
        pathLength="1" strokeDasharray="1" strokeDashoffset={1-sourceTrace}/>
      {sourceTrace>0&&sourceTrace<1&&<circle cx="825" cy={510-346*sourceTrace} r="9" fill="#FFFDF7" stroke="#F5A77E" strokeWidth="4"/>}
      {sourceTrace>=1&&<circle cx="825" cy="164" r="9" fill="#F5A77E"/>}
    </g>}
  </svg>;
  return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <defs>
      <linearGradient id="trace-phone" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#264E5D"/><stop offset="1" stopColor="#071B2A"/></linearGradient>
      <linearGradient id="trace-paper" x1="0" x2="1" y1="0" y2="1"><stop stopColor="#FFFDF7"/><stop offset="1" stopColor="#E9E7DD"/></linearGradient>
    </defs>
    <text x="28" y="35" fill="#CBE8DD" fontFamily="Nunito, Arial" fontWeight="900" fontSize="24" letterSpacing="2">TRACE BACK</text>
    <rect x="33" y="99" width="208" height="278" rx="32" fill="#04131C66"/>
    <rect x="23" y="85" width="208" height="278" rx="32" fill="url(#trace-phone)" stroke="#A4C8C2" strokeWidth="4"/>
    <rect x="98" y="99" width="57" height="6" rx="3" fill="#8BA9AA"/>
    <rect x="39" y="134" width="176" height="208" rx="19" fill="#183C48"/>
    <text x="127" y="170" fill="#A8D2CA" fontFamily="Nunito, Arial" fontWeight="900" fontSize="20" textAnchor="middle" letterSpacing="1">ANSWER</text>
    {text(answer,127,220,12,33,'#FFC09A',150)}
    <rect x="290" y="157" width="191" height="176" rx="27" fill="#04131C66"/>
    <rect x="279" y="145" width="191" height="176" rx="27" fill="#DDEDE5" stroke="#78ABA0" strokeWidth="4"/>
    <circle cx="375" cy="188" r="22" fill="#173D35"/>
    <circle cx="375" cy="188" r={10+4*modelIn} fill={modelIn?'#F5A77E':'#A7B8AD'}/>
    <text x="375" y="239" fill={modelIn?'#397365':'#7F9D94'} fontFamily="Nunito, Arial" fontWeight="900" fontSize="28" textAnchor="middle"
      textLength="154" lengthAdjust="spacingAndGlyphs">MODEL INPUT</text>
    {!/^model input$/i.test(model)&&<g opacity={modelIn} transform={`translate(0 ${10*(1-modelIn)})`}>{text(model,375,278,11,31,ink,155)}</g>}
    <rect x="544" y="92" width="195" height="281" rx="16" fill="#04131C66"/>
    <rect x="532" y="79" width="195" height="281" rx="16" fill="url(#trace-paper)" stroke="#E7D9C4" strokeWidth="4"/>
    <text x="629" y="125" fill="#52766D" fontFamily="Nunito, Arial" fontWeight="900" fontSize="30" textAnchor="middle">SOURCE</text>
    <path d="M552 144H703 M552 154H679" stroke="#D0DED1" strokeWidth="5" strokeLinecap="round"/>
    {!sourceIn&&<text x="629" y="248" fill="#91AEA6" fontFamily="Nunito, Arial" fontWeight="900" fontSize="72" textAnchor="middle">?</text>}
    <g opacity={sourceIn} transform={`translate(0 ${11*(1-sourceIn)})`}>
      <rect x="549" y="183" width="161" height="125" rx="13" fill={valueIn>.5?'#F7B48D':'#DCEDE4'}/>
      {text(source,629,230,11,34,ink,145)}
    </g>
    <path d="M267 232H244 m10 -9 l-10 9 10 9" fill="none" stroke="#F5A77E" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" opacity={modelIn}/>
    <path d="M520 232H480 m10 -9 l-10 9 10 9" fill="none" stroke="#F5A77E" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" opacity={sourceIn}/>
    {current&&<g><rect x="279" y="359" width="448" height="43" rx="15" fill="#173D35" stroke="#78ABA0" strokeWidth="2"/>
      <text x="503" y="388" fill="#D4EEE3" fontFamily="Nunito, Arial" fontWeight="900" fontSize="27" textAnchor="middle"
        textLength={Math.min(416,(9+current.length)*27*.55)} lengthAdjust="spacingAndGlyphs">CURRENT: {current}</text></g>}
  </svg>;
}

function ProcessDiagram({steps,surface,accents,purpose,setup,relation,connected=false}){
  const frame=useCurrentFrame();
  if(frame<steps[0].frame&&!(setup&&frame>=setup.frame))return null;
  const worksheet=purpose==='worksheet'||steps.every(step=>step.label.includes('?'));
  const tones=worksheet?steps.map(()=>'neutral'):accents;
  const visibleSteps=processRowsAt(steps,frame);
  const visible=visibleSteps.map(step=>worksheet?{
    ...step,label:step.label.replace(/\s*(?:_{2,}|\.{3,}|…+)\s*$/u,'').trim()}:step);
  const stepFill=(index,fallback)=>tones?.[index]?surfaces[tones[index]]:fallback;
  const stepMarker=(index,fallback)=>tones?.[index]?markers[tones[index]]:fallback;
  if(surface==='console')return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect x="3" y="7" width="754" height="406" rx="22" fill="#102C3A" stroke="#688E93" strokeWidth="4"/>
    <path d="M3 64H757" stroke="#5C8288" strokeWidth="3"/>
    {[0,1,2].map(i=><circle key={i} cx={35+i*27} cy="36" r="7" fill={['#F5A77E','#F5D995','#A1E5C8'][i]}/>)}
    {setup&&frame>=setup.frame&&frame<steps[0].frame&&<g>
      <rect x="25" y="83" width="710" height="105" rx="12" fill={surfaces.yellow}/>
      <text x="48" y="114" fill={ink} fontFamily="Nunito, Arial" fontWeight="800" fontSize="36">
        {splitLabel(setup.label,26).map((line,i)=><tspan key={i} x="48" dy={i?39:0}>{line}</tspan>)}
      </text>
    </g>}
    {visible.map(({label:name,frame:cue},i)=>{
      const y=127+i*105;
      const lines=splitLabel(name,26);
      const size=Math.min(40,615/(.56*Math.max(...lines.map(line=>line.length))));
      const active=i===visible.length-1;
      const tone=tones?.[steps.indexOf(visibleSteps[i])];
      // The spoken cue must show the complete state at full contrast. A small
      // slide provides motion without delaying or dimming the information.
      const travel=1-ease(frame,cue,cue+7);
      return <g key={i} transform={`translate(0 ${8*travel})`}>
        {(active||tone)&&<rect x="25" y={y-48} width="710" height="97" rx="10" fill={tone?surfaces[tone]:'#1A4551'}/>}
        <text x="50" y={y+12} fill={tone?markers[tone]:active?'#F5A77E':'#9AC8BD'} fontFamily="monospace" fontSize="37">›</text>
        <text x="105" fill={tone?ink:active?paper:'#CEE0DB'} fontFamily="Nunito, Arial" fontWeight="800" fontSize={size}>
          {lines.map((line,j)=><tspan key={j} x="105" y={y+(j-(lines.length-1)/2)*size*1.06+size*.32}>{line}</tspan>)}
        </text>
      </g>;
    })}
    {connected&&visibleSteps.slice(1).map((step,index)=>{
      if(steps.indexOf(step)!==steps.indexOf(visibleSteps[index])+1)return null;
      const pending=/\?|pending|unverified/iu.test(step.label+' '+visibleSteps[index].label);
      return <path key={'link-'+index} d={`M78 ${151+index*105}V${208+index*105}`}
        fill="none" stroke={pending?'#F5D995':'#A1E5C8'} strokeWidth="5" strokeLinecap="round"
        strokeDasharray={pending?'8 9':undefined}/>;
    })}
  </svg>;
  if(surface==='document')return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect x="77" y="0" width="606" height="420" rx="17" fill={paper}/>
    <path d="M134 58H630" stroke="#D7E4DF" strokeWidth="7" strokeLinecap="round"/>
    <path d="M134 76H495" stroke="#E6EEE9" strokeWidth="6" strokeLinecap="round"/>
    {visible.map(({label:name,frame:cue},i)=>{
      const y=139+i*92;
      const lines=splitLabel(name,27);
      const size=Math.min(33,470/(.56*Math.max(...lines.map(line=>line.length))));
      const active=i===visible.length-1;
      const progress=ease(frame,cue,cue+8);
      return <g key={i} opacity={progress} transform={`translate(0 ${7*(1-progress)})`}>
        {(active||tones?.[i])&&<rect x="118" y={y-39} width="525" height="76" rx="13" fill={stepFill(i,'#FFE1CA')}/>}
        <circle cx="146" cy={y-1} r="19" fill={stepMarker(i,active?'#D26A3F':'#207A6B')}/>
        <text {...label} x="146" y={y+8} fontSize="25" fill={paper}>{i+1}</text>
        <text x="190" fill={ink} fontFamily="Nunito, Arial" fontWeight="800" fontSize={size}>
          {lines.map((line,j)=><tspan key={j} x="190" y={y+(j-(lines.length-1)/2)*size*1.08+size*.32}>{line}</tspan>)}
        </text>
        <path d={`M135 ${y+46}H627`} stroke="#DDE8E2" strokeWidth="2"/>
      </g>;
    })}
  </svg>;
  if(surface==='blueprint')return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect width="760" height="420" rx="24" fill="#123F4B"/>
    {[...Array(9)].map((_,i)=><path key={i} d={`M${i*95} 0V420`} stroke="#86B3B5" strokeOpacity=".12" strokeWidth="2"/>)}
    {[...Array(6)].map((_,i)=><path key={i} d={`M0 ${i*84}H760`} stroke="#86B3B5" strokeOpacity=".12" strokeWidth="2"/>)}
    {setup&&frame>=setup.frame&&<g>
      <rect x="24" y="15" width="712" height="53" rx="12" fill="#DDEEE9"/>
      <text {...label} x="380" y="51" fontSize={Math.min(30,620/Math.max(1,setup.label.length))}>{setup.label}</text>
    </g>}
    {visible.map(({label:name,frame:cue},i)=>{
      const count=steps.length;
      const paired=count===2;
      const width=620;
      const left=70;
      const top=paired?79+i*154:76+i*112;
      const height=paired?133:101;
      const lines=splitLabel(name,paired?29:32);
      const size=Math.min(paired?38:34,890/Math.max(...lines.map(line=>line.length)));
      const active=i===visible.length-1;
      const progress=ease(frame,cue,cue+8);
      return <g key={i} transform={`translate(0 ${8*(1-progress)})`}>
        {i>0&&<path d={`M380 ${top-12}v10`} fill="none" stroke="#9AC8BD" strokeWidth="4"/>}
        <rect x={left} y={top} width={width} height={height} rx="18" fill={stepFill(i,active?'#F5A77E':'#DCEDE8')} stroke="#9AC8BD" strokeWidth="3"/>
        <circle cx={left+37} cy={top+height/2} r="20" fill={stepMarker(i,'#17665B')}/>
        <text {...label} x={left+37} y={top+height/2+8} fontSize="24" fill={paper}>{i+1}</text>
        <text {...label} x={left+87} textAnchor="start" fontSize={size}>
          {lines.map((line,j)=><tspan key={j} x={left+87} y={top+height/2+(j-(lines.length-1)/2)*size*1.04+size*.32}>{line}</tspan>)}
        </text>
      </g>;
    })}
  </svg>;
  const gap=steps.length===3?130:176;
  const start=210-(steps.length-1)*gap/2;
  const bottom=start+gap*(visible.length-1)+64;
  return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect width="760" height={bottom} rx="28" fill={paper}/>
    {steps.slice(1).map((step,i)=>{
      const travel=ease(frame,step.frame-12,step.frame);
      if(frame<step.frame-12||frame>=step.frame)return null;
      const top=start+i*gap+43;
      return <circle key={'signal-'+i} cx="380" cy={top+(gap-86)*travel} r="10" fill={green}
        stroke={paper} strokeWidth="3"/>;
    })}
    {visible.map(({label:name,frame:cue},i)=>{
      const y=start+i*gap;
      const current=i===visible.length-1;
      const progress=ease(frame,cue,cue+8);
      return <g key={i}>
        {i>0&&(relation==='contrast'?<g>
          <circle cx="380" cy={y-gap/2} r="28" fill="#173D35"/>
          <text x="380" y={y-gap/2+15} fill="#F5A77E" fontFamily="Nunito, Arial" fontSize="49"
            fontWeight="900" textAnchor="middle">≠</text>
        </g>:<path d={'M380 '+(y-gap+42)+' v'+(gap-88)+' m-10 -10 l10 10 10 -10'}
          stroke={worksheet?ink:green} strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" fill="none"/>)}
        <rect x="84" y={y-42} width="592" height="84" rx="22"
          fill={relation==='contrast'?(i?'#F5A77E':surfaces.mint):stepFill(i,current?'#F5A77E':surfaces.mint)}/>
        <g transform={'translate(0 '+(1-progress)*6+')'}>
          <circle cx="132" cy={y} r="24" fill={stepMarker(i,current?ink:green)}/>
          <text {...label} x="132" y={y+10} fill={paper}>{relation==='contrast'?(i?'B':'A'):i+1}</text>
          <ProcessStepLabel name={name} y={y} frame={frame} cue={cue}/>
        </g>
      </g>;
    })}
  </svg>;
}

export function Diagram({diagram,focus,motionOffset=0,words=[],editorial=false,traceEvidence=null,v2=false}){
  const f=useCurrentFrame();
  if(diagram.teaching)return <TeachingVisual visual={diagram.teaching} control={diagram.control} presses={diagram.presses} controlDisabled={diagram.controlDisabled} enableCue={diagram.enableCue} disableAfterLastPress={diagram.disableAfterLastPress}/>;
  if(diagram.flight)return <FlightDiagram diagram={diagram} focus={focus} motionOffset={motionOffset} words={words} v2={v2}/>;
  if(diagram.subjectFlight==='coast'&&diagram.type==='flow'&&diagram.steps)
    return <PhysicalFlightProcess diagram={diagram} motionOffset={motionOffset}/>;
  if(diagram.setup&&diagram.surface!=='console'&&f>=diagram.setup.frame&&f<diagram.steps[0].frame){
    return <svg width="100%" height="100%" viewBox="0 0 760 420">
      <rect y="138" width="760" height="144" rx="28" fill={paper}/>
      <rect x="48" y="160" width="664" height="100" rx="22" fill={surfaces.yellow}/>
      <g transform="translate(-26 0)"><StepLabel name={diagram.setup.label} y={210}/></g>
    </svg>;
  }
  if(diagram.branch)return <DecisionDiagram steps={diagram.steps} accents={diagram.accents}/>;
  if(diagram.type==='flow'&&diagram.steps?.length>=2&&diagram.surface==='console'&&
      (diagram.traceBack||/\b(?:trace back|backtrace|backward trace)\b/i.test(diagram.setup?.label||'')&&
      diagram.steps.some(step=>step.label.includes('←'))))
    return <BacktraceDiagram diagram={diagram} evidence={traceEvidence} v2={v2}/>;
  if(diagram.type==='flow'&&diagram.steps)return <ProcessDiagram steps={diagram.steps}
    surface={diagram.relation==='contrast'?undefined:diagram.surface} accents={diagram.accents}
    purpose={diagram.purpose} setup={diagram.setup} relation={diagram.relation}
    connected={diagram.connected}/>;
  if(diagram.type==='flow'&&diagram.labels.length===2)return <ProcessDiagram
    steps={diagram.labels.map(name=>({label:name,frame:0}))} accents={diagram.accents}/>;
  if(diagram.type==='comparison')return <ComparisonBoard diagram={diagram} editorial={editorial} v2={v2}/>;
  if(diagram.type==='lift')return <LiftDiagram diagram={diagram}/>;
  if(['rotors','balance'].includes(diagram.type))return <RotorDiagram diagram={diagram}/>;
  const labels=diagram.labels;
  const count=Math.max(1,labels.length);
  const step=680/count;
  return <svg width="100%" height="100%" viewBox="0 0 760 420">
    <rect width="760" height="420" rx="28" fill={paper}/>
    {labels.map((name,i)=>{
      const x=40+step*(i+.5);
      const p=ease(f,(diagram.cue??0)+i*12,(diagram.cue??0)+i*12+10);
      return <g key={i} opacity={p} transform={'translate(0 '+(1-p)*15+')'}>
        {i>0&&<path d={'M '+(x-step*.58)+' 210 h 24 l -8 -7 m 8 7 l -8 7'} stroke={green} strokeWidth="5" fill="none"/>}
        <rect x={x-step*.4} y="148" width={step*.8} height="124" rx="16" fill={i===labels.length-1?'#F5A77E':'#DDEEE9'}/>
        <text {...label} x={x} y="219" fontSize={Math.min(30,(step*.68)/Math.max(1,name.length)*1.7)}>{name}</text>
      </g>
    })}
  </svg>
}
