import React from 'react';
import {interpolate,useCurrentFrame} from 'remotion';

function lines(text,width){
  const words=text.trim().replace(/\s+/g,' ').split(' ');
  const rows=[];
  let row='';
  for(const word of words){
    if((row+' '+word).trim().length>width&&row){rows.push(row);row=word;}
    else row=(row+' '+word).trim();
  }
  if(row)rows.push(row);
  return rows;
}

// One approved source remains the same object while the film changes from
// input to processing to sample output. Every movement uses Remotion frames.
export function TextArtifact({artifact}){
  const frame=useCurrentFrame();
  const phase=artifact.phase;
  const preview=phase==='preview';
  const result=phase==='output';
  const working=phase==='processing';
  const show=interpolate(frame,[0,10],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const pulse=.5+.5*Math.sin(frame*.15);
  const sourceLines=lines(artifact.excerpt,26);
  const outputLines=lines(artifact.outputText,19);
  const sourceSize=sourceLines.length>5?23:27;
  const sourceStep=sourceLines.length>5?30:38;
  const outputSize=outputLines.length>6?21:25;
  const outputStep=outputLines.length>6?25:35;
  return <svg viewBox="0 0 900 500" width="100%" height="100%" aria-label={`${artifact.id} source and sample result`}>
    <defs>
      <linearGradient id="artifact-paper" x2=".8" y2="1">
        <stop stopColor="#FFFDF7"/><stop offset="1" stopColor="#E9F1EA"/>
      </linearGradient>
      <linearGradient id="artifact-phone" x2="1" y2="1">
        <stop stopColor="#244C53"/><stop offset="1" stopColor="#102B34"/>
      </linearGradient>
    </defs>
    <ellipse cx="449" cy="466" rx="407" ry="24" fill="#06151B" opacity=".43"/>
    <g transform={`translate(0 ${14*(1-show)})`} opacity={show}>
      <rect x="20" y="33" width="410" height="412" rx="23" fill="url(#artifact-paper)" stroke="#D9E4DA" strokeWidth="3"/>
      <path d="M42 36L20 65V420Q20 445 46 445" fill="none" stroke="#FFFFFF" strokeWidth="5" opacity=".7"/>
      <text x="52" y="87" fill="#29685C" fontSize="24" fontWeight="900" fontFamily="Nunito, Arial">{artifact.id.toUpperCase()} · SAVED TEXT</text>
      <path d="M52 108H398" stroke="#BDD0C7" strokeWidth="3"/>
      <text x="52" y="151" fill="#173D35" fontSize={sourceSize} fontWeight="800" fontFamily="Nunito, Arial">
        {(preview?sourceLines.slice(0,2):sourceLines).map((row,i)=><tspan key={i} x="52" y={151+i*sourceStep}>{row}</tspan>)}
      </text>
      {preview&&<g fill="#CCDCD2">
        <rect x="52" y="236" width="328" height="11" rx="6"/>
        <rect x="52" y="266" width="283" height="11" rx="6"/>
        <rect x="52" y="296" width="311" height="11" rx="6"/>
      </g>}
      {artifact.highlight&&!preview&&<g>
        <rect x="50" y="354" width="348" height="43" rx="10" fill="#F5D3B9"/>
        <text x="224" y="383" textAnchor="middle" fill="#173D35" fontSize="22" fontWeight="900" fontFamily="Nunito, Arial">{artifact.highlight}</text>
      </g>}
      <text x="52" y="424" fill="#52736B" fontSize="20" fontWeight="800" fontFamily="Nunito, Arial">
        EXCERPT · FULL TEXT {artifact.sourceText.length} CHARS
      </text>
    </g>
    <g opacity={show}>
      <path d="M439 245H486" stroke={working?'#F5A77E':'#A8CFC2'} strokeWidth="8" strokeLinecap="round"/>
      <path d="M470 229L490 245L470 261" fill="none" stroke={working?'#F5A77E':'#A8CFC2'} strokeWidth="8" strokeLinecap="round" strokeLinejoin="round"/>
      {working&&<circle cx={446+28*pulse} cy="245" r="8" fill="#FFFDF7"/>}
    </g>
    <g transform={`translate(0 ${-10*(1-show)})`} opacity={show}>
      <rect x="502" y="21" width="380" height="433" rx="31" fill="url(#artifact-phone)" stroke="#799C9A" strokeWidth="5"/>
      <rect x="523" y="54" width="338" height="372" rx="19" fill={result?'#FFF8ED':'#173741'}/>
      <rect x="633" y="31" width="116" height="7" rx="4" fill="#8AACAA"/>
      <text x="551" y="100" fill={result?'#29685C':'#B5D8CE'} fontSize="19" fontWeight="900" fontFamily="Nunito, Arial">
        {result?`SAMPLE RESULT · ${artifact.id.toUpperCase()}`:working?'SUMMARIZING LOCALLY':'OFFLINE SUMMARY?'}
      </text>
      {result?<>
        <rect x="542" y="124" width="300" height="244" rx="17" fill="#F5A77E"/>
        <text x="560" y="166" fill="#173D35" fontSize={outputSize} fontWeight="900" fontFamily="Nunito, Arial">
          {outputLines.map((row,i)=><tspan key={i} x="560" y={166+i*outputStep}>{row}</tspan>)}
        </text>
        {artifact.highlight&&<path d="M560 330H826" stroke="#173D35" strokeWidth="4" opacity=".55"/>}
      </>:<>
        <rect x="549" y="139" width="286" height="162" rx="14" fill="#24515B" stroke="#5B928F" strokeWidth="3"/>
        <text x="692" y="205" textAnchor="middle" fill="#D8EEE5" fontSize="24" fontWeight="800" fontFamily="Nunito, Arial">
          <tspan x="692">{working?'Working on':'Waiting for'}</tspan>
          <tspan x="692" dy="34">{working?'saved text':'local result'}</tspan>
        </text>
        <circle cx="640" cy="270" r="5" fill="#F5A77E" opacity={working?pulse:.4}/>
        <circle cx="690" cy="270" r="5" fill="#F5A77E" opacity={working?1-pulse:.4}/>
        <circle cx="740" cy="270" r="5" fill="#F5A77E" opacity={working?pulse:.4}/>
      </>}
      <text x="692" y="405" textAnchor="middle" fill={result?'#526D63':'#A5C8C1'} fontSize="20" fontWeight="800" fontFamily="Nunito, Arial">
        {result?'Illustrative output':'Same saved input'}
      </text>
    </g>
  </svg>;
}
