import React from 'react';
import {exampleChoice} from './metrics.mjs';
import {box,c,cap,ease,shadow,step,text} from './design.mjs';

const ink='#192642',sky='#96c8ff',sand='#fcd799';
const edge='0 8px #bf9d70,0 13px #573c30,0 20px 16px #110f1f66';
const lift=t=>({opacity:t,transform:'translateY('+((1-t)*28)+'px)'});
function Key({label,x,y,w=252,progress=1,hot=false,small=false}) {
  const size=Math.min(small?46:59,Math.floor(1.48*(w-18)/Math.max(1,label.length)));
  return <div data-check="token" style={{...box(x,y,w,small?100:132),borderRadius:24,
    background:hot?'linear-gradient(115deg,#ffdf92,#ffae54)':'linear-gradient(130deg,#fffdf6,#fae5c4)',
    boxShadow:'inset 0 4px #fff6,'+edge,display:'grid',placeItems:'center',...text(size,ink,1000),
    ...lift(progress)}}>{label}</div>;
}
function Slate({children,large=false,accent=sky}) {
  return <div data-box="slate" style={{...box(70,440,940,large?869:604),
    background:'linear-gradient(125deg,#32496c,#172a47 66%,#1c2c47)',borderRadius:44,
    boxShadow:'inset 2px 3px #6484a2, 0 8px #142033, 0 17px #0a1728,'+shadow}}>
    <div style={{...box(46,40,844,48),...cap(27,accent)}}>Illustration · decoder</div>
    {children}
  </div>;
}

// A visual symbol for a learned representation, not the vector of a live model.
function Vector({label,left,y,progress,blend=0}) {
  const hue=label.split('').reduce((n,k)=>n+k.charCodeAt(0),0);
  return <div style={{...box(left,y,395,94),borderRadius:19,background:'#102039',
    display:'flex',gap:8,padding:12,boxShadow:'inset 0 3px 6px #060e20',...lift(progress)}}>
    {Array.from({length:10},(_,i)=><div key={i} style={{flex:1,borderRadius:7,
      transform:'scaleY('+(.23+.75*Math.abs(Math.cos((i+hue)*.85+blend)))+')',
      background:i%3===0?sand:sky}}/>)}
  </div>;
}

