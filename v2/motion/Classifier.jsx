import React from 'react';
import {box,c,cap,ease,shadow,step,text} from './design.mjs';
import {cases,measureCounts} from './metrics.mjs';

const rust='#ad3825',teal='#036351';
const paper='linear-gradient(128deg,#fffdf1,#f8e7c9)';
const tile={borderRadius:32,boxShadow:'inset 0 3px #ffffff9a,0 8px #b59872,0 13px #63503d,'+shadow,
  background:paper,color:c.ink};
const fmt=(value,color)=>({...text(value,color,1000),fontVariantNumeric:'tabular-nums'});
const opt=t=>({transform:'translateY('+(1-t)*24+'px)',opacity:t});

function DotGrid({data,sort,rare,selected,mark=0}) {
  return <div style={{...box(18,14,540,540),background:'#132e30',borderRadius:31,
    boxShadow:'inset 2px 5px 14px #051a1d,0 4px #9bbaa4'}}>
    {cases(data).map(({row,col,positive,alert},i)=>{
      const t=ease((sort-i*.005)/.48);
      const isRare=positive&&rare>.25;
      const active=selected&&alert;
      return <div key={i} style={{...box(24+col*50,24+row*50,42,42),
        borderRadius:9,background:active?c.amber:isRare?c.coral:'#98e0c9',
        boxShadow:'0 5px '+(active?'#895216':isRare?'#8d331f':'#357267')+',inset 0 3px #ffffff5e',
        opacity:t,transform:'perspective(530px) rotateX('+((1-t)*80)+'deg) scale('+(isRare?1+.12*mark:1)+')'}}>
        {isRare&&<div style={{...text(32,c.ink,1000),lineHeight:'40px',textAlign:'center'}}>!</div>}
      </div>;
    })}
  </div>;
}

export function Payment({style,red=false,flip=0}) {
  return <div style={{...box(0,0,615,381),borderRadius:48,overflow:'hidden',
      background:red?'linear-gradient(128deg,#f48946,#b43120)':'linear-gradient(124deg,#59b39e,#146660 55%,#163234)',
      boxShadow:'inset 0 4px #fff5,inset 0 -3px #0002,0 8px '+(red?'#6f2314':'#10463f')+','+shadow,
      transform:'perspective(1100px) rotateY('+flip+'deg)',...style}}>
    <svg width="615" height="381" viewBox="0 0 615 381">
      {Array.from({length:19},(_,i)=><ellipse key={i} stroke="#fcdfb054" strokeWidth="2" fill="none"
        cx="490" cy="10" rx={85+i*17} ry={168+i*11} transform="rotate(-25 490 10)"/>)}
      <rect x="60" y="96" width="116" height="86" rx="18" fill="#ffd897" stroke="#926739" strokeWidth="3"/>
      <path d="M61 125H176M61 153H176M94 96V182M142 96V182" stroke="#ac7736" strokeWidth="3"/>
      <rect x="92" y="116" width="50" height="44" rx="9" stroke="#976827" strokeWidth="3" fill="#ffd279"/>
      {Array.from({length:16},(_,i)=><circle key={i} cx={69+i*27+Math.floor(i/4)*20} cy="257" r="8" fill="#fff5cb"/>)}
      <path d="M64 313H218M248 313H306" stroke="#ffefc2" strokeWidth="14" strokeLinecap="round"/>
    </svg>
  </div>;
}

export function LedgerHero({frame,scene}){
  const t=step(scene,'reveal',frame,17),intro=ease(frame/24);
  return <div data-box="teaser" style={{...box(119,698,841,710)}}>
    {[-1,1].map((side,i)=><Payment key={side} style={{left:90+side*(37+26*t),top:57+120*i+48*t,
      transform:'perspective(1200px) rotateX(17deg) rotateZ('+(side*(10+5*t))+'deg)'}}/>)}
    <Payment red style={{left:93,top:97+64*t,transform:'perspective(1100px) rotateX(8deg) rotateZ('+(-7+10*t)+'deg) translateY('+((1-intro)*64)+'px)'}}/>
    <div style={{...box(535,249,216,216),borderRadius:150,boxShadow:'0 10px #b6aa86,0 26px 16px #240d0870,inset 0 0 0 12px #fff3',
      background:c.ivory,transform:'rotate(-9deg) scale('+(.88+.12*t)+')'}}>
      <svg viewBox="0 0 210 210"><path d="M50 107L87 142L157 69" fill="none" stroke={teal}
        strokeWidth="22" strokeLinecap="round" strokeLinejoin="round" pathLength="1" strokeDasharray="1" strokeDashoffset={t}/>
        <g opacity={t} fill={rust}><rect x="94" y="37" width="22" height="91" rx="11"/><circle cx="105" cy="161" r="14"/></g></svg>
    </div>
  </div>;
}

