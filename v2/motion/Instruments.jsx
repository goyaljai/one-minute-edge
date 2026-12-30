import React from 'react';
import {at, box, c, cap, ease, interval, motion, radius, shadow, smooth, step, text, type} from './design.mjs';

const width = 934;
const span = 818;
const x = 58;
const lit = 'linear-gradient(135deg,#8D806E,#47413A 15%,#28292D 58%,#685448)';
const stripes = 'repeating-linear-gradient(125deg,#64130c30 0 8px,transparent 8px 17px)';

function Instrument({children,top=490,height=610,scale=1}) {
  return <div data-box="instrument" style={{...box(73,top,width,height),borderRadius:radius.panel,
    transform:`scale(${scale})`,background:lit,boxShadow:'inset 1px 2px 2px #FFE8BE80,0 7px 0 #554333,0 13px 0 #191713,'+shadow}}>
    <div style={{...box(8,8,width-16,height-16),borderRadius:radius.panel-7,
      background:'linear-gradient(135deg,#383635 1%,#262627 50%,#232324 100%)',
      boxShadow:'inset 0 2px 8px #13080288'}}/>
    {[19,width-38].flatMap(left=>[21,height-41].map(y=>
      <div key={left+'-'+y} style={{...box(left,y,18,18),borderRadius:15,transform:'rotate(-35deg)',
        background:'linear-gradient(#948373,#504c4a)',boxShadow:'0 1px 2px #D6BD9370,0 -2px 2px #0009'}}>
        <div style={{...box(3,7,12,3),background:'#1C1918'}}/></div>))}
    {children}
  </div>;
}

function Slug({label,rate}) {
  return <div style={{...box(x,40,span,53),display:'flex',alignItems:'center',gap:14}}>
    <div style={{width:13,height:13,borderRadius:40,background:c.amber,boxShadow:'0 0 13px #ffc36c77'}}/>
    <div style={cap(28,c.paper)}>{label}</div>
    <div style={{...text(36,c.amber),marginLeft:'auto',fontVariantNumeric:'tabular-nums'}}>{rate} Hz</div>
  </div>;
}

// The same millisecond axis is used in every lane and every diagnostic state.
export function scaleFor({rates,workMs,uiMs}) {
  const period=interval(rates[1]);
  const range=Math.max(2*period, Math.max(workMs,uiMs)*1.18);
  const ms=n=>n/range*span;
  return {ms, period, range};
}
function Rule({axis, top, height, progress=1, warning=false}) {
  const {ms,period,range}=axis;
  const accent=warning?c.coral:c.amber;
  return <>
    <div style={{...box(x,top,span,height),borderTop:'2px solid #EADAC653'}}>
      {Array.from({length:21},(_,i)=><div key={i} style={{...box(span*i/20,1,2,i%5===0?22:11),
        background:i%5===0?'#D3C9B6A1':'#B2A99568'}}/>)}
      {[0,.25,.5,.75,1].map(i=><div key={i} style={{...box(span*i,26,1,height-26),background:'#FFECC421'}}/>)}
      <span style={{...box(-1,-49,120,42),...text(31,c.muted)}}>0 ms</span>
      <span style={{...box(span-158,-49,158,42),...text(31,c.muted),textAlign:'right'}}>{range.toFixed(1)} ms</span>
    </div>
    <div style={{...box(x+ms(period)-2,top-9,4,height*progress+9),borderLeft:'4px dashed '+accent,
      opacity:progress,zIndex:2,filter:'drop-shadow(0px 1px 1px #27150E)'}}>
      <div style={{...box(-12,-2,20,20),background:accent,transform:'rotate(45deg)'}}/>
    </div>
    <div style={{...box(x+ms(period)-138,top-59,276,48),...text(38,accent),
      opacity:progress,textAlign:'center'}}>{period.toFixed(1)} ms</div>
  </>;
}

