import React from 'react';
import {box,c,step,text,ease} from './design.mjs';
import {Classifier} from './Classifier';
import {Decoder} from './Decoder';
import {measureCounts,exampleChoice} from './metrics.mjs';

function CaptionNote({scene,frame}){
  const {diagram:d,layout,characters}=scene;
  if(!characters.length)return null;
  const left=characters[0].position==='left'?407:79;
  const classifier=d.kind==='classifier'||d.kind==='classifier_single';
  const a=classifier?measureCounts(d.kind==='classifier_single'?d.counts:d.baseline):null;
  const b=d.kind==='classifier'?measureCounts(d.trial):null;
  const messages=a?{
    sample:[d.positive+' · '+a.positives+' / '+a.total,'Class imbalance'],
    metrics:[a.alerts+' alerts',a.alerts?'Check both rates':'Denominator = 0'],
    triage:b?[b.tp+' correct · '+b.fp+' false',b.fn+' missed']:null,
    verdict:b?[a.fn+' → '+b.fn+' missed','Check the matrix']:null,
  }:{
    contexts:[d.token,scene.copy.detail||'One token, two contexts'],tokens:[d.token,'A word or a word part'],
    attention:['Attention','Mix context into the token'],
    mixing:['Query · Key · Value','Combine visible values'],
    append:[exampleChoice(d,0).token,'One possible choice'],experiment:['Change one clue','Compare the next token'],
  };
  const note=messages[layout];
  const arrival=step(scene,scene.events[2].action,frame);
  return note?<div data-box="aside" style={{...box(left,1164,588,185),opacity:arrival,
     transform:'translateY('+((1-arrival)*12)+'px)'}}>
    <div style={{...text(Math.min(61,Math.floor(935/note[0].length)),classifier?c.mint:c.amber,1000)}}>{note[0]}</div>
    <div style={{...text(39,c.paper),marginTop:14}}>{note[1]}</div>
  </div>:null;
}

export function Lesson({scene,frame}) {
  const Panel=['classifier','classifier_single'].includes(scene.diagram.kind)?Classifier:Decoder;
  return <><Panel scene={scene} frame={frame}/><CaptionNote scene={scene} frame={frame}/></>;
}