function Batch({diagram,d,go}) {
  return <div data-box="batch" style={{...box(76,435,928,581),...tile}}>
    <DotGrid data={d} sort={go('sort',36)} rare={go('rare')} mark={go('mark')}/>
    <div style={{...box(607,56,293,480)}}>
      <div style={cap(27,c.ink)}>{d.total} {diagram.item}</div>
      {[[d.tn+d.fp,diagram.negative,teal,'count'],[d.positives,diagram.positive,rust,'rare']].map(([n,label,color,key],i)=>
        <div key={key} style={{marginTop:39,...opt(go(key))}}>
          <div style={fmt(85,color)}>{n}</div><div style={text(41,c.ink)}>{label}</div>
        </div>)}
    </div>
  </div>;
}

function Scanner({diagram,d,go}) {
  const scan=go('pass',36),miss=go('miss');
  return <div data-box="scanner" style={{...box(80,467,920,810)}}>
    <div style={{...box(0,0,920,162),borderRadius:38,background:'linear-gradient(#617775,#233f42 60%,#112628)',
        boxShadow:'inset 0 3px #9aa69e,0 8px #141c20,'+shadow}}>
      <div style={{...box(58,37,795,73),...text(48,c.mint),textAlign:'center'}}>
        {Math.round(scan*d.total)} / {d.total} · {d.alerts} alerts
      </div>
      <div style={{...box(58,112,804,32),background:'#070e11',borderRadius:20}}/>
    </div>
    <div style={{...box(123,132,670,610),background:paper,borderRadius:'0 0 16px 16px',boxShadow:shadow,
      clipPath:'inset(0 0 '+((1-scan)*100)+'% 0)'}}>
      <div style={{...cap(29,c.ink),textAlign:'center',paddingTop:51}}>Detector · A</div>
      <div style={{...fmt(94,teal),textAlign:'center',marginTop:25}}>{d.accuracy}</div>
      <div style={{...text(39,c.ink),textAlign:'center'}}>Accuracy</div>
      <div style={{margin:'46px 52px 0',borderTop:'4px dashed #a29580',paddingTop:38,textAlign:'center',...opt(miss)}}>
        <div style={fmt(61,rust)}>{d.fn} / {d.positives}</div>
        <div style={text(38,rust)}>{diagram.positive} · missed</div>
      </div>
      <div style={{...box(68,538,534,34),background:'repeating-linear-gradient(90deg,#302519 0px 3px,transparent 3px 8px,#302519 8px 15px,transparent 15px 18px)',...opt(go('mark'))}}/>
    </div>
  </div>;
}

function Matrix({diagram,d,go}) {
  return <div data-box="matrix" style={{...box(75,453,930,848),...tile}}>
    <div style={{...box(60,48,811,80),...fmt(60,c.ink)}}>Confusion matrix</div>
    <div style={{...box(336,163,540,50),...cap(26,teal),textAlign:'center'}}>Predicted</div>
    <div style={{...box(51,231,250,50),...cap(26,teal)}}>Actual ↓</div>
    {[diagram.negative,diagram.positive].map((name,i)=><React.Fragment key={name}>
      <div style={{...box(319+i*284,226,272,52),textAlign:'center',...text(39,c.ink)}}>{name}</div>
      <div style={{...box(48,358+i*192,260,65),...text(41,c.ink)}}>{name}</div>
    </React.Fragment>)}
    {[[d.tn,'TN'],[d.fp,'FP'],[d.fn,'FN'],[d.tp,'TP']].map(([n,label],i)=>{
      const moment=go(i===2?'missed':'correct');
      return <div key={label} style={{...box(320+i%2*284,293+Math.floor(i/2)*192,265,173),
        borderRadius:23,textAlign:'center',background:i===2&&moment>.2?'#ffc5a7':'#e5d8bf',
        boxShadow:'inset 1px 4px #6c4b3f2a',padding:16}}>
        <div style={text(29,c.ink)}>{label}</div>
        <div style={{...fmt(85,i===2?rust:teal),...opt(moment)}}>{n}</div>
      </div>;
    })}
    <div style={{...box(48,711,831,85),...fmt(46,rust),textAlign:'center',...opt(go('total'))}}>
      {d.fn} missed · {d.accuracy} accuracy
    </div>
  </div>;
}