function Rail({top, label, color=c.ivory,opacity=1}) {
  return <>
    <div style={{...box(x,top-51,span,48),...text(35,color),opacity}}>{label}</div>
    <div style={{...box(x,top,span,83),background:'#141617',borderRadius:radius.small,
      boxShadow:'inset 0 3px 7px #000b, 0 2px #fff1'}}/>
  </>;
}
function Block({top,axis,length,progress,label,color=c.amber,overrun=false}) {
  const total=axis.ms(length);
  const stop=axis.ms(axis.period);
  const shown=total*progress;
  return <div style={{...box(x+3,top+3,Math.max(0,shown-4),76),overflow:'hidden',
    borderRadius:radius.small,background:color,boxShadow:'inset 0 2px 1px #fff8, inset 0 -5px #26130e38,0 5px 7px #0003'}}>
    {overrun&&shown>stop&&<div style={{...box(stop-3,0,total-stop,76),background:stripes+','+c.coral,
      boxShadow:'inset 0 2px 1px #fff6, inset 0 -5px #3214163d'}}/>}
    <span style={{...box(21,16,total,48),...text(34,c.ink,type.heavy),whiteSpace:'nowrap',
      opacity:ease((progress-.72)/.28)}}>{label}</span>
  </div>;
}
function Bracket({left,top,length,color,label,amount}) {
  return <div style={{...box(left,top,length,18),border:'3px solid '+color,borderTop:0,
    transformOrigin:'left center',transform:`scaleX(${amount})`,opacity:amount}}>
    <div style={{...box(length/2-158,33,316,66),textAlign:'center',...text(36,color)}}>{label}</div>
  </div>;
}

export function Trace({scene, frame}) {
  const data=scene.diagram;
  const axis=scaleFor(data);
  const {ms,period}=axis;
  const [main,worker]=data.lanes;
  const action=key=>step(scene,key,frame);
  const move=scene.layout==='lanes';
  const scope=scene.layout==='scope';
  const diagnosis=scene.layout==='focus';
  const shifted=move?smooth((frame-at(scene,'move'))/motion.transfer):0;
  const late=diagnosis?action('late'):0;
  const change=scope?action('parse'):1;
  const deadline=diagnosis?action('deadline'):1;
  const color=c.amber;
  const end=ms(data.workMs);
  const header=scene.copy.label;
  const top=move?282:305;
  return <Instrument top={scope?576:move?525:466} height={move?705:scope?588:598}
      scale={scene.camera==='push'?.98+.02*ease(frame/24):1}>
    <Slug label={header} rate={data.rates[1]}/>
    <Rule axis={axis} top={186} height={move?377:230} progress={deadline} warning={late>.1}/>
    <Rail top={top} label={main}/>
    {move && <Rail top={top+174} label={worker}
      opacity={1-smooth(shifted/.18)+smooth((shifted-.96)/.04)}/>}
    {scope && <div style={{...box(x+action('scan')*span,189,4,216),
      background:c.amber,opacity:(1-change)*.8}}/>}
    <Block top={top+174*shifted} axis={axis} length={data.workMs} progress={change}
      label={data.task} overrun={!!late}/>
    {move && <Block top={top} axis={axis} length={data.uiMs} label="UI"
      progress={action('swipe')} color={c.mint}/>}
    <div style={{...box(x+end+16,top+174*shifted+21,span-end-14,52),...text(37,color),
      opacity:change}}>{data.workMs} ms</div>
    {!move && <Bracket left={x} top={414} length={end} color={c.amber}
      label={scope?scene.copy.result:data.task} amount={scope?action('mark'):1-late}/>}
    {diagnosis&&<Bracket left={x+ms(period)} top={414} length={end-ms(period)} color={c.coral}
      label={'+'+(data.workMs-period).toFixed(1)+' ms'} amount={late}/>}
    {move && <div style={{...box(x,607,span,54),...text(36,c.mint),opacity:action('record')}}>
      {scene.copy.result} · {scene.copy.detail}
    </div>}
  </Instrument>;
}

export function Ruler({scene,frame}) {
  const [low,high]=scene.diagram.rates;
  return <Instrument top={465} height={580}>
    <div style={{...box(x,40,span,48),...cap(28,c.paper)}}>{scene.copy.label}</div>
    {[low,high].map((hz,i)=>{
      const t=step(scene,i?'high':'low',frame,20);
      const color=i?c.amber:c.ivory;
      return <div key={hz} style={{...box(x,134+i*202,span,156)}}>
        <div style={{...box(0,0,span,80),...text(53,color),
          opacity:i?step(scene,'mark',frame):1}}>{hz} Hz</div>
        <div style={{...box(span-285,0,285,80),textAlign:'right',...text(53,color),opacity:t}}>
          {interval(hz).toFixed(1)} ms
        </div>
        <div style={{...box(0,83,span,67),background:'#151514',borderRadius:13,overflow:'hidden'}}>
          {Array.from({length:30},(_,j)=><div key={j} style={{...box(span*j/30,0,4,22),background:'#ffffff40'}}/>)}
          <div style={{...box(0,0,span*low/hz*t,67),background:color,borderRadius:13,
            boxShadow:'inset 0 -6px #311c0926'}}/>
        </div>
      </div>;
    })}
  </Instrument>;
}

