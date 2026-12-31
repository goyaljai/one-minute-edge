import React from 'react';
import {smooth,ease,clamp} from './design.mjs';
import {levels,base,peak,loadAt,normalizedCurve} from './demonstration.mjs';
import {Paint,tone as C,Label,Surface} from './StudioSurface';

// All lengths in the capacity study are illustrative. The same assumed
// process has the same memory high-water mark and limit in every shot.
function Device({id,x,y,z=1,children,angle=0}){
  return <g transform={'translate('+x+' '+y+') scale('+z+') rotate('+angle+')'}>
    <ellipse cx="6" cy="337" rx="257" ry="43" fill={'url(#'+id+'-shade)'}/>
    <rect x="-209" y="-334" width="433" height="682" rx="63" fill="#142736"/>
    <rect x="-196" y="-341" width="413" height="680" rx="60" fill="#78929C"/>
    <path d="M-214 -169V-72M-214 -31V18M208 -154V-48" stroke="#D8E7DC" strokeWidth="9" strokeLinecap="round"/>
    <rect x="-209" y="-343" width="413" height="678" rx="59" fill={'url(#'+id+'-rim)'}/>
    <rect x="-200" y="-334" width="395" height="660" rx="53" fill="#0B151B"/>
    <rect x="-183" y="-317" width="362" height="626" rx="42" fill="#1C3442"/>
    <path d="M-139 -316H112L-177 114V-267Q-178 -313 -139 -316" fill={'url(#'+id+'-shine)'}/>
    <rect x="-56" y="-313" width="112" height="25" rx="13" fill="#081419"/>
    <circle cx="35" cy="-301" r="7" fill="#3E616F"/>
    <path d="M-50 285H50" stroke="#C5D6D8" strokeWidth="6" strokeLinecap="round"/>
    {children}
  </g>;
}

const palette={ice:['#A4DFEB','#4A9BBA','#245A76'],warm:['#FDD58B','#E7A243','#9D5420'],
  green:['#96ECD3','#44B99D','#24685F'],red:['#FF997F','#ED6650','#A33330']};

function Tile({x=0,y=0,w=280,h=43,d=24,color='ice',alpha=1}){
  const [lid,side,edge]=palette[color];
  const a=w/2,b=d*.51;
  return <g transform={'translate('+x+' '+y+')'} opacity={alpha} strokeLinejoin="round">
    <path d={'M'+(-a)+' 0l'+(w*.68)+' '+d+'v'+h+'l'+(-w*.68)+' '+(-d)+'Z'} fill={side} stroke={edge} strokeWidth="2"/>
    <path d={'M'+(.18*w)+' '+d+'L'+a+' '+(-b)+'v'+h+'L'+(.18*w)+' '+(d+h)+'Z'} fill={edge}/>
    <path d={'M'+(-a)+' 0L'+(-.15*w)+' '+(-d*1.48)+'L'+a+' '+(-b)+'L'+(.18*w)+' '+d+'Z'}
      fill={lid} stroke="#FFFFFF77" strokeWidth="2"/>
    <path d={'M'+(-a+14)+' 2l'+(w*.60)+' '+(.88*d)} stroke="white" strokeWidth="3" opacity=".42"/>
    {[0,1,2].map(k=><rect key={k} x={-a+16+k*16} y={h*.5-3+k*2} width="9" height="7" rx="2" fill={edge}/>)}
  </g>;
}

