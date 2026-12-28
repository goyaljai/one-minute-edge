// Keep the recorded word clock and the display token joined across letter names.
const spellings={AI:'ay eye',IDs:'I D S',APIs:'A P eyez',GPUs:'G P youz',CPUs:'C P youz',
  URLs:'U R ells',SDKs:'S D kays',LLMs:'L L ems',SLMs:'S L ems'};
const tokens=/\b(?:AI|[A-Z]{2,}s|[B-DF-HJ-NP-TV-Z]{2,5})\b/g;
function spoken(token){
  return spellings[token]??(token.endsWith('s')?token:token.split('').join(' '));
}
export function spokenEnglish(text){
  return text.replace(tokens,spoken);
}

export function restoreDisplay(timing,text){
  let cursor=0;
  for(const token of text.match(tokens)??[]){
    const phrase=spoken(token).split(' ');
    if(phrase.length===1)continue;
    const start=timing.words.findIndex((_,i)=>i>=cursor&&phrase.every((part,j)=>
      timing.words[i+j]?.trim().replace(/[.!?,;:]+$/,'').toLowerCase()===part.toLowerCase()));
    if(start<0)throw new Error('Missing acronym timing for '+token);
    const last=start+phrase.length-1;
    const suffix=timing.words[last].trim().match(/[.!?,;:]+$/)?.[0]??'';
    const end=timing.wdurations[last]===null?null:timing.wtimes[last]+timing.wdurations[last];
    timing.words.splice(start,phrase.length,token+suffix);
    timing.wdurations.splice(start,phrase.length,end===null?null:end-timing.wtimes[start]);
    timing.wtimes.splice(start,phrase.length,timing.wtimes[start]);
    cursor=start+1;
  }
  return timing;
}
