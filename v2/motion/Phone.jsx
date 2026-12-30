import React, {createContext, useContext} from 'react';
import {Img, useCurrentFrame} from 'remotion';
import {c, box, radius, shadow, swipe} from './design.mjs';

export const Artwork = createContext(null);

// The worker validates, reviews and pins these bitmaps before composition.
function Landscape({index}) {
  const posts=useContext(Artwork);
  const asset=posts?.[index%posts.length];
  const frame=useCurrentFrame();
  if(asset?.parts){
    const drift=(1-Math.cos(Math.PI*frame/90))*.5;
    return <div style={{position:'relative',width:410,height:336,overflow:'hidden'}}>
      {asset.parts.map(part=><Img key={part.name} src={part.image}
        style={{...box(part.dx*drift,part.dy*drift,410,336)}}/>)}
    </div>;
  }
  return <div style={{position:'relative',width:410,height:336}}>
    <Fallback index={index}/>
    <div style={{...box(12,254,386,56),padding:12,background:c.ink,color:c.paper,
      textAlign:'center',fontSize:22}}>{asset?.label || 'Draft · Artwork unavailable'}</div>
  </div>;
}

function Fallback({index}) {
  const warm = index % 2 === 0;
  const sky = warm ? '#FFB54C' : '#7BCBC4';
  const far = warm ? '#EB6C35' : '#2C8688';
  const middle = warm ? '#AC412F' : '#17536A';
  const near = warm ? '#472634' : '#103747';
  return <svg width="410" height="336" viewBox="0 0 410 336" style={{display:'block'}}>
    <rect width="410" height="336" fill={sky}/>
    <path d="M0 136Q120 98 240 127T410 121V262H0Z" fill="#FFE9A1" opacity=".5"/>
    <circle cx={warm?268:129} cy={warm?107:128} r="69" fill="#FFF2BE"/>
    <g fill="#fff2cf" opacity=".65">
      <path d="M0 88L26 86Q57 61 82 80Q112 77 125 88Z"/>
      <path d="M300 65L326 60Q336 45 353 52Q373 33 395 59L410 61V66Z"/>
    </g>
    {warm ? <>
      <path fill={far} d="M0 150L48 124 85 134 122 92 145 87 174 127 206 145 237 139 288 164 355 122 410 152V336H0Z"/>
      <path fill={middle} d="M0 220L62 157 113 169 175 196 208 181 269 197 336 158 373 133 410 114V336H0Z"/>
      <path fill={near} d="M0 166L48 185 81 219 129 232 175 260 247 267 272 253 344 207 370 161 410 145V336H0Z"/>
      <path fill="#F9A143" d="M255 239Q187 252 243 268T198 336H93Q229 284 193 270T255 239Z"/>
      {Array.from({length:19},(_,i)=><path key={i} d="M0 0L-11 22H-5L-15 36H-8L-22 54H22L8 36H15L5 22H11Z" transform={`translate(${i*24} ${152+89*Math.sin(i*.194)}) scale(${1+(i%3)*.25})`} fill={near}/>)}
      <path d="M0 213Q88 245 158 316L92 336H0ZM285 336L410 249V336Z" fill="#221E2B"/>
    </> : <>
      <path fill={far} d="M0 202L114 173 228 201 299 149 373 171 410 152V336H0Z"/>
      <path fill={middle} d="M0 237Q220 164 340 233T410 228V336H0Z"/>
      <path fill={near} d="M0 140L42 153 85 214 167 238 226 297 410 237V336H0Z"/>
      <g fill="#F5D28C"><path d="M249 196L247 87 206 192Z"/><path d="M258 194L255 106 285 193Z"/><path d="M203 201H289L274 213H217Z"/></g>
    </>}
    <g fill="none" stroke="#452924" strokeWidth="4" strokeLinecap="round">
      <path d="M132 43q10-4 17 6q7-13 20-10"/><path d="M174 64q7-3 13 4q7-10 18-8"/>
    </g>
  </svg>;
}

function Feed({distance}) {
  return <div style={{...box(0, -distance,410,1500), background:c.ivory}}>
    {[0,1,2].map(index=><div key={index} style={{height:492}}>
      <div style={{height:88,display:'flex',alignItems:'center',gap:14,padding:'0 24px'}}>
        <div style={{width:46,height:46,borderRadius:'50%',background:index%2?c.mint:c.orange,
          boxShadow:'inset 0 0 0 6px #2C302F'}}/>
        <div style={{width:105,height:13,borderRadius:15,background:'#343230'}}/>
        <div style={{marginLeft:'auto',display:'flex',gap:6}}>{[0,1,2].map(i=><span key={i} style={{width:7,height:7,borderRadius:9,background:c.ink}}/>)}</div>
      </div>
      <Landscape index={index}/>
      <svg viewBox="0 0 410 68" width="410" height="68">
        <path d="M36 49L21 34C5 19 31 9 36 23C44 9 65 20 52 34Z" fill={c.orange}/>
        <g stroke="#36312F" strokeWidth="4" strokeLinejoin="round" fill="none">
          <path d="M81 46a15 15 0 1 1 9 2l-9 6Z"/>
          <path d="M120 27L157 16L145 51L137 35Z M137 35L157 16"/>
          <path d="M363 17H386V50L375 42L363 50Z"/>
        </g>
      </svg>
    </div>)}
  </div>;
}

