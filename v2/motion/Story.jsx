import React,{createContext,useContext} from 'react';
import {objectLens,stageBounds,comparisonShot,comparisonTile,quotedPair} from './moves.mjs';
import {Img} from 'remotion';
import {poseAt,panelAt} from './outcomes.mjs';
import {rotationAt,rotationGeometry,entranceFrames} from './rotation.mjs';
import {layerOpacity} from './kinetics.mjs';
import {appliedForces,vectorPose,vectors} from './vectors.mjs';
import {at,box,c,cap,clamp,ease,smooth,step,text} from './design.mjs';
import {objectPlane,propMaterial,subjectGeometry,schematicGeometry} from './depth.mjs';
import {DepthSurface,GroundShadow} from './DepthSurface';
import {WaitingLine} from './WaitingLine';

export const StudioAssets=createContext({});

// A failed illustration may never become a blank panel. Build an illustrative
// state from the approved event and use its existing object label outside the art.
export function EventSymbol({row,phase,target=false}){
  const blocked=['reject','overload'].includes(row?.change);
  const ok=row?.change==='recover';
  const ink=blocked?c.coral:ok?c.mint:c.amber;
  const p=smooth(phase);
  const filled=target||p>.35;
  return <svg viewBox="0 0 410 336" style={box(0,0,'100%','100%')}>
    <g transform={'translate(205 168) rotate('+((target?4:-5)*(1-.5*p))+') translate(-205 -168)'}>
      <rect x="66" y="36" rx="22" width="257" height="277" fill="#504740"/>
      <rect x="66" y="26" rx="21" width="257" height="276" fill="#B88D63"/>
      <rect x="66" y="18" rx="21" width="257" height="274" fill="#FEF2D9"/>
      <path d="M94 54h103 M94 75h64" stroke="#503A2C" strokeWidth="10" strokeLinecap="round"/>
      <path d="M92 110h201 M92 246h201" stroke="#9B8568" strokeWidth="4" strokeDasharray="8 6"/>
      {[0,1].map(i=><g key={i} transform={'translate('+(96+(i?68*(1-p):0))+' '+(130+i*53)+')'} opacity={i?(ok?1-p:p):1}>
        <path d="M7 0h104v12a9 9 0 0 0 0 18v10H7V30a9 9 0 0 0 0-18Z" fill={i&&blocked?'#BF4734':'#186B69'}/>
        <path d="M32 12h48 M32 26h29" stroke="#FCEDD1" strokeWidth="5" strokeLinecap="round"/>
      </g>)}
      <g transform={'translate(300 177) scale('+(.7+.3*p)+')'}>
        <circle cy="7" r="71" fill="#302626" opacity=".35"/>
        <circle r="70" fill={filled?ink:'#F4DCC2'} stroke="#302923" strokeWidth="6"/>
        <path d={blocked?'M-21 -21L21 21M-21 21L21 -21':ok?'M-31 0L-7 24L34 -23':
          row?.change==='inspect'?'M-4 19a23 23 0 1 1 1 0L24 41':'M-31 0H31M8 -23L31 0L8 23'}
          stroke="#302923" strokeWidth="12" strokeLinecap="round" strokeLinejoin="round" fill="none"/>
      </g>
    </g>
  </svg>;
}