export function Result({scene,frame}) {
  const data=scene.diagram;
  const axis=scaleFor(data);
  const t=step(scene,'onTime',frame);
  const comparison=step(scene,'compare',frame);
  return <Instrument top={399} height={692}>
    <Slug label={scene.copy.label} rate={data.rates[1]}/>
    <Rail top={259} label={data.lanes[0]+' · before'}/>
    <Rail top={412} label={data.lanes[0]+' · after'}/>
    <Rail top={554} label={data.lanes[1]+' · after'}/>
    <Block top={259} axis={axis} length={data.workMs} progress={comparison}
      label={data.task} overrun/>
    <Block top={412} axis={axis} length={data.uiMs} progress={t} label="UI" color={c.mint}/>
    <Block top={554} axis={axis} length={data.workMs} progress={t} label={data.task} color={c.amber}/>
    <svg style={{...box(x+axis.ms(data.uiMs)+21,425,54,54)}} viewBox="0 0 54 54">
      <path d="M7 28L21 41L48 11" fill="none" stroke={c.mint} strokeWidth="8" strokeLinecap="round"
        strokeLinejoin="round" pathLength="1" strokeDasharray="1" strokeDashoffset={1-step(scene,'mark',frame)}/>
    </svg>
    <Rule axis={axis} top={181} height={465}/>
    <div style={{...box(47,274,820,65),textAlign:'right',...text(42,c.coral),opacity:comparison}}>
      {data.workMs} ms
    </div>
    <div style={{...box(47,428,820,65),textAlign:'right',...text(42,c.mint),opacity:t}}>
      {data.uiMs} ms
    </div>
    <div style={{...box(47,568,820,65),textAlign:'right',...text(42,c.amber),opacity:t}}>
      {data.workMs} ms
    </div>
  </Instrument>;
}

export function Outcome({scene,frame,children}) {
  const solo=!scene.characters.length;
  const right=scene.characters[0]?.position==='right';
  const color=scene.layout==='focus'?c.coral:scene.layout==='replay'?c.mint:c.amber;
  const arrival=step(scene,scene.layout==='focus'?'late':scene.layout==='replay'?'onTime':'high',frame);
  return <div data-box="outcome" style={{...box(solo?100:right?88:421,1171,solo?880:579,190),opacity:arrival,
    textAlign:solo?'center':'left',
    transform:'translateY('+((1-arrival)*18)+'px)',...text(59,color,type.heavy),lineHeight:1.01}}>
    {children}
  </div>;
}

export function Evidence({scene,frame}) {
  const d=scene.diagram;
  return <>{[d.workMs,d.uiMs].map((amount,i)=>{
    const t=ease((frame-at(scene,i?'after':'before')+1)/18);
    const color=i?'#08604a':'#B93820';
    return <div data-box={'evidence-'+i} key={i} style={{...box(82+i*492,551+i*90,424,625),background:c.paper,
      borderRadius:23,boxShadow:shadow,opacity:t,transform:`translateY(${(1-t)*50}px) rotate(${i?4:-4}deg)`,
      padding:36,color:c.ink}}>
      <div style={cap(29,c.ink)}>{i?'After':'Before'} · {d.rates[1]} Hz</div>
      <div style={{...text(69,color,type.heavy),marginTop:55}}>{amount} ms</div>
      <div style={{...text(36,c.ink),margin:'12px 0 42px'}}>{d.lanes[0]}</div>
      <div style={{height:49,borderRadius:9,background:'#D5C4A8'}}>
        <div style={{background:color,width:(amount/d.workMs)*100+'%',height:'100%',borderRadius:9}}/>
      </div>
      <div style={{borderTop:'4px dashed #78674B66',margin:'42px 0 32px'}}/>
      <div style={{...text(46,color),opacity:step(scene,'mark',frame)}}>{i?'On time':'Late'}</div>
      <div style={{...text(28,c.ink),marginTop:34}}>{scene.copy.label}</div>
    </div>;
  })}</>;
}
