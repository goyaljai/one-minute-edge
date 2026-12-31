// Measure with the loaded headline face. Preserve the complete display name,
// even with an unusually wide word. The card has 824 px between its insets.
export function nameLayout(name,measure){
  const width=800, maximum=72, singleMinimum=43;
  const fit=lines=>Math.min(maximum, Math.floor(width*maximum/
    Math.max(1,...lines.map(line=>measure(line)))));
  const one=fit([name]);
  if(one>=singleMinimum)return {size:one,lines:[name]};
  const chars=Array.from(name);
  const candidates=[];
  for(let at=1;at<chars.length;at++){
    const lines=[chars.slice(0,at).join('').trimEnd(),chars.slice(at).join('').trimStart()];
    if(!lines.every(Boolean))continue;
    const size=Math.min(42,fit(lines));
    const boundary=/\s/.test(chars[at-1]+chars[at]);
    candidates.push({lines,size,score:size+(boundary&&size>=34?12:0)-
      Math.abs(measure(lines[0])-measure(lines[1]))/500});
  }
  if(!candidates.length)return {size:one,lines:[name]};
  const {size,lines}=candidates.sort((a,b)=>b.score-a.score)[0];
  return {size,lines};
}
