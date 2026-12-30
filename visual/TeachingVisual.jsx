import React from 'react';
import {useCurrentFrame,interpolate,Easing} from 'remotion';
import {matrixMetrics,pathState,teachingControlState} from './teaching.mjs';
const paper='#FFFDF7',ink='#173D35',mint='#A1E5C8',peach='#F5A77E';
const txt={fontFamily:'Nunito, Arial',fontWeight:800,fill:ink};
function lines(value,limit=12){const words=value.split(' '),out=[''];for(const word of words){if(out.at(-1)&&(out.at(-1)+' '+word).length>limit)out.push(word);else out[out.length-1]+=(out.at(-1)?' ':'')+word;}return out;}
const Text=({x,y,children,size=26,fill=ink,...rest})=><text x={x} y={y} {...txt} fontSize={size} fill={fill} {...rest}>{children}</text>;
function Node({x,y,name,active,muted,inspecting}){return <g opacity={muted?.4:1}><rect x={x+5} y={y+7} width="204" height="110" rx="20" fill="#061B28"/><rect x={x} y={y} width="204" height="110" rx="20" fill={active?mint:paper} stroke={inspecting?peach:'#71958B'} strokeWidth={inspecting?5:2}/><path d={`M${x+19} ${y+5}h165`} stroke="white" strokeWidth="3"/><Text x={x+102} y={y+62} textAnchor="middle" size={name.length>16?20:25}>{lines(name).map((line,i,all)=><tspan key={i} x={x+102} dy={i?25:all.length>1?-12:0}>{line}</tspan>)}</Text></g>}
function Request({v,f,control,controlState}){const s=pathState(v,f),via=v.mode==='via';const points=via?[[140,240],[432,400],[724,240]]:[[140,240],[724,240]];
 let t=s.progress*(points.length-1),i=Math.min(points.length-2,Math.floor(t)),p=t-i;
 const x=points[i][0]+(points[i+1][0]-points[i][0])*p,y=points[i][1]+(points[i+1][1]-points[i][1])*p;
 return <><Text x="48" y="96" size="33">{via?'Follow the data':'Choose the request path'}</Text>
 <path d="M140 240L432 400L724 240" stroke={s.excluded?'#69817E':peach} strokeDasharray={s.excluded?'10 12':undefined} strokeWidth="8" fill="none" opacity={s.excluded?.4:1}/>
 {!via&&<path d="M140 240H724" stroke={s.excluded?peach:'#69817E'} strokeWidth="8" fill="none"/>}
 <Node x={38} y={160} name={v.from} active={s.sending} inspecting={s.prepared&&!s.sending}/><Node x={622} y={160} name={v.to} active={s.complete} inspecting={s.prepared&&!s.sending||s.awaiting}/><Node x={330} y={350} name={v.via} active={via&&s.sending} inspecting={via&&s.prepared&&!s.sending} muted={s.excluded}/>
 {s.excluded&&<><path d="M392 368l80 70m0-70-80 70" stroke="#B84230" strokeWidth="7"/><Text x="432" y="510" textAnchor="middle">Excluded from this request</Text></>}
 {s.sending&&!s.complete&&!s.awaiting&&<circle cx={x} cy={y} r="14" fill={peach} stroke={ink} strokeWidth="4"/>}
 <Text x="432" y={control?548:575} textAnchor="middle" size="29">{s.complete?(v.payload??'Result received'):s.awaiting?'Awaiting result':s.sending?'Data in transit':s.prepared?'Inspecting path':'Ready to inspect'}</Text>{control&&<g opacity={controlState.disabled?.45:1}><rect x="240" y="563" width="384" height="39" rx="12" fill={controlState.pressed?peach:ink}/><Text x="432" y="591" size="22" fill={paper} textAnchor="middle">{control}</Text></g>}</>}
