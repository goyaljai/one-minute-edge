import React from 'react';
import {movePhase} from './moves.mjs';
import {StageProp} from './Story';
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
  const reduction=move&&!/\b(worker|background|executor|pool|io)\b/i.test(worker);
  const shifted=move?smooth((frame-at(scene,'move'))/motion.transfer):0;
  const late=diagnosis?action('late'):0;
  const change=scope?action('parse'):1;
  const deadline=diagnosis?action('deadline'):1;
  const color=c.amber;
  const end=ms(data.workMs);
  const header=scene.copy.label;
  const top=move?282:305;
  if(diagnosis&&data.presentation){
    const planned=data.presentation.target;
    const actual=data.presentation.before;
    const delta=(actual-planned)*period;
    return <Instrument top={440} height={620}>
      <Slug label={header} rate={data.rates[1]}/>
      <div style={{...box(x,116,span,64),...text(45,c.ivory)}}>Frame on display</div>
      {[[planned,'Expected',c.ivory,action('deadline')],[actual,'Actual',c.coral,late]].map(([n,label,tint,p],i)=>
        <div key={label} style={{...box(x,209+i*133,span,111),opacity:p}}>
          <div style={{...text(36,tint)}}>{label}</div>
          <div style={{...box(0,50,582,48),borderRadius:11,background:c.night}}>
            <div style={{...box(0,0,582*n/actual*p,48),borderRadius:11,background:tint}}/>
          </div>
          <div style={{...box(590,47,228,64),...text(43,tint),textAlign:'right'}}>{(n*period).toFixed(1)} ms</div>
        </div>)}
      <div style={{...box(x+582*planned/actual,243,4,205),borderLeft:'4px dashed '+c.amber,opacity:late}}/>
      <div style={{...box(x,499,span,73),...text(49,c.coral),opacity:action('mark')}}>{delta.toFixed(1)} ms late</div>
    </Instrument>;
  }
  if(reduction)return <Instrument top={428} height={644}>
    <Slug label={header} rate={data.rates[1]}/>
    <Rule axis={axis} top={186} height={377}/>
    <Rail top={top} label={main+' · Before · '+data.workMs+' ms'}/>
    <Block top={top} axis={axis} length={data.workMs} progress={1} label={data.task} overrun/>
    <Rail top={top+174} label={main+' · After · '+data.uiMs+' ms'} opacity={action('move')}/>
    <Block top={top+174} axis={axis} length={data.uiMs} progress={shifted} label="" color={c.mint}/>
    <div style={{...box(x,559,span,58),...text(39,c.mint),opacity:action('record')}}>
      {data.task} · {data.workMs} ms → {data.uiMs} ms
    </div>
  </Instrument>;
  return <Instrument top={scope?535:move?428:466} height={move?644:scope?588:598}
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
      label={(data.workMs-period).toFixed(1)+' ms left'} amount={late}/>}
    {move && <div style={{...box(x,559,span,56),...text(40,c.mint),opacity:action('record')}}>
      {[scene.copy.result,scene.copy.detail].filter(Boolean).join(' · ')}
    </div>}
  </Instrument>;
}