// The asset registry chooses the object. Only the timing functions live here.
export function StageProp({subject=false,slot,x,y,width,frame,phase,hero=false,heroDuration=0,angle=0,shadow=true,label,muted=false,row,target=false,flat=false}){
  const asset=useContext(StudioAssets)[slot];
  const h=width*336/410;
  const first=ease((frame+1)/entranceFrames(asset?.parts,heroDuration));
  const p=phase??smooth(frame/42);
  const scale=width/410;
  const scaleIn=hero?.9+.1*first:1;
  const material=propMaterial(width,asset?.kind,{hero,shadow});
  const plane=objectPlane(asset?.kind,hero,flat);
  const transform='perspective(1600px) rotateX('+plane.x+'deg) rotateY('+(plane.y+angle+(1-first)*9)+'deg) scale('+scaleIn+')';
  return <div data-observation={subject?'subject':undefined} data-box={hero?'hero-art':undefined} style={{...box(x,y,width,h),transform,opacity:muted?.55:1,overflow:hero?'hidden':'visible'}}>
    {shadow&&<GroundShadow x={width*.08} y={h*.84} width={width*.84} phase={p}/>}
    <div style={{...box(0,0,width,h),overflow:'hidden',filter:material.filter}}>
      {asset?.parts?.map(part=>{
        // A reusable hinged layer stays attached even in a shot without a turn.
        const mount=part.anchor?asset.parts.find(base=>base.name===part.anchor.parent):part;
        return <Img key={part.name} src={part.image}
          style={{...box(mount.dx*p*scale,mount.dy*p*scale,width,h),opacity:layerOpacity(part,p)}}/>;
      })}
      {!asset?.parts&&<EventSymbol row={row} phase={p} target={target}/>}
    </div>
    {label&&<div data-check="prop-label" style={{...box(0,h+8,width,62),...text(Math.min(46,1.55*width/label.length),c.ivory),
      textAlign:'center',whiteSpace:'nowrap'}}>{label}</div>}
  </div>;
}

function Movement({frame,scene,row,vertical}) {
  const distance=at(scene,'result')-at(scene,'act');
  const action=smooth((frame-at(scene,'act'))/Math.max(12,distance-5));
  const result=step(scene,'result',frame,13);
  const blocked=row.change==='reject'||row.change==='overload';
  const color=blocked?c.coral:row.change==='recover'?c.mint:c.amber;
  const start=vertical?[415,208]:[265,283],end=vertical?[490,384]:[690,283];
  const mid=vertical?[590,277]:[469,374];
  const pos=(k,p)=>(1-p)**2*start[k]+2*(1-p)*p*mid[k]+p*p*end[k];
  if(row.change==='inspect'){
    // Follow the two actual drawings, including the vertical handoff.
    const a=stageBounds(scene.layout,!!scene.characters.length,0,null),b=stageBounds(scene.layout,!!scene.characters.length,1,null);
    const x=a.x+a.width*.5+(b.x+b.width*.5-a.x-a.width*.5)*action;
    const y=a.y+a.width*.41+(b.y+b.width*.41-a.y-a.width*.41)*action;
    return <div style={{...box(x-85,y-85,170,170),border:'7px solid '+color,
      borderRadius:'50%',boxShadow:'0 7px 10px #0808084d',opacity:step(scene,'act',frame)}}/>;
  }
  return <svg viewBox="0 0 940 600" style={box(0,0,940,600)}>
    <path d={'M'+start.join(' ')+' Q'+mid.join(' ')+' '+end.join(' ')} stroke="#ffe1b980" strokeWidth="4" strokeDasharray="11 9" fill="none"/>
    {Array.from({length:row.change==='overload'?6:1},(_,index)=>{
      const p=clamp(action*(blocked?.75:1)-index*.11);
      return <g key={index} transform={'translate('+pos(0,p)+' '+pos(1,p)+')'} opacity={p>0?1:0}>
        <rect x="-25" y="-17" width="50" height="34" rx="9" fill={color} stroke={c.ink} strokeWidth="3"/>
        <path d="M-11 -6H11M-11 5H3" stroke={c.ink} strokeWidth="4"/>
      </g>;
    })}
    <g transform={'translate('+pos(0,blocked?.78:1)+' '+pos(1,blocked?.78:1)+')'} opacity={result}>
      <circle r="37" fill={color} stroke={c.ink} strokeWidth="4"/>
      <path d={blocked?'M-13 -13L13 13M-13 13L13 -13':'M-16 0L-5 11L17 -12'} stroke={c.ink} strokeWidth="8" strokeLinecap="round" strokeLinejoin="round" fill="none"/>
    </g>
  </svg>;
}

