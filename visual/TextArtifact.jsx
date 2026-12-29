import React from 'react';
import {interpolate,useCurrentFrame} from 'remotion';
import {typedSourceText} from './typed-source.mjs';
import {hypotheticalSampleAt} from './plan.mjs';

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

export function TypedSourceArtifact({artifact,steps}){
  const frame=useCurrentFrame();
  const text=typedSourceText(steps,frame);
  const complete=frame>=steps.at(-1).frame+13;
  const rows=text?lines(text,31):[];
  const name=artifact.id.replace(/[-_]+/g,' ').toUpperCase();
  const caretRow=rows.length;
  return <svg viewBox="0 0 900 500" width="100%" height="100%" aria-label={`${name} text entry`}>
    <defs><linearGradient id="typed-paper" x2="1" y2="1"><stop stopColor="#FFFDF7"/><stop offset="1" stopColor="#E8EFE8"/></linearGradient></defs>
    <ellipse cx="450" cy="474" rx="398" ry="19" fill="#06151B" opacity=".3"/>
    <rect x="28" y="16" width="844" height="442" rx="30" fill="url(#typed-paper)" stroke="#A9C9C0" strokeWidth="4"/>
    <path d="M28 110H872" stroke="#C6DCD4" strokeWidth="3"/>
    <circle cx="73" cy="63" r="11" fill="#F5A77E"/>
    <circle cx="104" cy="63" r="11" fill="#F5D995"/>
    <circle cx="135" cy="63" r="11" fill="#A1E5C8"/>
    <text x="178" y="76" fill="#23574E" fontSize={Math.min(30,625/(.56*(name.length+8)))} fontWeight="900" fontFamily="Nunito, Arial">{name} · INPUT</text>
    <rect x="65" y="136" width="770" height="251" rx="21" fill="#FFFFFF" stroke="#C2D9CF" strokeWidth="3"/>
    {rows.map((row,index)=><text key={index} x="94" y={202+index*58} fill="#173D35" fontSize="45" fontWeight="800" fontFamily="Nunito, Arial">{row}</text>)}
    {frame%30<23&&<rect x={rows.length?Math.min(776,94+(rows.at(-1)?.length??0)*24):94}
      y={166+Math.max(0,caretRow-1)*58} width="4" height="44" rx="2" fill="#D36C45"/>}
    <text x="70" y="428" fill="#55776E" fontSize="23" fontWeight="800" fontFamily="Nunito, Arial">SOURCE TEXT · {complete?'EXCERPT ENTERED':text?'ENTRY IN PROGRESS':'READY TO ENTER'}</text>
  </svg>;
}

