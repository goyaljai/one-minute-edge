// Keep the recorded word clock and the display token joined across letter names.
const spellings={IDs:'eye dees',APIs:'A P eyez',GPUs:'G P youz',CPUs:'C P youz',
  URLs:'U R ells',SDKs:'S D kays',LLMs:'L L ems',SLMs:'S L ems'};
export function spokenEnglish(text){
  return text.replace(/\b[A-Z]{2,}s\b/g,word=>spellings[word]??word);
}

export function restoreDisplay(timing,text){
  for(const token of text.match(/\b[A-Z]{2,}s\b/g)??[]){
    if(!spellings[token])continue;
    const phrase=spellings[token].split(' ');
    const start=timing.words.findIndex((_,i)=>phrase.every((part,j)=>
      timing.words[i+j]?.trim().replace(/[.!?,;:]+$/,'').toLowerCase()===part.toLowerCase()));
    if(start<0)throw new Error('Missing acronym timing for '+token);
    const last=start+phrase.length-1;
    const suffix=timing.words[last].trim().match(/[.!?,;:]+$/)?.[0]??'';
    const end=timing.wtimes[last]+timing.wdurations[last];
    timing.words.splice(start,phrase.length,token+suffix);
    timing.wdurations.splice(start,phrase.length,end-timing.wtimes[start]);
    timing.wtimes.splice(start,phrase.length,timing.wtimes[start]);
  }
  return timing;
}