function Vector({x=0,y=0,dx=0,dy=0,ink,opacity=1}){
  const length=Math.hypot(dx,dy);
  if(length<2)return null;
  return <g opacity={opacity} transform={'translate('+x+' '+y+') rotate('+Math.atan2(dy,dx)*180/Math.PI+')'}>
    <path d={'M0 0H'+length} stroke={c.ink} strokeWidth="19" strokeLinecap="round"/>
    <path d={'M0 0H'+length} strokeWidth="10" strokeLinecap="round" stroke={ink}/>
    <path d="M-24 -14L3 0L-24 14Z" transform={'translate('+length+' 0)'}
      stroke={c.ink} strokeWidth="3" fill={ink} strokeLinejoin="round"/>
  </g>;
}

// All transforms use the original SVG plane. Children share the parent transform
// and rotate independently around their own artwork coordinates.
function RotatingSubject({scene,frame,row,height,observation}){
  const {parts}=useContext(StudioAssets)[observation.slot];
  const {cy,scale}=rotationGeometry(height,observation.tilt);
  const {body,x,y,angles}=rotationAt(scene,observation,frame,parts[0]);
  const transform='scale('+scale+') translate('+x+'px,'+y+'px) rotate('+body+'deg)';
  const width=410*scale;
  return <>
    <GroundShadow x={470-width*.5} y={cy+scale*142} width={width}/>
    <div data-turn-body="" style={{...box(470-205,cy-168,410,336),transform,overflow:'hidden',
      filter:propMaterial(410,'prop').filter}}>
      {parts.map(part=>{
        const anchor=part.anchor;
        const turn=anchor?{transformOrigin:anchor.x+'px '+anchor.y+'px',
          transform:'rotate('+(angles.get(part.name)??0)+'deg)'}:{};
        return <Img key={part.name} src={part.image} data-layer={part.name}
          data-pivot={anchor?JSON.stringify(anchor):undefined}
          style={{...box(0,0,410,336),...turn}}/>;
      })}
    </div>
    {[row.sourceLabel,row.targetLabel].map((label,i)=><div key={i} data-check="prop-label" style={{
      ...box(40+i*455,height-103,405,56),textAlign:'center',whiteSpace:'nowrap',
      ...text(Math.min(42,625/label.length),i?c.mint:c.amber)}}>{label}</div>)}
  </>;
}

// Several forces or states can belong to the same object. Keep its center fixed.
function SingleSubject({scene,frame,row,height,view,observation,priorPhases}){
  const t=smooth((frame-at(scene,'act'))/Math.max(12,at(scene,'result')-at(scene,'act')));
  const result=step(scene,'result',frame,12);
  const physical=vectors.has(view);
  const pose=physical?vectorPose(view,t):null;
  const {cy,size,labelWidth,labelLeft,labelRight}=subjectGeometry(height);
  const length=height===611?177:238;
  const pivot=view==='pivot';
  const lens=objectLens(scene,frame);
  const ink=c.amber;
  const color=c.mint;
  const focus=useContext(StudioAssets)[row.source]?.focus;
  const radius=focus?Math.max(82,Math.min(340,size*(focus.span+36)/820)):95;
  const ringX=focus?470-size/2+size*focus.x/410:385+165*t;
  const ringY=focus?cy-size*.41+size*focus.y/410:cy-10;
  const labels=[row.sourceLabel,row.targetLabel];
  return <>
    <GroundShadow x={470-size*.53} y={cy+size*.4} width={size*1.06} phase={result}/>
    <div style={{...box(470-size/2,cy-size*.41,size,size*.82),
        transform:'rotate('+(pose?.degrees??0)+'deg) scale('+(1+.06*(lens?.phase??0))+')'}}>
      <StageProp subject={!!observation} slot={row.source} row={row} x={0} y={0} width={size} frame={frame} phase={physical?0:observation?.kind==='subject'?poseAt(observation.state,t):observation?.kind==='static'?(priorPhases?.[row.source]??0):t} shadow={false} flat={physical}/>
    </div>
    {physical?<svg viewBox={'0 0 940 '+height} style={box(0,0,940,height)}>
      <g transform={'translate(470 '+cy+')'}>
        {pivot?appliedForces(pose,size*.28,length*.7).map((force,i)=><Vector key={i} {...force} ink={i?color:ink}/>):<>
          {view!=='resolve'&&<Vector dy={length} ink={color}/>}
          <Vector dx={pose.x*length} dy={-pose.y*length} ink={ink}/>
          {pose.x>.01&&<g opacity={.55+.45*result}>
            <path d={'M0 '+(-pose.y*length)+'H'+pose.x*length+'V0'} stroke={c.ivory} fill="none" strokeWidth="4" strokeDasharray="8 7"/>
            <Vector dy={-pose.y*length} ink={c.ivory}/>
            {view==='resolve'&&<Vector dx={pose.x*length} ink={color}/>}
          </g>}
          <circle r="10" fill={c.ivory} stroke={c.ink} strokeWidth="4"/>
        </>}
      </g>
    </svg>:<div data-check="changed-part-ring" style={{...box(ringX-radius,ringY-radius,radius*2,radius*2),border:'6px solid '+ink,
       borderRadius:'50%',opacity:step(scene,'act',frame)}}/>}
    {labels.map((label,i)=><div data-check="prop-label" key={i} style={{
      ...box(i?labelRight:labelLeft,cy-49,labelWidth,116),display:'grid',alignItems:'center',textAlign:'center',textWrap:'balance',
      overflowWrap:'anywhere',opacity:i?.32+.68*t:1,...text(Math.min(42,Math.max(25,356/label.length)),i?color:ink)}}>{label}</div>)}
  </>;
}

