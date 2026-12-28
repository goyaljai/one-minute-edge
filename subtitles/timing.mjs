// Seconds throughout. A word with a measured onset keeps that onset even
// when some of the surrounding words have only sentence timing.
export function timedWords(cue, fallbackTiming) {
  if (!Number.isFinite(cue.start) || !Number.isFinite(cue.end) || cue.end <= cue.start) {
    throw new Error('Invalid subtitle interval');
  }
  const source = cue.words?.length ? cue.words : cue.text.trim().split(/\s+/).map(text => ({text}));
  const words = source.filter(word => word.text.trim()).map(word => ({...word}));
  let previous = cue.start;
  for (const word of words) {
    if (word.start == null) continue;
    if (!Number.isFinite(word.start) || word.start < previous || word.start >= cue.end) {
      throw new Error('Invalid subtitle onset');
    }
    previous = word.start;
  }
  for (let i = 0; i < words.length;) {
    if (words[i].start != null) {
      i++;
      continue;
    }
    const first = i;
    while (i < words.length && words[i].start == null) i++;
    const end = words[i]?.start ?? cue.end;
    const start = Math.min(end, words[first - 1]?.end ?? words[first - 1]?.start ?? cue.start);
    const weights = words.slice(first, i).map(({text}) =>
      fallbackTiming === 'uniform' ? 1 : Math.max(1, text.replace(/\p{P}/gu, '').length));
    const total = weights.reduce((sum, weight) => sum + weight, 0);
    let elapsed = 0;
    for (let j = first; j < i; j++) {
      words[j].start = start + (end - start) * elapsed / total;
      elapsed += weights[j - first];
    }
  }
  const result = [];
  let prefix = '';
  for (const word of words) {
    if (/^[“‘([{]+$/u.test(word.text)) {
      prefix += word.text;
      continue;
    }
    if (!word.literal && /^[.,!?;:…।”’\])}]+$/u.test(word.text) && result.length) {
      result.at(-1).text += word.text;
      if (word.end != null) result.at(-1).end = word.end;
      continue;
    }
    result.push({...word, text: prefix + word.text});
    prefix = '';
  }
  return result;
}

// A page and a diagram driven by the same word must switch on the same frame.
export function pageAtFrame(pages, frame, fps) {
  return pages.find(p => Math.round(p.start * fps) <= frame && frame < Math.round(p.end * fps));
}

export function currentWord(words, seconds) {
  const index = words.findLastIndex(word => word.start <= seconds);
  if (index < 0) return -1;
  const word = words[index];
  return word.end != null && seconds >= word.end ? -1 : index;
}