function Peak({id,t}){
  const raised=levels.weights+(peak-levels.weights)*t.action;
  const fail=smooth((raised-levels.budget)/.11);
  const scale=483;
  const bottom=227;
  const limit=bottom-scale*levels.budget;
  return <>
    <Device {...{id}} x={481} y={303} z={1.025} angle={-7+5*t.action}>
      <g transform={'translate(0 '+bottom+')'}>
        <g data-part="peak" transform={'scale(1 '+raised+')'}>
          <rect x="-125" y={-scale} width="250" height={scale} fill="#0F2229" rx="16"/>
          {[...Array(9)].map((_,i)=>
            <rect key={i} x="-117" y={-scale+(8-i)*53.4+6} rx="9" width="234" height="46"
              fill={i<4?C.ice:i<6?C.mint:i===6?C.sun:fail>.15?C.red:C.sun}/>)}
        </g>
      </g>
      <path d={'M-223 '+limit+'H223'} stroke="#0D1D27" strokeWidth="13" fill="none"/>
      <path d={'M-223 '+limit+'H223'} stroke={C.chalk} strokeWidth="6" strokeDasharray="26 12"/>
      {[-1,1].map(sign=><path key={sign} d={'M'+sign*236+' '+limit+'l'+(sign*33)+' -25v50Z'} fill={C.chalk}/>)}
      <path d={'M-113 '+limit+'V'+(bottom-raised*scale)+'H113V'+limit} fill="none"
        opacity={fail} stroke={C.red} strokeWidth="8"/>
    </Device>
    <g transform={'translate('+(756+16*t.effect)+' 172) scale('+(.82+.18*t.effect)+')'} opacity={fail}>
      <circle r="76" fill="#172832" stroke={C.red} strokeWidth="12"/>
      <path d="M0 -32V5M0 34v1" stroke={C.red} strokeWidth="18" strokeLinecap="round"/>
    </g>
  </>;
}

function Resident({id,t,tags}){
  const a=t.action,e=t.effect;
  return <>
    <g transform="translate(235 302)">
      <ellipse cy="132" rx="213" ry="47" fill={'url(#'+id+'-shade)'}/>
      {[0,1,2].map(i=><Tile key={i} y={45-61*i} w={290} color="ice"/>)}
    </g>
    <path data-connector="" d="M397 300H510l-28 -28M510 300l-28 28" fill="none" strokeWidth="10" strokeLinecap="round" strokeLinejoin="round" stroke={C.ice}/>
    <Device id={id} x={716} y={297} z={.65}>
      {[0,1,2].map(i=><Tile key={i} y={165-61*i} w={266} color="ice" alpha={a}/>)}
      <g data-part="extra" transform={'translate(0 '+(-115*(1-e))+')'} opacity={.22+.78*e}>
        <Tile y={-34} w={266} color="green"/>
        <Tile y={-102} w={266} color="warm"/>
      </g>
    </Device>
    <Label x={230} y={540} width={375} color={C.ice}>{tags[0]}</Label>
    <Label x={718} y={555} width={358}>{tags[1]}</Label>
    <path data-connector="" d="M486 110H581L654 211" stroke={C.sun} strokeWidth="4" opacity={e} fill="none"/>
    <Label linkedTo="extra" x={462} y={73} size={35} width={284} color={C.sun} alpha={e}>{tags[2]}</Label>
  </>;
}

function Pairs({id,t,tags}){
  return <>
    <Label x={446} y={58} color={C.mint} width={298}>{tags[0]}</Label>
    <Label x={760} y={58} color={C.sun} width={289}>{tags[1]}</Label>
    <path data-connector="" d="M293 99H884M590 106V523" stroke={C.dim} strokeWidth="3" opacity=".43"/>
    {[0,1,2].map(i=>{
      const p=i===0?1:i===1?t.action:t.effect;
      return <g key={i} transform={'translate(0 '+(175+i*137)+')'} opacity={.26+.74*p}>
        <Label x={38} y={9} align="start" width={247} size={34} fit color={C.chalk}>{tags[2]+' '+(i+1)}</Label>
        <path data-connector="" d="M300 10H322l-10 -10M322 10l-10 10" stroke={C.dim} strokeWidth="5" fill="none"/>
        <g data-part={i===2?'pair':undefined} transform={'translate('+(48*(1-p))+' 0)'}>
          {['green','warm'].map((color,j)=><Tile key={j} x={445+j*311} w={231} y={-10} d={25} h={40} color={color}/>)}
        </g>
      </g>;
    })}
  </>;
}