function Comparison({row,scene,frame,view,lens,action,result,observation}){
  const progress=smooth((frame-at(scene,'act'))/Math.max(1,at(scene,'result')-at(scene,'act')));
  const assets=useContext(StudioAssets);
  const actor=!!scene.characters.length;
  const objects=[row.source,row.target].every(slot=>assets[slot]?.kind==='prop');
  const paired=view==='compare';
  const quotes=!observation&&!paired&&(!assets[row.source]?.parts||!assets[row.target]?.parts)&&quotedPair(scene.line);
  return [row.source,row.target].map((slot,i)=>{
    const p=comparisonTile(actor,i,lens);
    const label=i?row.targetLabel:row.sourceLabel;
    const reading=i?scene.copy.result:scene.copy.detail;
    const arrive=i&&!observation?action:ease((frame+1)/13);
    const panel=observation?panelAt(observation,i,progress,p):{...p,phase:i?result:0};
    const binding=observation?.[i?'right':'left'];
    if(binding&&(binding.slot!==slot||binding.condition!==label||(paired&&binding.reading!==reading)))
      throw Error('Observation detached from condition or result');
    const tone=i?c.amber:c.ivory;
    const top=91,base=actor?522:paired?704:600;
    if(quotes){
      const words=quotes[i].split(/\s+/);
      const emphasize=words.at(-1)===quotes[1-i].split(/\s+/).at(-1);
      return <div key={i} style={{...box(p.mid-210,top,420,base-top),borderRadius:32,opacity:arrive,
        background:i?'linear-gradient(145deg,#ffdf9c,#f5b95e)':'linear-gradient(140deg,#fff7dd,#f1deba)',
        boxShadow:'inset 0 3px #ffffff49,0 10px #a8815e,0 20px 20px #0906048a'}}>
        <div style={{...box(32,8,92,94),...text(100,'#815435')}}>“</div>
        <div data-check="prop-label" style={{...box(26,91,368,base-top-128),display:'grid',alignItems:'center',
          ...text(Math.min(48,Math.floor(440/Math.max(...words.map(w=>w.length)))),c.ink,1000)}}>
          <span>{words.slice(0,-1).join(' ')} <span style={{borderRadius:10,padding:'0 4px',
            background:emphasize?'rgba(77,172,131,'+result*.6+')':'transparent'}}>{words.at(-1)}</span></span>
        </div>
      </div>;
    }
    return <React.Fragment key={i}>
      {!objects&&<div style={{...box(p.mid-210,top,420,base-top),borderRadius:32,opacity:arrive,
        background:i?'linear-gradient(135deg,#604e3b,#392e27)':'linear-gradient(135deg,#414b52,#27333b)',
        boxShadow:'inset 0 2px #ffefce32,0 9px #101b21,0 14px 18px #1012185e'}}/>}
      <div style={{opacity:arrive}}>
        {panel.origin!==undefined&&<svg style={box(p.mid-210,0,420,p.label)} viewBox={'0 0 420 '+p.label}>
          <g data-marker={i?'right':'left'} transform={'translate(29 '+panel.cy+')'}>
            <path data-post="" d="M0 -83V87 M-16 87H16" stroke={c.ivory} strokeWidth="9" strokeLinecap="round"/>
            <circle cy="-85" r="12" fill={c.amber}/>
            <path d={'M0 87H'+(9+panel.gap+panel.width/2)} stroke={tone} strokeWidth="6" strokeDasharray="9 5"/>
            <path data-cap="" d={'M'+(9+panel.gap+panel.width/2)+' 73v28'} stroke={tone} strokeWidth="6"/>
          </g>
        </svg>}
        <div data-observation={binding?(i?'right':'left'):undefined}
             style={box(panel.x,panel.y,panel.width,panel.width*336/410)}>
          <StageProp slot={slot} row={row} target={!!i} x={0} y={0} width={panel.width} frame={frame}
            phase={panel.phase} angle={(i?-5:5)*(1-arrive)}/>
        </div>
        {panel.fraction!==undefined&&<div style={{...box(p.mid-155,p.label-33,310,15),background:'#ffffff30',borderRadius:8}}>
          <div style={{width:(panel.fraction*100)+'%',height:'100%',background:tone,borderRadius:8}}/>
        </div>}
        <div data-check="prop-label" style={{...box(p.mid-196,p.label,392,58),
          ...text(Math.min(43,580/label.length),tone),whiteSpace:'nowrap',textAlign:'center'}}>{label}</div>
      </div>
      {paired&&<div data-check="prop-label" style={{...box(p.mid-193,p.reading,386,65),
        opacity:observation?progress:i?result:action,borderRadius:17,background:tone,color:c.ink,display:'grid',placeItems:'center',
        textAlign:'center',...text(Math.min(39,530/reading.length),c.ink,1000),whiteSpace:'nowrap'}}>{reading}</div>}
    </React.Fragment>;
  });
}