// The same path is used for both attempts. A missed update holds the feed
// under the moving fingertip, then catches up. This is an explanatory replay.
export function Phone({x,y,width,frame,tilt=0,stallAt=Infinity,swipeAt=0,hero=false,hold=false}) {
  const scale = width/470;
  const {distance,target,touch,lag}=swipe(frame,swipeAt,stallAt,hero,hold);
  const shift = hero && Number.isFinite(stallAt) ? 6*Math.sin((frame-stallAt)*.73)*lag:0;
  return <div style={{...box(x+shift,y,width,scale*841),perspective:1650,
    transform:'rotate('+tilt+'deg)',transformOrigin:'50% 65%'}}>
    <div style={{...box(0,0,470,841),transformOrigin:'0 0',
      transform:`scale(${scale})${hero?' rotateY(-9deg) rotateX(5deg)':''}`,
      borderRadius:radius.phone+9,background:'linear-gradient(113deg,#fff8db 0%,#ffedc6 27%,#c8b69b 52%,#fff7da 76%,#b19e86)',
      boxShadow:'inset 2px 2px 1px #fffdf1,inset -2px -2px 2px #75472d, 2px 4px #9d856c,5px 9px #695443,8px 13px #392a22,'+shadow}}>
      <div style={{...box(460,193,15,105),borderRadius:9,background:'linear-gradient(90deg,#7E6652,#F2DBB6,#9C8061)'}}/>
      <div style={{...box(-6,224,12,65),borderRadius:8,background:'#CDB997'}}/>
      <div style={{...box(14,14,442,813),borderRadius:65,background:'#151515',
        boxShadow:'0 1px 3px #fff9e4,0 -2px 3px #37241a,inset 0 0 0 2px #443531'}}/>
      <div data-box={'screen-'+x} style={{...box(30,30,410,781),borderRadius:50,overflow:'hidden',background:c.ivory}}>
        <div style={{...box(0,58,410,689),overflow:'hidden'}}><Feed distance={distance}/></div>
        <div style={{...box(0,0,410,57),background:c.ivory,boxShadow:'0 2px #130d0516'}}>
          <div style={{...box(194,14,22,22),background:'#151515',borderRadius:24,boxShadow:'inset -5px 4px #262327'}}/>
          <svg width="64" height="28" viewBox="0 0 64 28" style={{...box(316,13,64,28)}}>
            <path d="M3 21V17M10 21V13M17 21V9M24 21V5" stroke={c.ink} strokeWidth="4"/>
            <rect x="33" y="6" width="28" height="15" rx="4" stroke={c.ink} strokeWidth="2" fill="none"/>
            <rect x="36" y="9" width="20" height="9" rx="2" fill={c.ink}/>
          </svg>
        </div>
        <div style={{...box(135,757,140,8),borderRadius:8,background:c.ink}}/>
        <div style={{...box(0,0,410,781),background:'linear-gradient(122deg,#fff9e938 2%,#fffbf012 49%,transparent 49.2%)'}}/>
        <div style={{...box(315,638-target-42,14,Math.min(target,168)),opacity:touch,borderRadius:19,
          background:'linear-gradient(#ffede4,#fff0)',boxShadow:'0 -12px 23px #51200022'}}/>
        <div style={{...box(280,638-target-84,84,84),opacity:touch,borderRadius:'100%',
          background:'#fffcdf80',border:'6px solid #fff8e3',boxShadow:'0 6px 25px #45160275, inset 0 0 9px #642e2144'}}/>
      </div>
      {hero && <div style={{...box(353,120,164,164),transform:'rotate(17deg) scale('+(1+.1*lag)+')',
        borderRadius:radius.pill,background:'linear-gradient(140deg,#ff9844,#ec411e 80%)',
        border:'5px solid #ffc379',boxShadow:'0 7px #b83813, 0 11px #76210e,0 22px 32px #40130799',
        display:'flex',alignItems:'center',justifyContent:'center',gap:17}}>
        {[0,1].map(i=><div key={i} style={{width:21,height:67,borderRadius:7,background:c.ivory,boxShadow:'0 3px #a9240b'}}/>)}
      </div>}
    </div>
  </div>;
}
