import React from 'react';
import {Img,staticFile} from 'remotion';
import {bit3dFrame} from './timeline.mjs';

export function BlenderBit({gesture,frame,talking,shape,directed=false,mirror=false}){
  // Every one-shot animation returns to the same open-handed neutral pose.
  // Continue with breathing and blinks after its last frame instead of freezing.
  const {action,index,flip}=bit3dFrame(gesture,frame,talking);
  const folder=directed&&action==='PointUp'?'directed-pointup':action.toLowerCase();
  const file=staticFile(`bit3d/${folder}/${String(index).padStart(3,'0')}.webp`);
  const open=talking&&shape!=='PP';
  const mouths={aa:[27,17],O:[14,17],U:[12,13],E:[27,9],I:[22,6],FF:[23,5],SS:[22,5],CH:[20,8],DD:[18,5],RR:[19,6],kk:[17,5],nn:[17,5]};
  const [rx,ry]=mouths[shape]??[16,5];
  // The orthographic rig has a 4.16-unit vertical span. Its root moves by
  // 0.025 units during breathing, which shifts the face by ~0.6% of this crop.
  const faceTop=43.1-.60*Math.sin(index*Math.PI*2/72);
  return <div style={{position:'absolute',inset:0,transform:flip!==mirror?'scaleX(-1)':undefined}}>
    <Img src={file} style={{width:'100%',height:'100%',objectFit:'contain'}}/>
    <svg viewBox="0 0 100 48" style={{position:'absolute',left:'50%',top:`${faceTop}%`,width:'20%',height:'9%',transform:'translate(-50%,-50%)',overflow:'visible',filter:'drop-shadow(0 1px 2px #06142188)'}}>
      <defs>
        <linearGradient id="bit3d-mouth-light" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#a8ffff"/><stop offset="1" stopColor="#50bfcb"/>
        </linearGradient>
      </defs>
      {open?<>
        <ellipse cx="50" cy="23" rx={rx} ry={ry} fill="#061421" stroke="url(#bit3d-mouth-light)" strokeWidth="4"/>
        {shape==='FF'||shape==='E'?<rect x={50-rx*.68} y="17" width={rx*1.36} height="6" rx="2" fill="#ecf9f5"/>:null}
        {ry>8&&<path d={`M ${50-rx*.55} ${23+ry*.48} Q 50 ${23+ry*.84} ${50+rx*.55} ${23+ry*.48}`} stroke="#e79b7b" strokeWidth="3" fill="none" strokeLinecap="round"/>}
      </>:<path d={action==='Celebrate'?'M 18 13 Q 50 48 82 13':'M 25 16 Q 50 39 75 16'} fill="none" stroke="url(#bit3d-mouth-light)" strokeWidth="5" strokeLinecap="round"/>}
    </svg>
  </div>;
}