export function Story({scene,frame,stepIndex,schematic,observation,priorPhases,view="auto"}){
  const row=scene.diagram.steps[stepIndex];
  const assets=useContext(StudioAssets);
  const queue=view==='queue';
  if(queue&&(row.source===row.target||row.change!=='inspect'||schematic))
    throw Error('Queue needs separate incoming items and a destination with no verdict or schematic');
  const {layout}=scene;
  const close=layout==='detail'||layout==='lesson';
  const lower=layout==='handoff';
  const lonely=!scene.characters.length;
  const h=lonely?843:611;
  const result=step(scene,'result',frame,14),hold=step(scene,'hold',frame,14),action=step(scene,'act',frame,19);
  const left=scene.characters[0]?.position==='left'?421:74;
  const paired=comparisonShot(row,view);
  const phaseFor=(id,i)=>{
    if(!observation)return i?result:action;
    if(observation.kind!=='subject'||observation.slot!==id)return priorPhases?.[id]??0;
    const a=at(scene,'act'),b=at(scene,'result');
    return poseAt(observation.state,smooth((frame-a)/Math.max(1,b-a)));
  };
  const color=paired?c.ivory:['overload','reject'].includes(row.change)?c.coral:
    row.change==='recover'?c.mint:c.amber;
  const width=lonely?900:579;
  const lens=objectLens(scene,frame);
  const fade=lens&&lens.target!==-1?1-smooth(lens.phase*4):1;
  return <>
    <div data-box="stage" style={{...box(70,440,940,h)}}>
      <DepthSurface height={h}/>
      {/* The action verb is a private direction. Only public labels are typeset. */}
      {observation?.kind==='rotation'?<RotatingSubject {...{scene,frame,row,height:h,observation}}/>:
        queue?<WaitingLine {...{scene,row,frame,assets}}/>:
        paired&&(view==='compare'||!schematic?.parts)?<Comparison {...{scene,frame,row,lens,view,action,result,observation}}/>:
        schematic?.parts&&!(vectors.has(view)&&row.source===row.target)?<Schematic scene={scene} frame={frame} art={schematic} row={row} height={h}/>:
        row.source===row.target?<SingleSubject scene={scene} frame={frame} row={row} height={h} view={view} observation={observation} priorPhases={priorPhases}/>:<>
      {[[row.source,row.sourceLabel],[row.target,row.targetLabel]].map(([id,label],i)=>{
        const pos=stageBounds(layout,!lonely,i,lens);
        const fixed=stageBounds(layout,!lonely,i,null);
        const caption=lens?.target===i&&lens.landed&&scene.move.preset==='map_dive'&&scene.move.label||label;
        return <div key={i} style={{...box(0,0,940,h),opacity:pos.opacity*(i?(.26+.74*action):1)}}>
          <StageProp subject={observation?.slot===id} slot={id} row={row} target={i===1} x={pos.x} y={pos.y} width={pos.width} frame={frame} phase={phaseFor(id,i)}
            angle={pos.angle} muted={i===0&&layout==='solve'&&result>.9&&fade===1}/>
          <div data-check="prop-label" style={{...box(pos.x,pos.y+pos.width*336/410+8,pos.width,62),
            ...text(Math.min(46,1.52*fixed.width/Math.max(1,caption.length)),c.ivory),textAlign:'center',
            whiteSpace:'nowrap'}}>{caption}</div>
        </div>;
      })}
      <div style={{opacity:fade}}>
        {(!close||row.change==='inspect')&&<Movement row={row} vertical={lower} frame={frame} scene={scene}/>}
        {close&&row.change!=='inspect'&&<div style={{...box(501,240,113,128),...text(96,color),opacity:action}}>
          {['overload','reject'].includes(row.change)?'×':'→'}</div>}
      </div>
      </>}
      {!lonely&&<div style={{...box(82,h-25,776,8),background:color,transformOrigin:'left',transform:'scaleX('+hold+')'}}/>}
    </div>
    <div data-box="demonstration-result" style={{...box(lonely?90:left,lonely?1305:1141,width,lonely?116:208),
      ...text(Math.min(53,Math.floor((lonely?1470:1130)/row.outcome.length)),color,1000),
      textAlign:lonely?'center':'left',opacity:result,transform:'translateY('+((1-result)*14)+'px)'}}>
      {row.outcome}
    </div>
  </>;
}

