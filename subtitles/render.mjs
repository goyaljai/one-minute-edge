import {renderFrames, selectComposition} from '@remotion/renderer';
import {readFileSync, writeFileSync, existsSync} from 'node:fs';
import {resolve} from 'node:path';
import {geometry, subtitleSettings} from './settings.mjs';
import {timedWords} from './timing.mjs';

const inputProps = JSON.parse(readFileSync(0, 'utf8'));
const output = resolve(process.argv[2]);
const browserExecutable = process.env.STUDIO_CHROMIUM || resolve('chromium/chrome-headless-shell');
if (!existsSync(browserExecutable)) throw new Error('Studio Chromium is missing');
const common = {
  serveUrl: resolve('subtitle-bundle'), browserExecutable, inputProps,
  logLevel: 'error', timeoutInMilliseconds: 20000,
};
const composition = await selectComposition({...common, id: 'AnimatedSubtitle'});
const {width, height, settings, band} = inputProps;
const bounds = geometry(width, height, {...subtitleSettings, ...settings});
// Reuse still frames between word changes. All animation samples use the
// original composition frame, including after a pause or a page switch.
const frames = new Set([0]);
const {fps, cues} = inputProps;
const style = {...subtitleSettings, ...settings};
function add(seconds) {
  const frame = Math.ceil(seconds * fps - 1e-8);
  if (frame >= 0 && frame < inputProps.frames) frames.add(frame);
}
for (const cue of cues) {
  add(cue.start);
  add(cue.end);
  for (const word of timedWords(cue, style.fallbackTiming)) {
    for (let i = 0; i <= Math.ceil(style.highlightDuration * fps); i++) add(word.start + i / fps);
    if (word.end != null) add(word.end);
  }
}
const sequence = [...frames].sort((a,b) => a-b);
await renderFrames({
  ...common, composition, imageFormat: 'png', outputDir: null, concurrency: 1, frames: sequence,
  onStart: () => {}, onFrameUpdate: () => {},
  onFrameBuffer: (buffer, frame) => writeFileSync(resolve(output, frame + '.png'), buffer),
});
writeFileSync(resolve(output, 'bounds.json'), JSON.stringify({frames: sequence, top: band ? bounds.top : 0}));
