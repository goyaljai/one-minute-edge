export const art = {
  palette: {
    ink: '#221E1C', night: '#17191B', paper: '#FFF2D9', ivory: '#FFF9EB',
    amber: '#FFBD59', copper: '#AF6539', orange: '#F56832', coral: '#FF7964',
    mint: '#78E6BE', muted: '#BCB9AD', shadow: '#110F10', panel: '#242528',
  },
  type: {family: 'Nunito, sans-serif', poster: 119, title: 83, value: 76,
    label: 38, small: 30, caption: 57, weight: 900, heavy: 1000},
  radius: {small: 14, panel: 45, phone: 68, pill: 99},
  spacing: {edge: 72, gap: 24, x: 42, safeTop: 200, top: 218, bottom: 1600, caption: 1490},
  motion: {reveal: 11, transfer: 23, emphasis: 7, transition: 14},
};
export const {palette: c, type, radius, spacing, motion} = art;
export const clamp = n => Math.max(0, Math.min(1, n));
export const ease = n => 1 - (1 - clamp(n)) ** 3;
export const smooth = n => clamp(n) ** 2 * (3 - 2 * clamp(n));
export const at = (scene, key) => scene.events.find(event => event.action === key)?.offset ?? Infinity;
export const step = (scene, key, frame, span=motion.reveal) => ease((frame-at(scene, key))/span);
export const interval = hz => 1000 / hz;
// Both devices use the same swipe. Place a simulated missed refresh near
// maximum velocity so the feed falling behind the gesture is visible.
export function swipe(frame, start, stall, hero) {
  const time=Math.max(0,frame-start);
  const lag=clamp((frame-stall+3)/5)*(1-smooth((frame-stall-22)/10));
  const travel=t=>365*(hero?ease(t/87):smooth(t/108));
  const displayed=time-Math.max(0,frame-stall)*lag;
  return {lag, distance:travel(displayed), target:travel(time),
    touch:ease(time/9)*(1-ease((time-(hero?78:108))/10))};
}
export const box = (left, top, width, height) => ({position: 'absolute', left, top, width, height});
export const text = (size, color=c.ivory, weight=type.weight) => ({
  color, fontSize: size, fontWeight: weight, lineHeight: 1.08, letterSpacing: '-.026em',
});
export const cap = (size=type.small, color=c.muted) => ({
  ...text(size, color), textTransform: 'uppercase', letterSpacing: '.085em',
});
export const shadow = '0 38px 55px -12px #080705b3, 0 10px 16px #0905036e';