function Schematic({scene,frame,art,row,height}){
  const lens=objectLens(scene,frame);
  const shared=row.source===row.target;
  const geometry=schematicGeometry(height,shared);
  const h=geometry.drawingHeight*(lens?.phase===undefined?1:.75+.25*lens.phase),w=Math.round(h*410/336);
  const elapsed=frame-at(scene,'act');
  const travel=at(scene,'result')-at(scene,'act');
  return <>
    {art.parts.map((part,i)=>{
      const enter=i===0?0:at(scene,'act')+travel*(i-1)/Math.max(1,art.parts.length-2);
      const p=smooth((frame-enter+1)/12);
      const t=smooth(elapsed/Math.max(1,travel));
      return <Img key={part.name} src={part.image} style={{...box((940-w)/2+part.dx*t*w/410,91+(geometry.drawingHeight-h)/2+part.dy*t*h/336,w,h),
        opacity:p,transform:'translateY('+((1-p)*15)+'px)',filter:'drop-shadow(0px 6px 7px #0004)'}}/>;
    })}
    {shared&&<StageProp slot={row.source} row={row} x={470-geometry.subjectWidth/2}
      y={geometry.subjectY} width={geometry.subjectWidth} frame={frame} phase={step(scene,'result',frame)} flat/>}
    {[row.sourceLabel,row.targetLabel].map((label,i)=><div key={i} style={{
       ...box(40+i*455,height-103,405,56),textAlign:'center',opacity:i?step(scene,'result',frame):1,
       ...text(Math.min(40,635/label.length),i?c.amber:c.ivory)}}>{label}</div>)}
  </>;
}