export function Ruler({scene,frame}) {
  const [low,high]=scene.diagram.rates;
  return <Instrument top={465} height={580}>
    <div style={{...box(x,40,span,48),...cap(28,c.paper)}}>{scene.copy.label}</div>
    {[low,high].map((hz,i)=>{
      const counting=scene.move?.preset==='count_up';
      const t=counting?movePhase(scene,frame):step(scene,i?'high':'low',frame,20);
      const color=i?c.amber:c.ivory;
      return <div key={hz} style={{...box(x,134+i*202,span,156)}}>
        <div style={{...box(0,0,span,80),...text(53,color),
          opacity:i&&!counting?step(scene,'mark',frame):1}}>{hz} Hz</div>
        <div style={{...box(span-285,0,285,80),textAlign:'right',...text(53,color),opacity:t}}>
          {(interval(hz)*(counting?t:1)).toFixed(1)} ms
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
  const t=step(scene,'compare',frame);
  const comparison=step(scene,'onTime',frame);
  const p=data.presentation;
  return <Instrument top={413} height={658}>
    <Slug label={scene.copy.label} rate={data.rates[1]}/>
    <div style={{...box(x,102,span,58),...text(38,c.muted)}}>{data.lanes[0]} · {data.workMs} ms → {data.uiMs} ms</div>
    {p&&<Presentation data={data} before={comparison} after={t} mark={step(scene,'mark',frame)}/>}
    {!p&&<><Rail top={266} label="Before"/><Rail top={466} label="After"/>
      <Block top={266} axis={axis} length={data.workMs} progress={comparison} label={data.task}/>
      <Block top={466} axis={axis} length={data.uiMs} progress={t} label="UI" color={c.mint}/></>}
  </Instrument>;
}

function Presentation({data,before,after,mark}) {
  // Explicit display events in this hypothetical trace, independent of CPU slices.
  const p=data.presentation, ms=n=>(n*interval(data.rates[1])).toFixed(1)+' ms';
  const track=596;
  const offset=n=>track*n/p.before;
  return <>
    <div style={{...box(x,185,span,55),...text(41,c.ivory)}}>Frame on display</div>
    {[[p.target,'Expected',c.ivory,1],[p.before,'Before',c.coral,before],[p.after,'After',c.mint,after]]
      .map(([n,label,color,progress],i)=><div key={i} style={{...box(x,257+118*i,span,110),opacity:progress}}>
        <div style={{...text(37,color)}}>{label}</div>
        <div style={{...box(0,51,track,46),borderRadius:12,background:'#171717',boxShadow:'inset 0 3px 8px #08070792'}}>
          <div style={{...box(0,0,offset(n)*progress,46),background:color,borderRadius:12,boxShadow:'inset 0 -4px #16110630'}}/>
        </div>
        <div style={{...box(track+20,37,195,68),...text(46,color),textAlign:'right'}}>{ms(n)}</div>
      </div>)}
    <div style={{...box(x+offset(p.target),291,4,330),borderLeft:'4px dashed '+c.amber,opacity:mark}}/>
  </>;
}

export function Outcome({scene,frame,children}) {
  const solo=!scene.characters.length;
  const right=scene.characters[0]?.position==='right';
  const color=scene.layout==='focus'?c.coral:scene.layout==='replay'?c.mint:c.amber;
  const arrival=step(scene,scene.layout==='focus'?'late':scene.layout==='replay'?'compare':
    scene.layout==='lanes'?'record':scene.layout==='receipts'?'mark':'high',frame);
  return <div data-box="outcome" style={{...box(solo?100:right?88:421,1171,solo?880:579,190),opacity:arrival,
    textAlign:solo?'center':'left',
    transform:'translateY('+((1-arrival)*18)+'px)',...text(59,color,type.heavy),lineHeight:1.01}}>
    {children}
  </div>;
}

export function Evidence({scene,frame,comparison}) {
  const d=scene.diagram;
  if(comparison){
    const t=step(scene,'after',frame,20);
    return <div data-box="compared-object" style={box(130,426,820,656)}>
      <StageProp slot={comparison} x={41} y={21} width={738} frame={frame} phase={t} angle={-6*(1-t)}/>
    </div>;
  }
  return <>{[d.workMs,d.uiMs].map((amount,i)=>{
    const t=ease((frame-at(scene,i?'after':'before')+1)/18);
    const color=i?'#08604a':'#B93820';
    const shown=d.presentation?.[i?'after':'before'];
    return <div data-box={'evidence-'+i} key={i} style={{...box(82+i*492,431+i*32,424,556),background:c.paper,
      borderRadius:23,boxShadow:shadow,opacity:t,transform:`translateY(${(1-t)*50}px) rotate(${i?4:-4}deg)`,
      padding:36,color:c.ink}}>
      <div style={cap(29,c.ink)}>{i?'After':'Before'} · {d.rates[1]} Hz</div>
      <div style={{...text(69,color,type.heavy),marginTop:26}}>{amount} ms</div>
      <div style={{...text(36,c.ink),margin:'10px 0 24px'}}>{d.lanes[0]}</div>
      <div style={{height:49,borderRadius:9,background:'#D5C4A8'}}>
        <div style={{background:color,width:(amount/d.workMs)*100+'%',height:'100%',borderRadius:9}}/>
      </div>
      <div style={{borderTop:'4px dashed #78674B66',margin:'30px 0 21px'}}/>
      <div style={{...text(36,color),opacity:step(scene,'mark',frame)}}>{shown?'Display · '+(shown*interval(d.rates[1])).toFixed(1)+' ms':d.lanes[0]}</div>
      <div style={{...text(28,c.ink),marginTop:32}}>{scene.copy.label}</div>
    </div>;
  })}</>;
}