function Trace({v,f}){const shown=f>=v.reveal+12,grow=interpolate(f,[v.reveal,v.reveal+12],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp',easing:Easing.out(Easing.cubic)});return <><Text x="48" y="96" size="33">Where does the time go?</Text>
 {[0,.25,.5,.75,1].map(n=><g key={n}><path d={`M${240+n*560} 145V545`} stroke="#6B8D85" strokeOpacity=".25"/><Text x={240+n*560} y="135" size="20" textAnchor="middle">{+(n*v.total).toFixed(2)}</Text></g>)}
 {v.lanes.map((l,i)=>{const w=560*l.duration/v.total,x=240+560*l.start/v.total,y=170+i*90;return <g key={i}><Text x="45" y={y+35} size={l.label.length>15?20:24}>{lines(l.label,14).map((line,j,all)=><tspan key={j} x="45" dy={j?23:all.length>1?-10:0}>{line}</tspan>)}</Text><rect x={x+3} y={y+5} width={w} height="49" rx="9" fill="#B9CBC5"/>
 <rect x={x} y={y} width={w*grow} height="49" rx="9" fill={i===v.lanes.reduce((m,a,j)=>a.duration>v.lanes[m].duration?j:m,0)?peach:mint}/>
 {shown&&<Text x={Math.min(765,x+w/2)} y={y+73} size="21" textAnchor="middle">{l.duration} {v.unit}</Text>}</g>})}
 <Text x="790" y="580" textAnchor="end">Time ({v.unit})</Text></>}
function Matrix({v,f}){const m=matrixMetrics(v),shown=f>=v.reveal;const cells=[[v.tp,'Correct positive',mint],[v.fn,'Missed positive','#F8B19D'],[v.fp,'False alarm','#F9D78B'],[v.tn,'Correct negative',mint]];
 return <><Text x="48" y="96" size="32">Check what accuracy hides</Text><Text x="295" y="128" size="16" textAnchor="middle">Predicted positive</Text><Text x="585" y="128" size="16" textAnchor="middle">Predicted negative</Text><Text x="295" y="151" size="19" textAnchor="middle">{v.positive}</Text><Text x="585" y="151" size="19" textAnchor="middle">{v.negative}</Text>
 {cells.map(([n,label,color],i)=>{const x=160+(i%2)*290,y=165+Math.floor(i/2)*158;return <g key={i}><rect x={x+5} y={y+6} width="270" height="140" rx="20" fill="#07232D"/><rect x={x} y={y} width="270" height="140" rx="20" fill={shown?color:'#DDE7E5'}/><Text x={x+135} y={y+63} size="48" textAnchor="middle">{shown?n:'?'}</Text><Text x={x+135} y={y+111} size="23" textAnchor="middle">{label}</Text></g>})}
 <Text x="48" y="220" size="17">Actual +</Text><Text x="48" y="378" size="17">Actual −</Text>
 {shown&&<><Text x="432" y="530" size="31" textAnchor="middle">Accuracy {(100*m.accuracy).toFixed(1)}%</Text><Text x="432" y="578" size="31" textAnchor="middle">Positive recall {m.recall===null?'N/A':(100*m.recall).toFixed(1)+'%'}</Text></>}</>}
export function TeachingVisual({visual,control,...controls}){const f=useCurrentFrame();return <svg viewBox="0 0 864 650" width="100%" height="100%" role="img" aria-label={visual.kind}>
 <defs><linearGradient id="teaching-shell" x2=".8" y2="1"><stop stopColor="#254D55"/><stop offset="1" stopColor="#102C38"/></linearGradient></defs><rect x="9" y="14" width="846" height="628" rx="32" fill="#031823"/><rect x="2" y="2" width="846" height="628" rx="32" fill="url(#teaching-shell)" stroke="#799B91" strokeWidth="2"/><rect x="23" y="30" width="804" height="576" rx="24" fill="#E5EEE7"/>
 {visual.kind==='request-path'?<Request v={visual} f={f} control={control} controlState={teachingControlState(controls,f)}/>:visual.kind==='performance-trace'?<Trace v={visual} f={f}/>:<Matrix v={visual} f={f}/>}
 <Text x="800" y="625" textAnchor="end" size="16" fill="#D4E9DE">{visual.basis==='sourced'?'Source-backed values':'Illustrative example'}</Text></svg>}