function Fractions({d,go,scene}) {
  const compare=scene.layout==='ratios';
  return <div data-box="fractions" style={box(73,compare?503:447,934,compare?753:589)}>
    {[[d.positives,d.recall,'Recall','actual positives'],[d.alerts,d.precision,'Precision','alerts']].map(([den,rate,name,what],i)=>
      <div key={name} style={{...box(0,i*(compare?385:294),934,compare?340:263),...tile,
        ...opt(go('base',12)),padding:42}}>
        <div style={text(49,c.ink)}>{name}</div>
        <div style={{...text(39,c.ink),marginTop:25,...opt(go(name.toLowerCase(),14))}}>{d.tp} / {den} {what}</div>
        <div style={{...box(497,68,401,98),...fmt(den?80:65,den?teal:rust),textAlign:'right',...opt(go(name.toLowerCase(),14))}}>{rate}</div>
        {den>0&&<div style={{...box(44,compare?247:203,839,24),borderRadius:15,background:'#dbc9ad',overflow:'hidden'}}>
          <div style={{width:(den?100*d.tp/den*go('mark',15):0)+'%',height:'100%',background:teal}}/>
        </div>}
        {compare&&<div style={{...box(44,281,839,50),...text(29,c.ink)}}>{name==='Recall'?'Caught / actual':'Correct / flagged'}</div>}
      </div>)}
  </div>;
}

function Triage({d,diagram,go}) {
  return <div data-box="alarms" style={{...box(77,459,926,579),...tile,padding:47}}>
    <div style={cap(31,c.ink)}>Detector B · same {d.total}</div>
    <div style={{...fmt(75,c.ink),marginTop:31,...opt(go('test'))}}>{d.alerts} alerts</div>
    <div style={{display:'flex',gap:12,marginTop:39}}>
      {Array.from({length:d.alerts<=10?d.alerts:2},(_,i)=>{
        if(d.alerts>10)return <div key={i} style={{flex:1,height:126,borderRadius:23,background:i?rust:teal,
          textAlign:'center',...fmt(63,c.ivory),lineHeight:'126px',...opt(go(i?'cost':'hit'))}}>{i?d.fp:d.tp}</div>;
        const hit=i<d.tp, t=go(hit?'hit':'cost');
        return <div key={i} style={{flex:1,height:126,borderRadius:23,background:hit?teal:rust,
          color:c.ivory,boxShadow:'0 7px #362b26',textAlign:'center',...fmt(63,c.ivory),lineHeight:'126px',...opt(t)}}>
          {hit?'✓':'!'}</div>;
      })}
    </div>
    <div style={{...box(47,440,830,78),display:'flex',justifyContent:'space-between'}}>
      <div style={{...text(43,teal),opacity:go('hit')}}>{d.tp} {diagram.positive}</div>
      <div style={{...text(43,rust),opacity:go('cost')}}>{d.fp} {diagram.negative}</div>
    </div>
  </div>;
}

function Verdict({d,trial,go}) {
  return <div data-box="verdict" style={{...box(69,443,942,594),borderRadius:39,
    background:'linear-gradient(110deg,#2b4846,#152326)',boxShadow:'inset 0 4px #56817b,0 8px #122223,'+shadow}}>
    <div style={{...box(46,43,850,70),...cap(27,c.paper)}}>Same {d.total} · missed positives</div>
    {[d,trial].map((row,i)=><div key={i} style={{...box(45,132+i*206,845,185),...opt(go(i?'after':'before'))}}>
      <div style={{...text(42,c.ivory)}}>Detector {i?'B':'A'}</div>
      <div style={{...box(0,75,660,67),background:'#0e1f20',borderRadius:14,overflow:'hidden'}}>
        <div style={{height:'100%',width:(100*row.fn/row.positives)+'%',background:i?c.mint:c.coral}}/>
      </div>
      <div style={{...box(692,66,164,82),...fmt(57,i?c.mint:c.coral)}}>{row.fn}/{row.positives}</div>
    </div>)}
    <div style={{...box(47,523,835,68),...text(32,c.amber),opacity:go('mark')}}>FN = false negatives</div>
  </div>;
}

const panels={sample:Batch,scan:Scanner,matrix:Matrix,metrics:Fractions,triage:Triage,ratios:Fractions,verdict:Verdict};
export function Classifier({scene,frame}) {
  const {diagram,layout}=scene;
  const trial=measureCounts(diagram.trial),base=measureCounts(diagram.baseline);
  const d=['triage','ratios'].includes(layout)?trial:base;
  const Panel=panels[layout];
  return <Panel d={d} trial={trial} diagram={diagram} scene={scene} go={(id,span)=>step(scene,id,frame,span)}/>;
}
