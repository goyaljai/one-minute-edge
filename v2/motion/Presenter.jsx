import React from 'react';
import {Img,staticFile} from 'remotion';
import {stage} from './presenter.mjs';
import {box,c,ease} from './design.mjs';

function Expression({actor,state}) {
  const {emphasis,index,clip}=state;
  const emotion=emphasis>.15?actor.emotion:'calm';
  const celebrate=clip==='celebrate';
  const shocked=emotion==='shocked';
  const sad=emotion==='sad'||emotion==='angry';
  const curve=emotion==='smug'?'M24 18 Q56 45 79 6':sad?'M22 30 Q50 3 78 30':
    celebrate?'M18 10 Q50 55 82 10':'M25 16 Q50 40 75 16';
  const breath=.6*Math.sin(index*Math.PI*2/72);
  return <svg viewBox="0 0 100 48" style={{...box('40%',(38.6-breath)+'%','20%','9%'),overflow:'visible'}}>
    {shocked?<ellipse cx="50" cy="24" rx={10+6*emphasis} ry={9+6*emphasis} fill="#041521" stroke="#8BF6F4" strokeWidth="5"/>:
      <path d={curve} fill="none" stroke="#92F8F5" strokeWidth="6" strokeLinecap="round"/>}
    {emotion==='sad'&&<path d="M-18 2Q-33 23 -19 26Q-5 28 -18 2" fill="#70dcff"/>}
    {emotion==='angry'&&<path d="M-43 -72L4 -54 M96 -54L143 -72" stroke="#FF905A" strokeWidth="10" strokeLinecap="round"/>}
  </svg>;
}

function Hands({actor,frame,state}){
  if(actor.action==='facepalm'){
    return <svg viewBox="0 0 320 320" style={{...box(0,0,'100%','100%'),
        opacity:state.emphasis,transform:'translateY('+(1-state.emphasis)*28+'%)'}}>
      <path d="M234 196Q254 184 230 150L177 112" fill="none" stroke="#254f67" strokeWidth="22" strokeLinecap="round"/>
      <g fill="#e7e0cd" stroke="#ac9771" strokeWidth="2" transform="translate(152 92) rotate(-30)">
        {[0,1,2,3].map(i=><rect key={i} x={i*11} y={-25+Math.abs(i-1)*4} width="11" height="42" rx="5"/>)}
        <rect y="0" width="46" height="34" rx="12"/><rect x="-8" y="0" width="13" height="28" rx="6"/>
      </g></svg>;
  }
  if(actor.action!=='type')return null;
  return <svg viewBox="0 0 320 320" style={box(0,0,'100%','100%')}>
    <path d="M43 279L72 224H248L277 279V291H43Z" fill="#593d28"/>
    <path d="M43 279L72 224H248L277 279Z" fill="#e6c990"/>
    {Array.from({length:24},(_,i)=><rect key={i} x={74+(i%8)*22} y={231+Math.floor(i/8)*14}
      width="18" height="10" rx="2" fill={Math.floor(frame/3)%24===i?c.amber:c.ink}/>)}
    {[-1,1].map(i=><g key={i} transform={'translate(160 0) scale('+i+' 1)'}>
      <path d="M118 245Q120 268 65 242" stroke="#d8d1be" strokeWidth="21" strokeLinecap="round" fill="none"/>
      <ellipse cx="58" cy={238+Math.sin(frame*.56)*6*i} rx="22" ry="15" fill="#f8f0d8" stroke="#b8a485" strokeWidth="3"/>
    </g>)}
  </svg>;
}

function Colleague({actor,state}) {
  const student=actor.id==='student';
  const shirt=student?'#B95136':'#277877';
  return <svg viewBox="0 0 320 320" style={box(0,0,'100%','100%')}>
    <path d="M88 280V226Q88 186 160 186T232 226V280" fill={shirt}/>
    <rect x="136" y="157" width="48" height="57" rx="20" fill="#BC7247"/>
    <rect x="84" y="38" width="152" height="149" rx="63" fill="#E9A568"/>
    <path d="M81 107Q51 5 152 22T237 113L210 80Q121 104 111 57L101 101Z" fill="#362621"/>
    {student&&<path d="M73 70Q78 -1 166 12Q233 15 240 70H271V82H73Z" fill={c.amber}/>}
    {[129,193].map(x=><g key={x}><circle cx={x} cy="119" r="8" fill={c.ink}/>{!student&&<circle cx={x} cy="119" r="26" fill="none" stroke={c.ink} strokeWidth="6"/>}</g>)}
    <path d="M139 155Q160 170 181 155" fill="none" stroke="#652c24" strokeWidth="6" strokeLinecap="round"/>
    <g transform={'rotate('+(-79*state.emphasis)+' 220 216)'}><path d="M214 214L259 256" stroke={shirt} strokeWidth="35" strokeLinecap="round"/>
    <circle cx="268" cy="263" r="18" fill="#E9A568"/></g></svg>;
}

export function Presenter({actor,scene,frame}) {
  const s=stage(scene,actor,frame);
  const {left,top,size,clip,index,arrival,flip}=s;
  const adjusted=actor.action==='run'?ease(frame/30):arrival;
  return <div style={{...box(left,top,size,size),opacity:arrival}}>
    <div style={{...box('10%','83%','80%','12%'),background:'radial-gradient(ellipse,#100b09ee,transparent 68%)'}}/>
    <div data-box="presenter" style={{...box(0,0,'100%','100%'),transformOrigin:'center 78%',
      transform:'translate('+((flip?1:-1)*(1-adjusted)*(actor.action==='run'?12:6))+'%,'+
        ((1-arrival)*5-s.jump/size*100-8*s.fall)+'%) scaleX('+(flip?-1:1)+') scale('+(1-.33*s.fall)+') rotate('+s.rotation+'deg)',
      filter:'drop-shadow(6px 9px 7px #0c080650)'}}>
      {actor.id==='bit'?<>
        <Img src={staticFile('bit/'+clip+'/'+String(index).padStart(3,'0')+'.webp')} style={box(0,0,'100%','100%')}/>
        <Expression actor={actor} state={s}/>
      </>:<Colleague actor={actor} state={s}/>}
      <Hands actor={actor} frame={frame} state={s}/>
    </div>
  </div>;
}
