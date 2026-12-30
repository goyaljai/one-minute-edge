import React from 'react';
import {Img, staticFile, interpolate, useCurrentFrame} from 'remotion';

const objects={
  hangar:'quad', airfield:'quad', operations:'phone', analysis:'chip',
  interview:'folder', terrace:'folder', archive:'book', workbench:'chip',
  observatory:'book', lab:'chip', workspace:'phone', reading:'book',
};

export function posterObjectForBackdrop(backdrop){
  return objects[backdrop];
}

function QuadEvidence({clue,frame}){
  const cue=Number.isInteger(clue?.cue)?clue.cue:45;
  const reveal=interpolate(frame,[cue,cue+14],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const settle=interpolate(frame,[0,18],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const rotors=[[147,208],[620,208],[147,557],[620,557]];
  const label={position:'absolute',left:555,width:390,boxSizing:'border-box',padding:'13px 22px',
    borderRadius:18,fontFamily:'Nunito, Arial, sans-serif',fontWeight:900,fontSize:45,
    lineHeight:1.08,textAlign:'center',color:'#173D35',background:'#FFFDF7',
    boxShadow:'0 12px 25px #06141f99',border:'2px solid #a6d0c7'};
  return <>
    <div style={{...label,top:722}}>{clue?.before||'Propellers ↻'}</div>
    <div style={{position:'absolute',left:425,top:785,width:630,height:630,
      transform:`translateY(${(1-settle)*15}px) rotate(${-12*reveal}deg)`,
      filter:'drop-shadow(0 24px 17px #07131c99)',pointerEvents:'none'}}>
      <Img src={staticFile('quad-industrial-top.webp')} style={{width:'100%',height:'100%'}}/>
      <svg viewBox="0 0 768 768" style={{position:'absolute',inset:0,width:'100%',height:'100%',overflow:'visible'}}>
        <defs><marker id="quad-rotor-arrow" viewBox="0 0 12 9" markerWidth="22" markerHeight="17"
          refX="11" refY="4.5" orient="auto" markerUnits="userSpaceOnUse">
          <path d="M0 0 L12 4.5 L0 9 Z" fill="#F5A77E"/>
        </marker></defs>
        {rotors.map(([x,y],i)=><path key={i}
          d={`M ${x} ${y-66} A 66 66 0 1 1 ${x-66} ${y}`}
          fill="none" stroke="#071F27" strokeWidth="22" strokeLinecap="round"/>)}
        {rotors.map(([x,y],i)=><path key={'arrow-'+i}
          d={`M ${x} ${y-66} A 66 66 0 1 1 ${x-66} ${y}`}
          fill="none" stroke="#F5A77E" strokeWidth="10" strokeLinecap="round"
          markerEnd="url(#quad-rotor-arrow)"/>)}
      </svg>
    </div>
    <svg viewBox="0 0 768 768" style={{position:'absolute',left:425,top:785,width:630,height:630,
      overflow:'visible',opacity:reveal,pointerEvents:'none'}}>
      <defs><marker id="quad-frame-arrow" viewBox="0 0 12 9" markerWidth="23" markerHeight="18"
        refX="11" refY="4.5" orient="auto" markerUnits="userSpaceOnUse">
        <path d="M0 0 L12 4.5 L0 9 Z" fill="#A8D2CA"/>
      </marker></defs>
      <path d="M 580 384 A 196 196 0 1 0 384 580" fill="none" stroke="#071F27"
        strokeWidth="21" strokeLinecap="round"/>
      <path d="M 580 384 A 196 196 0 1 0 384 580" fill="none" stroke="#A8D2CA"
        strokeWidth="10" strokeLinecap="round" markerEnd="url(#quad-frame-arrow)"/>
    </svg>
    <div style={{...label,top:1435,background:'#F5A77E',borderColor:'#ffd0b3',
      opacity:reveal,transform:`translateY(${(1-reveal)*13}px)`}}>{clue?.after||'Drone ↺'}</div>
  </>;
}

// A phone comparison belongs to the objects in the shot. Floating tags make
// the evidence hard to read at Reel size and leave the phone itself blank.
function PhoneEvidence({clue,frame,sourceOnly=false}){
  const split=(value)=>{
    const parts=value.split('·');
    return parts.length>1?{label:parts[0].trim(),value:parts.slice(1).join('·').trim()}:
      {label:'',value};
  };
  const source=split(clue.before);
  const answer=split(clue.after);
  const reveal=interpolate(frame,[clue.cue,clue.cue+12],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const mismatch=interpolate(frame,[clue.cue+11,clue.cue+19],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const focus=interpolate(frame,[clue.cue+11,clue.cue+19,clue.cue+34],[1,1.07,1.025],
    {extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const settle=interpolate(frame,[0,18],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const note={fontFamily:'Nunito, Arial, sans-serif',fontWeight:900,letterSpacing:'.08em',fontSize:26};
  return <div style={{position:'absolute',left:42,top:750,width:996,height:680,pointerEvents:'none'}}>
    <div style={{position:'absolute',left:45,top:83,width:565,height:448,boxSizing:'border-box',
      padding:'38px 42px',borderRadius:20,background:'#FFF8EC',color:'#173D35',
      border:'3px solid #E8DCCA',boxShadow:'0 28px 42px #06152188, inset 0 4px 0 #fff',
      transform:`perspective(1000px) rotateY(7deg) rotate(-5deg) translateY(${(1-settle)*18}px)`}}>
      <div style={{...note,color:'#53786D'}}>REFERENCE</div>
      <div style={{height:3,width:440,margin:'26px 0 32px',background:'#CFDDCF'}}/>
      {source.label&&<div style={{fontSize:37,fontWeight:800,color:'#53786D',lineHeight:1.1}}>{source.label}</div>}
      <div style={{fontSize:source.value.length>15?62:86,fontWeight:900,lineHeight:1.02,
        letterSpacing:'-.05em',overflowWrap:'anywhere'}}>{source.value}</div>
      <div style={{width:362,height:11,borderRadius:8,marginTop:30,background:'#DAE4D9'}}/>
      <div style={{width:278,height:11,borderRadius:8,marginTop:17,background:'#E3E8DD'}}/>
    </div>
    {!sourceOnly&&<div style={{position:'absolute',left:560,top:14,width:390,height:594,boxSizing:'border-box',
      borderRadius:58,padding:19,background:'linear-gradient(145deg,#6E97A3,#142D3D 20%,#071A2D 82%,#547984)',
      border:'3px solid #8BA6AB',boxShadow:'-24px 34px 46px #04121c9c, inset 0 0 0 3px #BDD3D0',
      transform:`perspective(1000px) rotateY(-10deg) rotate(5deg) translateY(${(1-settle)*-14}px) scale(${focus})`}}>
      <div style={{height:'100%',borderRadius:41,boxSizing:'border-box',padding:'61px 23px 30px',
        background:'linear-gradient(160deg,#152F3A,#071B2A)',color:'#FFFDF7',overflow:'hidden'}}>
        <div style={{width:76,height:8,borderRadius:10,background:'#5F7980',position:'absolute',top:36,left:157}}/>
        <div style={{...note,fontSize:25,color:'#A8D2CA'}}>ON SCREEN</div>
        <div style={{height:4,width:276,background:'#345965',margin:'22px 0 30px'}}/>
        <div style={{position:'relative',background:'#193F49',border:'3px solid '+(mismatch>.5?'#F5A77E':'#4E8587'),borderRadius:'27px 27px 7px 27px',
          padding:'28px 22px',minHeight:228,boxSizing:'border-box',boxShadow:'0 16px 28px #03131C77'}}>
          <div style={{position:'absolute',inset:'28px 22px',fontSize:(clue.pending?.length??0)>24?40:48,fontWeight:800,
            lineHeight:1.12,overflowWrap:'anywhere',color:'#A8D2CA',opacity:1-reveal}}>{clue.pending??'What appears here?'}</div>
          {answer.label&&<div style={{fontSize:30,fontWeight:800,color:'#A8D2CA',opacity:reveal}}>{answer.label}</div>}
          <div style={{fontSize:answer.value.length>15?56:78,fontWeight:900,lineHeight:1.05,
            letterSpacing:'-.045em',overflowWrap:'anywhere',color:'#FFC09A',
            opacity:reveal,transform:`translateY(${(1-reveal)*13}px)`}}>{answer.value}</div>
        </div>
        <div style={{fontSize:40,fontWeight:900,letterSpacing:'.035em',color:'#FFC09A',
          marginTop:18,opacity:mismatch,transform:`translateY(${(1-mismatch)*10}px)`}}>MISMATCH</div>
      </div>
    </div>}
    {!sourceOnly&&<div style={{position:'absolute',left:506,top:298,width:126,height:126,borderRadius:'50%',
      display:'grid',placeItems:'center',background:'#173D35',border:'4px solid #F5A77E',
      color:'#F5A77E',fontSize:112,fontWeight:900,lineHeight:1,boxShadow:'0 12px 30px #06152199',
      opacity:mismatch,transform:`scale(${.75+.25*mismatch})`}}>≠</div>}
  </div>;
}

export function PosterArtifact({backdrop,object:requestedObject,clue,holdFrame,sourceOnly=false,premium=false}){
  const object=requestedObject||posterObjectForBackdrop(backdrop);
  const currentFrame=useCurrentFrame();
  const frame=Number.isInteger(holdFrame)?holdFrame:currentFrame;
  if(!object)return null;
  if(object==='phone'&&clue?.kind==='contrast')return <PhoneEvidence clue={clue} frame={frame} sourceOnly={sourceOnly}/>;
  if(object==='quad'&&premium)return <QuadEvidence clue={clue} frame={frame}/>;
  const arrival=interpolate(frame,[0,24],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const turn=object==='quad'?frame*.28:2.5*Math.sin(frame*.045);
  const flying=object==='quad';
  const shot=object==='phone'?{left:480,top:900,size:680}:
    flying?{left:460,top:760,size:570}:
    object==='folder'?{left:600,top:1030,size:420}:
    {left:550,top:930,size:520};
  const style={position:'absolute',left:shot.left,top:shot.top,width:shot.size,height:shot.size,
    transform:`translateY(${12*(1-arrival)+5*Math.sin(frame*.06)}px) rotate(${-4+2*arrival+turn}deg) scale(${.97+.03*arrival})`,
    filter:'drop-shadow(0 24px 15px #07131c77)',pointerEvents:'none'};
  const reveal=clue?interpolate(frame,[clue.cue,clue.cue+9],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'}):0;
  const tag=(copy,active)=>({width:object==='phone'?470:360,boxSizing:'border-box',
    padding:'14px 22px',borderRadius:18,
    fontFamily:'Nunito, Arial, sans-serif',fontWeight:900,
    fontSize:Math.min(object==='phone'?45:40,Math.floor(((object==='phone'?470:360)-44)/(.57*Math.max(1,copy.length)))),
    lineHeight:1.04,letterSpacing:'-.02em',textAlign:'center',whiteSpace:'nowrap',
    color:active?'#602b20':'#173D35',background:active?'#F5A77E':'#FFFDF7',
    border:'2px solid '+(active?'#ffd0b3':'#a6d0c7'),boxShadow:'0 10px 22px #06141f77, inset 0 2px 0 #ffffffaa'});
  if(object!=='folder')return <>
    <div style={{position:'absolute',left:shot.left+shot.size*.25,top:shot.top+shot.size*.9,width:shot.size*.58,height:flying?28:18,
      borderRadius:'50%',background:'#07131c88',filter:flying?'blur(15px)':'blur(8px)',pointerEvents:'none'}}/>
    <div style={style}>
      <Img src={staticFile(object+'.png')} style={{position:'absolute',left:0,top:0,width:'100%',height:'100%',objectFit:'contain'}}/>
    </div>
    {clue&&<div style={{position:'absolute',left:shot.left+shot.size*(object==='phone'?.09:.16),
      top:flying?shot.top+shot.size*.26:shot.top-160,
      transform:'perspective(640px) rotateY(-9deg) rotate(-3deg)',pointerEvents:'none'}}>
      <div style={tag(clue.before,false)}>{clue.before}</div>
      <div style={{...tag(clue.after,true),marginTop:18,opacity:frame>=clue.cue?1:0,
        transform:`translateY(${16*(1-reveal)}px) scale(${.94+.06*reveal})`}}>{clue.after}</div>
    </div>}
  </>;
  const sheet=interpolate(frame,[4,25],[38,0],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  return <div style={style}>
    <div style={{position:'absolute',left:8,top:114,width:350,height:248,borderRadius:21,
      background:'linear-gradient(135deg,#c58c61,#784f43)',boxShadow:'inset 0 3px 0 #f4bd8a'}}/>
    <div style={{position:'absolute',left:46,top:49+sheet,width:277,height:270,borderRadius:11,
      background:'#f6f0e6',boxShadow:'0 7px 16px #312a2555, inset 0 0 0 4px #e4d8c7'}}>
      <div style={{position:'absolute',left:31,top:38,width:81,height:11,borderRadius:8,background:'#c4d0c9'}}/>
      <div style={{position:'absolute',left:31,top:74,width:200,height:8,borderRadius:8,background:'#d8d1c5'}}/>
      <div style={{position:'absolute',left:31,top:98,width:174,height:8,borderRadius:8,background:'#d8d1c5'}}/>
      <div style={{position:'absolute',left:31,top:153,width:203,height:8,borderRadius:8,background:'#d8d1c5'}}/>
      <div style={{position:'absolute',left:31,top:177,width:152,height:8,borderRadius:8,background:'#d8d1c5'}}/>
    </div>
    <div style={{position:'absolute',left:8,top:192,width:350,height:169,borderRadius:'13px 13px 22px 22px',
      background:'linear-gradient(165deg,#d6a174,#a56c4e 76%)',boxShadow:'inset 0 4px 0 #f5c498, 0 7px 0 #613e35'}}/>
    <div style={{position:'absolute',left:22,top:106,width:155,height:66,borderRadius:'18px 16px 0 0',
      background:'#d6a174'}}/>
    {clue&&<div style={{position:'absolute',left:20,top:8,pointerEvents:'none'}}>
      <div style={tag(clue.before,false)}>{clue.before}</div>
      <div style={{...tag(clue.after,true),marginTop:14,opacity:frame>=clue.cue?1:0,
        transform:`translateY(${16*(1-reveal)}px)`}}>{clue.after}</div>
    </div>}
  </div>;
}