function Meter({x,bottom,w,h,load,cap=false}){
  return <g transform={'translate('+x+' '+bottom+')'}>
    <rect rx="18" y={-h-10} x="-8" width={w+16} height={h+20} fill={C.ink} stroke={C.edge} strokeWidth="4"/>
    {[[0,levels.weights,C.ice],[levels.weights,base,C.mint],[base,load,C.sun]].map(([a,b,c],i)=>
      b>a&&<rect key={i} rx="7" x="2" width={w-4} y={-h*b+2} height={Math.max(.1,h*(b-a)-4)} fill={c}/>)}
  </g>;
}

function Temporary({t,tags}){
  const occupancy=t.action*(1-t.effect);
  const burst=.012+.988*occupancy;
  const present=smooth((occupancy-.43)/.34);
  const x=128,bottom=508,scale=423;
  const top=bottom-peak*scale;
  return <>
    <Meter x={x} bottom={bottom} h={scale} w={286} load={base}/>
    <g transform={'translate('+x+' '+(bottom-base*scale)+')'}>
      <g data-part="burst" transform={'scale(1 '+burst+')'}>
        <rect x="2" y={-scale*levels.workspace} width="282" height={scale*levels.workspace-2} fill={C.sun} rx="7"/>
      </g>
    </g>
    <g strokeWidth="4" fill="none"><path data-connector="" d="M331 371H464" stroke={C.ice}/><path data-connector="" d="M386 175H468" stroke={C.sun} opacity={present}/>
      <path data-connector="" d={'M84 '+top+'H805'} stroke={C.red} opacity={t.action} strokeDasharray="12 10"/></g>
    <Label x={487} y={370} align="start" width={416} size={36} color={C.ice}>{tags[0]}</Label>
    <Label linkedTo="burst" x={487} y={178} align="start" width={416} size={38} color={C.sun} alpha={present}>{tags[1]}</Label>
    <Label x={795} y={67} align="end" width={340} size={38} color={C.red} alpha={t.action}>{tags[2]}</Label>
  </>;
}

