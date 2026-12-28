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

export function PosterArtifact({backdrop,object:requestedObject}){
  const object=requestedObject||posterObjectForBackdrop(backdrop);
  const frame=useCurrentFrame();
  if(!object)return null;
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
  if(object!=='folder')return <>
    <div style={{position:'absolute',left:shot.left+shot.size*.25,top:shot.top+shot.size*.9,width:shot.size*.58,height:flying?28:18,
      borderRadius:'50%',background:'#07131c88',filter:flying?'blur(15px)':'blur(8px)',pointerEvents:'none'}}/>
    <div style={style}>
      <Img src={staticFile(object+'.png')} style={{position:'absolute',left:0,top:0,width:'100%',height:'100%',objectFit:'contain'}}/>
    </div>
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
  </div>;
}