function Contexts({d,go,final=false}) {
  const again=final?go('mark',15):0;
  return <Slate>{d.prefixes.map((p,i)=>{
    const enter=go(final?(i?'after':'before'):(i?'repeat':'place'));
    return <React.Fragment key={p}>
      <div style={{opacity:1-again}}>
      <Key x={36} y={121+i*212} w={260} label={p} progress={enter} hot={!final&&go('contrast')>.25}/>
      <Key x={313} y={121+i*212} w={235} label={d.token} progress={enter} hot={final}/>
      <span style={{...box(563,156+i*212,73,70),...text(57,sky),opacity:enter}}>→</span>
      <Key x={629} y={121+i*212} w={272} label={final?exampleChoice(d,i).token:'?'} progress={final?go('compare'):enter}/>
      </div>
      {final&&<div style={{opacity:again}}>
        <Key x={36} y={121+i*212} w={595} label={[p,d.token,exampleChoice(d,i).token].join(' ')} hot/>
        <span style={{...box(641,156+i*212,72,70),...text(51,sky)}}>→</span>
        <Key x={724} y={121+i*212} w={175} label="?"/>
      </div>}
    </React.Fragment>;
  })}<div style={{...box(53,524,834,60),...text(32,sky),opacity:go('mark')}}>
    {final?'New context → next prediction':'Same last token · different context'}
  </div></Slate>;
}
function Tokens({d,go}){
  const split=go('split',18);
  return <Slate>
    <div style={{...box(44,108,848,111),...text(63,c.ivory),textAlign:'center'}}>{d.prefixes[0]} {d.token}</div>
    <div style={{...box(465,205,5,70),background:sky,opacity:split}}/>
    {[d.prefixes[0],d.token].map((s,i)=><Key key={i} label={s} x={170+i*304+(i?60:-60)*split} y={278}
      progress={split} w={292} hot={i===1&&go('select')>.1}/>)}
    <div style={{...box(44,467,848,75),...text(45,sky),textAlign:'center',...lift(go('mark'))}}>2 tokens · example split</div>
  </Slate>;
}
function Embeddings({d,go}) {
  return <Slate large>
    {[d.prefixes[0],d.token].map((label,i)=><React.Fragment key={i}>
      <Key label={label} x={45} y={171+i*241} w={312} hot={i===1&&go('select')>.2}/>
      <div style={{...box(395,186+i*241,53,101),...text(69,sky),opacity:go('embed')}}>→</div>
      <Vector label={label} left={496} y={190+i*241} progress={go('embed',22)}/>
    </React.Fragment>)}
    <div style={{...box(42,659,850,136),textAlign:'center',...lift(go('mark'))}}>
      <div style={text(57,sand)}>Token → vector</div>
      <div style={{...text(32,c.ivory),marginTop:16}}>Illustrative dimensions</div>
    </div>
  </Slate>;
}
function Attention({d,go,variant}) {
  const mix=go('mix',22),mask=go('keys',13);
  return <Slate>
    <Key x={40} y={104} w={262} label={d.prefixes[0]}/>
    <Key x={339} y={104} w={262} label={d.token} hot/>
    <div style={{...box(639,104,260,132),borderRadius:24,border:'4px dashed '+sky,
      overflow:'hidden',display:'grid',placeItems:'center',...text(36,sky)}}>
      Later token
      <div style={{...box(0,0,'100%','100%'),display:'grid',placeItems:'center',
        transform:'translateX('+((1-mask)*101)+'%)',color:c.ivory,
        background:'repeating-linear-gradient(115deg,#222f45 0 12px,#30445d 12px 24px)'}}>Masked</div>
    </div>
    <svg style={box(0,0,940,588)} viewBox="0 0 940 588">
      {[171,470].map((x,i)=><g key={x}>
        <path d={'M'+x+' 257 C'+x+' 339 470 306 470 393'} stroke={i?sand:sky}
          strokeWidth={12} strokeLinecap="round" strokeDasharray="1" pathLength="1" strokeDashoffset={1-go('keys',19)} fill="none"/>
        <circle cx={x+(470-x)*mix} cy={257+136*mix} r={13} fill={i?sand:sky} opacity={go('keys')*(1-mix)}/>
      </g>)}
    </svg>
    {variant==='mixing'&&[40,339].map((x,i)=><div key={x} style={{
      ...box(x,244,262,44),textAlign:'center',...text(28,i?sand:sky),opacity:go('keys')}}>Key · Value</div>)}
    <Vector label={d.token} left={271} y={380} progress={mix} blend={mix}/>
    <div style={{...box(41,504,858,62),...text(41,sand),textAlign:'center',...lift(go('mark'))}}>
      {variant==='mixing'?'Weighted values → context':d.token+' + context'}
    </div>
  </Slate>;
}
function Distribution({d,go}) {
  return <Slate large>
    {d.prefixes.map((keyword,i)=><div key={keyword} style={{...box(48,102+332*i,845,316),
      ...lift(go(i?'contrast':'input'))}}>
      <div style={text(47,c.ivory)}>{keyword} <span style={{color:sand}}>{d.token}</span> →</div>
      {[...d.continuations[i],'All others'].map((label,j)=>{
        const percent=d.weights[i][j],t=go(i?'contrast':'options',16);
        const selected=exampleChoice(d,i).index===j;
        return <div key={j} style={{...box(0,79+j*73,845,69),opacity:t}}>
          <div data-check="candidate" style={{...box(0,0,248,65),whiteSpace:'nowrap',
            ...text(Math.min(40,Math.floor(315/label.trim().length)),selected?sand:c.ivory)}}>{label.trim()}</div>
          <div style={{...box(259,5,442,39),background:'#0c1b34',borderRadius:12,overflow:'hidden'}}>
            <div style={{height:39,background:selected?sand:sky,width:percent*t+'%'}}/>
          </div>
          <div style={{...box(704,0,133,60),textAlign:'right',...text(42,selected?sand:c.ivory)}}>{percent}%</div>
        </div>;
      })}
    </div>)}
    <div style={{...box(46,770,850,69),...text(33,sky),opacity:go('mark')}}>Example probabilities · no live model data</div>
  </Slate>;
}
function Append({d,go}) {
  const p=go('add',18),token=exampleChoice(d,0).token;
  return <Slate>
    <Key x={58} y={126} w={249} label={d.prefixes[0]}/><Key x={329} y={126} w={247} label={d.token}/>
    <Key x={604-280*(1-p)} y={126+223*(1-p)} w={270} label={token} hot progress={go('select')}/>
    <div style={{...box(46,458,852,90),...text(44,sky),textAlign:'center',...lift(go('repeat'))}}>New context → next token</div>
  </Slate>;
}
const panels={contexts:Contexts,tokens:Tokens,embedding:Embeddings,attention:Attention,mixing:Attention,
  predict:Distribution,append:Append,experiment:Contexts};
export function Decoder({scene,frame}) {
  const Component=panels[scene.layout];
  return <Component d={scene.diagram} variant={scene.layout} final={scene.layout==='experiment'} go={(id,span)=>step(scene,id,frame,span)}/>;
}
