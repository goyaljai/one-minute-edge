import React from 'react';
import {box,c,step,text,ease} from './design.mjs';
import {Classifier,LedgerHero} from './Classifier';
import {Decoder,TokenHero} from './Decoder';
import {measureCounts} from './metrics.mjs';

export function SetPieces({scene,frame}) {
  const kind=scene.diagram.kind,model=kind==='decoder';
  const t=scene.camera==='push'?ease(frame/33):0;
  if(!kind)return null;
  return <>
    <div style={{...box(0,0,1080,1920),background:model?
      'radial-gradient(ellipse at 10% 14%,#294a73ad,#0f283892 56%,#14233432)':
      'radial-gradient(ellipse at 86% 35%,#396559ac,#1026248b 63%,#151a1855)'}}/>
    <svg width="1080" height="1920" style={{...box(-12*t,0,1080,1920),opacity:.42,filter:'blur(2px)'}}>
      {scene.set==='classroom'?<>
        <g transform="translate(-94 1550) rotate(9)">
          {[0,1,2].map(i=><g key={i} transform={'translate(0 '+i*79+')'}>
            <rect width={466-25*i} height="74" rx="12" fill={['#EAA84D','#276183','#b06248'][i]}/>
            <rect x="15" y="10" width={450-25*i} height="54" rx="7" fill="#fff0cc"/>
            <path d="M45 33H364" stroke="#A49981" strokeWidth="4"/>
          </g>)}
        </g>
        <path d="M1020 1520L1210 1275" stroke="#ebd09a" strokeWidth="32" strokeLinecap="round"/>
      </>:scene.set==='server'?Array.from({length:17},(_,i)=><g key={i}>
        <rect x="992" y={i*85} width="200" height="76" rx="7" fill="#151b21"/>
        <circle cx="1030" cy={i*85+35} r="6" fill={c.mint}/>
      </g>):scene.set==='street'?Array.from({length:9},(_,i)=>
        <rect key={i} x={i*132} y={1120+i%3*64} width="115" height="290" fill="#08191d"/>):
        <g transform="translate(820 1580) rotate(-22)">
          <rect width="490" height="325" rx="39" fill="#b78b50" stroke="#f2ad53" strokeWidth="4"/>
          {Array.from({length:8},(_,i)=><path key={i} d={'M31 '+(i*21+58)+'h380'} stroke="#513a25" strokeWidth="5"/>)}
        </g>}
    </svg>
  </>;
}

export function Teaser(props) {
  return props.scene.diagram.kind==='classifier'?<LedgerHero {...props}/>:<TokenHero {...props}/>;
}

function CaptionNote({scene,frame}){
  const {diagram:d,layout,characters}=scene;
  if(!characters.length)return null;
  const left=characters[0].position==='left'?407:79;
  const a=d.kind==='classifier'?measureCounts(d.baseline):null;
  const b=d.kind==='classifier'?measureCounts(d.trial):null;
  const messages=a?{
    sample:[d.positive+' · '+a.positives+' / '+a.total,'Class imbalance'],
    metrics:[a.alerts+' alerts',a.alerts?'Check both rates':'Denominator = 0'],
    triage:[b.tp+' correct · '+b.fp+' false',b.fn+' missed'],
    verdict:[a.fn+' → '+b.fn+' missed','Check the matrix'],
  }:{
    contexts:[d.token,'One token, two contexts'],tokens:[d.token,'A word or a word part'],
    attention:['Attention','Mix context into the token'],
    append:[d.continuations[0][0],'One possible choice'],experiment:['Change one clue','Compare the next token'],
  };
  const note=messages[layout];
  const arrival=step(scene,scene.events[2].action,frame);
  return note?<div data-box="aside" style={{...box(left,1164,588,185),opacity:arrival,
     transform:'translateY('+((1-arrival)*12)+'px)'}}>
    <div style={{...text(Math.min(61,Math.floor(935/note[0].length)),d.kind==='classifier'?c.mint:c.amber,1000)}}>{note[0]}</div>
    <div style={{...text(39,c.paper),marginTop:14}}>{note[1]}</div>
  </div>:null;
}

export function Lesson({scene,frame}) {
  const Panel=scene.diagram.kind==='classifier'?Classifier:Decoder;
  return <><Panel scene={scene} frame={frame}/><CaptionNote scene={scene} frame={frame}/></>;
}