function Profile({tags,t,budget,id,lang}){
  const x=90,y=474,w=768,h=351;
  const X=u=>x+u*w,Y=u=>y-u*h;
  const elapsed=smooth(t.phase*1.20);
  const trace=normalizedCurve(elapsed);
  const p=trace.map(([xx,yy],i)=>(i?'L':'M')+X(xx)+' '+Y(yy)).join(' ');
  const clipY=Y(levels.budget), high=Y(peak),y2=Y(base);
  const arrived=smooth((elapsed-.515)*12);
  const end=smooth((elapsed-.91)*11.2);
  const area=p+'L'+X(elapsed)+' '+y+'H'+x+'Z';
  const limitId=id+'-excess';
  const example=lang==='hinglish'?'Misaal':'Example';
  const time=lang==='hinglish'?'Samay':'Time';
  return <>
    <path data-connector="" d={'M'+x+' 71V'+y+'H889l-18 -13M889 '+y+'l-18 13'} stroke={C.nickel} strokeWidth="4" fill="none"/>
    {budget&&<>
      <rect x={x+2} width={w} y={clipY} height={y-clipY} fill="#6DE0C10F"/>
      <path data-connector="" d={'M'+(x+3)+' '+clipY+'H882'} stroke={C.mint} strokeWidth="5" strokeDasharray="15 11"/>
      <path data-connector="" d={'M876 '+clipY+'v132h-31'} stroke={C.mint} fill="none" strokeWidth="4"/>
      <Label x={823} y={clipY+132} align="end" width={325} color={C.mint} size={36}>{tags[0]}</Label>
    </>}
    <Label x={106} y={69} align="start" size={32} width={171} color={C.dim}>{example}</Label>
    <Label x={883} y={534} align="end" size={32} width={120} color={C.dim}>{time}</Label>
    <path data-connector="" d={area} fill={C.ice} opacity=".09"/>
    {budget&&<>
      <clipPath id={limitId}><rect width="960" height={clipY}/></clipPath>
      <path data-connector="" d={area} clipPath={'url(#'+limitId+')'} fill={C.red} opacity=".61"/>
    </>}
    <path data-connector="" d={p} stroke={C.ice} strokeWidth="10" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
    <g data-part={budget?'load':'sample'} transform={'translate('+X(elapsed)+' 0)'} opacity={budget?1-end:1}>
      {/* A sampling cursor extends to the time axis only in a point-sample plot.
          On a limit plot a moving point leaves the annotation lane clear. */}
      {!budget&&<path data-connector="" d={'M0 '+Y(loadAt(elapsed))+'V'+y} stroke={C.mint} strokeDasharray="9 7" strokeWidth="4"/>}
      <circle cy={Y(loadAt(elapsed))} r="9" fill={C.chalk}/>
    </g>
    <g opacity={arrived}>
      <circle data-anchor="crest" cx={X(.515)} cy={high} r="14" fill={C.sun} stroke={C.ink} strokeWidth="6"/>
      <path data-connector="" d={'M'+X(.515)+' '+(high-15)+'v-23'} stroke={C.sun} strokeWidth="4"/>
      <Label linkedTo="crest" x={X(.515)} y={high-70} width={445} color={C.sun}>{tags[budget?1:0]}</Label>
    </g>
    {!budget&&<g opacity={end}>
      <circle data-anchor="reading" cx={X(1)} cy={y2} r="15" fill={C.mint} stroke={C.ink} strokeWidth="6"/>
      <path data-connector="" d={'M'+X(1)+' '+(y2+10)+'V399H691'} stroke={C.mint} strokeWidth="4" fill="none"/>
      <Label linkedTo="reading" x={666} y={401} align="end" width={398} color={C.mint} size={36}>{tags[1]}</Label>
    </g>}
    {budget&&<g opacity={end}>
      <path data-connector="" data-anchor="excess" d={'M'+X(.7)+' '+high+'h32m-16 0V'+clipY+'m-16 0h32'} stroke={C.red} strokeWidth="5" fill="none"/>
      <Label linkedTo="excess" x={480} y={543} width={512} color={C.red}>{tags[2]}</Label>
    </g>}
  </>;
}

function Compact({tags,t,id}){
  return <>
    {[0,1].map(i=><g key={i} transform={'translate('+(i?710:246)+' 390)'}>
      <ellipse rx="190" ry="47" cy="59" fill={'url(#'+id+'-shade)'}/>
      <g data-part={i?'compressed':undefined} transform={'scale(1 '+(i?1-.46*t.action:1)+')'}>
        {[0,1,2,3].map(k=><Tile key={k} y={-68*k} w={260} color={i?'green':'ice'} d={20} h={44}/>)}
      </g>
      <Label linkedTo={i?'compressed':undefined} x={0} y={104} size={37} width={429} color={i?C.mint:C.ice}>{tags[i]}</Label>
    </g>)}
    <Label x={480} y={64} width={456} size={38}>{tags[2]}</Label>
    <path data-connector="" d="M406 290H554l-18 -18M554 290l-18 18" fill="none" stroke={C.sun} strokeWidth="8" strokeLinecap="round"/>
  </>;
}
export function Capacity({scene,frame,rig,requirement}){
  const {view,tags}=rig;
  return <Surface {...{scene,frame,rig,requirement}}>
    {(t,id)=><>
      {view==='breach'?<Peak {...{t,id}}/>:view==='resident'?<Resident {...{id,t,tags}}/>:
      view==='pairs'?<Pairs {...{t,id,tags}}/>:view==='temporary'?<Temporary {...{t,tags}}/>:
      view==='compact'?<Compact {...{t,tags,id}}/>:<Profile {...{t,tags,id}} lang={scene.language} budget={view==='threshold'}/>}
    </>}
  </Surface>;
}