// One approved source remains the same object while the film changes from
// input to processing to sample output. Every movement uses Remotion frames.
export function TextArtifact({artifact,expectedRow=null,v2=false}){
  const frame=useCurrentFrame();
  const phase=artifact.phase==='output'&&artifact.revealCue!==undefined&&frame<artifact.revealCue?'processing':artifact.phase;
  const preview=phase==='preview';
  const result=phase==='output';
  const working=phase==='processing';
  const possible=hypotheticalSampleAt(artifact,frame);
  const showingOutput=result||possible;
  const state=(artifact.statusStates||[]).filter(item=>item.frame<=frame).at(-1);
  const status=state?.text||(working?'Summarizing locally':phase==='input'?'Saved article':'Waiting for local result');
  // A scene cut should never expose an empty stage while the sentence starts.
  const show=preview?interpolate(frame,[0,10],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'}):1;
  const pulse=.5+.5*Math.sin(frame*.15);
  const sourceLines=lines(artifact.excerpt,18);
  const outputLines=lines(artifact.outputText,15);
  const fit=(rows,width,maximum,height)=>Math.min(maximum,
    width/(.56*Math.max(...rows.map(row=>row.length))),height/(rows.length*1.15));
  const sourceSize=fit(sourceLines,320,34,175);
  const sourceStep=sourceSize*1.24;
  const outputSize=fit(outputLines,290,38,150);
  const outputStep=outputSize*1.18;
  const view=artifact.view||'pair';
  if(view!=='pair'&&!preview){
    const sourceClose=lines(artifact.excerpt,23);
    const outputClose=lines(artifact.outputText,26);
    const sourceCompare=lines(artifact.excerpt,35);
    const outputCompare=lines(artifact.outputText,35);
    const resultCompare=expectedRow?lines(artifact.outputText,26):[];
    const expectation=expectedRow?lines(expectedRow,34):[];
    const compareSize=rows=>Math.min(52,rows.length>2?40:52,760/Math.max(...rows.map(row=>row.length)));
    const sourceSize=sourceClose.length>5?38:52;
    const sourceStep=sourceClose.length>5?42:60;
    const outputSize=outputClose.length>4?39:52;
    const outputStep=outputClose.length>4?46:60;
    const compare=view==='compare'&&result;
    const conditionVisible=artifact.compareCue===undefined||frame>=artifact.compareCue;
    const resultClose=view==='result'&&result||view==='source'&&possible;
    return <svg viewBox="0 0 900 500" width="100%" height="100%" aria-label={`${artifact.id} ${result?'sample result':'saved source'}`}>
      <defs>
        <linearGradient id="artifact-wide-paper" x2="1" y2="1"><stop stopColor="#FFFDF7"/><stop offset="1" stopColor="#E9F1EA"/></linearGradient>
      </defs>
      <ellipse cx="450" cy="467" rx="414" ry="20" fill="#06151B" opacity=".36"/>
      <g transform={`translate(0 ${12*(1-show)})`} opacity={show}>
        {compare?<>
          <rect x="24" y="22" width="852" height="206" rx="25" fill="url(#artifact-wide-paper)"/>
          <text x="62" y="69" fill="#29685C" fontSize={Math.min(24,740/(.56*(artifact.id.length+9)))} fontWeight="900" fontFamily="Nunito, Arial">SOURCE · {artifact.id.toUpperCase()}</text>
          {conditionVisible?<text x="62" y={152-(sourceCompare.length-1)*20} fill="#173D35" fontSize={compareSize(sourceCompare)} fontWeight="900" fontFamily="Nunito, Arial">
            {sourceCompare.map((row,i)=><tspan key={i} x="62" dy={i?40:0}>{row}</tspan>)}
          </text>
            :<text x="62" y="125" fill="#173D35" fontSize="38" fontWeight="900" fontFamily="Nunito, Arial">
              {sourceCompare.map((row,i)=><tspan key={i} x="62" y={125+i*43}>{row}</tspan>)}
            </text>}
          <rect x="24" y="251" width="852" height="207" rx="25" fill={conditionVisible?'#F5A77E':'#E1EDE5'}/>
          <text x="62" y="298" fill="#173D35" fontSize={Math.min(24,740/(.56*(artifact.id.length+16)))} fontWeight="900" fontFamily="Nunito, Arial">SAMPLE RESULT · {artifact.id.toUpperCase()}</text>
          {conditionVisible?<text x="62" y={380-(outputCompare.length-1)*20} fill="#173D35" fontSize={compareSize(outputCompare)} fontWeight="900" fontFamily="Nunito, Arial">
            {outputCompare.map((row,i)=><tspan key={i} x="62" dy={i?40:0}>{row}</tspan>)}
          </text>
            :<text x="62" y="354" fill="#173D35" fontSize="38" fontWeight="900" fontFamily="Nunito, Arial">
              {outputCompare.map((row,i)=><tspan key={i} x="62" y={354+i*43}>{row}</tspan>)}
            </text>}
        </>:resultClose&&expectedRow?<>
          <rect x="34" y="17" width="832" height="445" rx="34" fill="#14363D" stroke="#79A39B" strokeWidth="5"/>
          <text x="75" y="64" fill="#D0E8DC" fontSize={Math.min(25,730/(.56*(artifact.id.length+16)))} fontWeight="900" fontFamily="Nunito, Arial">SAMPLE RESULT · {artifact.id.toUpperCase()}</text>
          <rect x="63" y="83" width="774" height="188" rx="24" fill="#A1E5C8"/>
          <text x="91" y="124" fill="#173D35" fontSize="23" fontWeight="900" fontFamily="Nunito, Arial">EXAMPLE OUTPUT</text>
          <text x="91" y={resultCompare.length<=3?198-(resultCompare.length-1)*22:resultCompare.length<=4?154:142}
            fill="#173D35" fontSize={Math.min(resultCompare.length>4?28:resultCompare.length>3?34:50,
              720/(.56*Math.max(...resultCompare.map(row=>row.length))))} fontWeight="900" fontFamily="Nunito, Arial">
            {resultCompare.map((row,i)=><tspan key={i} x="91" dy={i?(resultCompare.length>4?31:resultCompare.length>3?35:44):0}>{row}</tspan>)}
          </text>
          <rect x="63" y="284" width="774" height="117" rx="22" fill="#FFDC8A"/>
          <text x="91" y="323" fill="#173D35" fontSize="22" fontWeight="900" fontFamily="Nunito, Arial">COMPARE WITH</text>
          <text x="91" y={369-(expectation.length-1)*16} fill="#173D35" fontSize={Math.min(39,740/Math.max(...expectation.map(row=>row.length)))} fontWeight="900" fontFamily="Nunito, Arial">
            {expectation.map((row,i)=><tspan key={i} x="91" dy={i?32:0}>{row}</tspan>)}
          </text>
          <text x="450" y="439" textAnchor="middle" fill="#AECFC5" fontSize="21" fontWeight="800" fontFamily="Nunito, Arial">ILLUSTRATIVE OUTPUT · SAME SAVED INPUT</text>
        </>:resultClose?<>
          <rect x="34" y="17" width="832" height="445" rx="34" fill="#14363D" stroke="#79A39B" strokeWidth="5"/>
          <rect x="63" y="82" width="774" height="324" rx="24" fill="#FFF8ED"/>
          <text x="75" y="63" fill="#D0E8DC" fontSize={Math.min(25,730/(.56*(artifact.id.length+18)))} fontWeight="900" fontFamily="Nunito, Arial">{possible?'POSSIBLE REPLY':'SAMPLE RESULT'} · {artifact.id.toUpperCase()}</text>
          <text x="99" y="156" fill="#173D35" fontSize={outputSize} fontWeight="900" fontFamily="Nunito, Arial">
            {outputClose.map((row,i)=><tspan key={i} x="99" y={outputClose.length<=3?225+(i-(outputClose.length-1)/2)*outputStep:156+i*outputStep}>{row}</tspan>)}
          </text>
          {artifact.highlight&&outputClose.length<=3&&<g>
            <rect x="96" y="332" width="696" height="58" rx="14" fill="#F5A77E"/>
            <text x="444" y="373" textAnchor="middle" fill="#173D35"
              fontSize={Math.min(32,650/(.56*artifact.highlight.length))} fontWeight="900" fontFamily="Nunito, Arial">{artifact.highlight}</text>
          </g>}
          <text x="450" y="441" textAnchor="middle" fill="#AECFC5" fontSize="22" fontWeight="800" fontFamily="Nunito, Arial">ILLUSTRATIVE OUTPUT · SAME SAVED INPUT</text>
        </>:<>
          <rect x="24" y="21" width="852" height="437" rx="27" fill="url(#artifact-wide-paper)" stroke="#D9E4DA" strokeWidth="3"/>
          <text x="63" y="70" fill="#29685C" fontSize={Math.min(25,750/(.56*(artifact.id.length+13)))} fontWeight="900" fontFamily="Nunito, Arial">{artifact.id.toUpperCase()} · SAVED TEXT</text>
          <rect x="585" y="37" width="254" height="56" rx="17" fill="#173D35"/>
          <text x="712" y="72" textAnchor="middle" fill="#FFFDF7" fontSize={status.length>23?18:22} fontWeight="900" fontFamily="Nunito, Arial">{status}</text>
          <path d="M63 94H836" stroke="#BDD0C7" strokeWidth="3"/>
          <text x="63" y="166" fill="#173D35" fontSize={sourceSize} fontWeight="900" fontFamily="Nunito, Arial">
            {sourceClose.map((row,i)=><tspan key={i} x="63" y={166+i*sourceStep}>{row}</tspan>)}
          </text>
          {artifact.highlight&&sourceClose.length<=3&&<g>
            <rect x="59" y="347" width="777" height="52" rx="12" fill="#F5D3B9"/>
            <text x="448" y="383" textAnchor="middle" fill="#173D35"
              fontSize={Math.min(32,690/(.56*artifact.highlight.length))} fontWeight="900" fontFamily="Nunito, Arial">{artifact.highlight}</text>
          </g>}
          <text x="63" y="438" fill="#52736B" fontSize="23" fontWeight="800" fontFamily="Nunito, Arial">{v2?'EXCERPT FROM THE SAVED SOURCE':`EXCERPT · FULL TEXT ${artifact.sourceText.length} CHARS`}</text>
        </>}
      </g>
    </svg>;
  }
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
      <text x="52" y="87" fill="#29685C" fontSize={Math.min(24,336/(.56*(artifact.id.length+13)))} fontWeight="900" fontFamily="Nunito, Arial">{artifact.id.toUpperCase()} · SAVED TEXT</text>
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
        {v2?'EXCERPT FROM THE SAVED SOURCE':`EXCERPT · FULL TEXT ${artifact.sourceText.length} CHARS`}
      </text>
    </g>
    <g opacity={show}>
      <path d="M439 245H486" stroke={working&&!possible?'#F5A77E':'#A8CFC2'} strokeWidth="8" strokeLinecap="round"/>
      <path d="M470 229L490 245L470 261" fill="none" stroke={working&&!possible?'#F5A77E':'#A8CFC2'} strokeWidth="8" strokeLinecap="round" strokeLinejoin="round"/>
      {working&&!possible&&<circle cx={446+28*pulse} cy="245" r="8" fill="#FFFDF7"/>}
    </g>
    <g transform={`translate(0 ${-10*(1-show)})`} opacity={show}>
      <rect x="502" y="21" width="380" height="433" rx="31" fill="url(#artifact-phone)" stroke="#799C9A" strokeWidth="5"/>
      <rect x="523" y="54" width="338" height="372" rx="19" fill={showingOutput?'#FFF8ED':'#173741'}/>
      <rect x="633" y="31" width="116" height="7" rx="4" fill="#8AACAA"/>
      <text x="551" y="100" fill={showingOutput?'#29685C':'#B5D8CE'} fontSize={showingOutput?Math.min(24,290/(.62*(artifact.id.length+9))):19} fontWeight="900" fontFamily="Nunito, Arial">
        {possible?artifact.id.toUpperCase():result?`RESULT · ${artifact.id.toUpperCase()}`:working?status.toUpperCase():'OFFLINE SUMMARY?'}
      </text>
      {showingOutput?<>
        <rect x="542" y="124" width="300" height="244" rx="17" fill="#F5A77E"/>
        <text x="560" y="156" fill="#173D35" fontSize="22" fontWeight="900" fontFamily="Nunito, Arial">
          {possible?'POSSIBLE REPLY':'SAMPLE OUTPUT'}
        </text>
        <text x="560" y="228" fill="#173D35" fontSize={outputSize} fontWeight="900" fontFamily="Nunito, Arial">
          {outputLines.map((row,i)=><tspan key={i} x="560" y={228+(i-(outputLines.length-1)/2)*outputStep}>{row}</tspan>)}
        </text>
        {artifact.highlight&&<path d="M560 330H826" stroke="#173D35" strokeWidth="4" opacity=".55"/>}
      </>:<>
        <rect x="549" y="139" width="286" height="162" rx="14" fill="#24515B" stroke="#5B928F" strokeWidth="3"/>
        <text x="692" y="205" textAnchor="middle" fill="#D8EEE5" fontSize="24" fontWeight="800" fontFamily="Nunito, Arial">
          <tspan x="692">{working?status:'Waiting for'}</tspan>
          {!working&&<tspan x="692" dy="34">local result</tspan>}
        </text>
        <circle cx="640" cy="270" r="5" fill="#F5A77E" opacity={working?pulse:.4}/>
        <circle cx="690" cy="270" r="5" fill="#F5A77E" opacity={working?1-pulse:.4}/>
        <circle cx="740" cy="270" r="5" fill="#F5A77E" opacity={working?pulse:.4}/>
      </>}
      <text x="692" y="405" textAnchor="middle" fill={showingOutput?'#526D63':'#A5C8C1'} fontSize="22" fontWeight="800" fontFamily="Nunito, Arial">
        {possible?'Illustrative · not observed':result?'Illustrative output':'Same saved input'}
      </text>
    </g>
  </svg>;
}
