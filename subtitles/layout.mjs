import {geometry} from './settings.mjs';
import {timedWords} from './timing.mjs';

// Measure the bundled face once. Keep each page stationary while its words
// change state. A new page starts only at a word boundary.
export function layoutCues(cues, width, height, settings, context) {
  const {scale, fontSize, margin, maxHeight} = geometry(width, height, settings);
  const padding = Math.round(26 * scale);
  const available = width - 2 * (margin + padding);
  return cues.flatMap(cue => {
    const words = timedWords(cue, settings.fallbackTiming);
    const size = Math.min(fontSize, (maxHeight - 2 * padding) / 1.32);
    context.font = `${settings.fontWeight} ${size}px ${settings.fontFamily}`;
    const widths = words.map(word => Math.ceil(context.measureText(word.text).width + size * 0.32));
    const gap = Math.round(size * 0.07);
    const rowHeight = Math.ceil(size * 1.31);
    const rowLimit = Math.max(1, Math.min(2, Math.floor((maxHeight - 2 * padding) / rowHeight)));
    const pages = [];
    let rows = [[]];
    let lineWidth = 0;
    const finish = end => {
      if (rows.length === 2) {
        const items = rows.flat();
        let best = Infinity;
        for (let split = 1; split < items.length; split++) {
          const lines = [items.slice(0, split), items.slice(split)];
          const sizes = lines.map(line => line.reduce((total, word) => total + word.width, 0) + (line.length - 1) * gap);
          if (lines.some(line => line.length > settings.maxWordsPerLine) || Math.max(...sizes) > available) continue;
          const imbalance = Math.abs(sizes[0] - sizes[1]);
          if (imbalance < best) {
            best = imbalance;
            rows = lines;
          }
        }
      }
      pages.push({start: pages.length ? rows[0][0].start : cue.start, end, rows, size, gap, padding, rowHeight});
      rows = [[]];
      lineWidth = 0;
    };
    words.forEach((word, i) => {
      if (rows.at(-1).length >= settings.maxWordsPerLine || lineWidth + widths[i] > available) {
        if (rows.length === rowLimit) finish(word.start);
        else rows.push([]);
        lineWidth = 0;
      }
      const width = Math.min(widths[i], available);
      rows.at(-1).push({...word, width, textScale: width / widths[i]});
      lineWidth += width + gap;
    });
    if (words.length) finish(cue.end);
    return pages;
  });
}
