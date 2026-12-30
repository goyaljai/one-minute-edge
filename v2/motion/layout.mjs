import {spacing} from './design.mjs';

export const reportPrefix='studio-v2-layout ';

export function auditBoxes(boxes) {
  const failures=[];
  for(const [i,a] of boxes.entries()){
    if(a.left<0 || a.right>1080 || a.top<spacing.safeTop || a.bottom>spacing.bottom)
      failures.push('outside safe area: '+a.name);
    for(const b of boxes.slice(i+1)){
      if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1 &&
         Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)
        failures.push('overlap: '+a.name+' / '+b.name);
    }
  }
  return failures;
}

// Report measured browser geometry to the isolated renderer with the
// Remotion frame number. Animated children stay grouped with their panel.
export function measure(root,scene,frame) {
  const origin=root.getBoundingClientRect();
  const scale=1080/origin.width;
  const boxes=[];
  const issues=[];
  const rect=(r,name)=>({name,left:(r.left-origin.left)*scale,
    right:(r.right-origin.left)*scale, top:(r.top-origin.top)*scale,
    bottom:(r.bottom-origin.top)*scale});
  for (const element of root.querySelectorAll('[data-box]')){
    if(+getComputedStyle(element).opacity<.01)continue;
    const name=element.dataset.box;
    boxes.push(rect(element.getBoundingClientRect(),name));
    if(!name.startsWith('screen-') && (element.scrollWidth>element.clientWidth+2 ||
      element.scrollHeight>element.clientHeight+2))issues.push('content overflow: '+name+
        ' ('+element.scrollWidth+'x'+element.scrollHeight+' in '+element.clientWidth+'x'+element.clientHeight+')');
  }
  if(!document.fonts.check('900 57px Nunito'))issues.push('font unavailable');
  for(const element of root.querySelectorAll('[data-check]')){
    if(element.scrollWidth>element.clientWidth+2 || element.scrollHeight>element.clientHeight+2)
      issues.push('internal overflow: '+element.dataset.check);
  }
  if(scene.preview==='hook' && (!boxes.some(b=>b.name==='hook') || boxes.some(b=>b.name==='caption')))
    issues.push('opening title or caption error');
  if(scene.preview!=='hook' && scene.layout!=='end' && !boxes.some(b=>b.name==='caption'))
    issues.push('missing caption');
  issues.push(...auditBoxes(boxes));
  return {frame:scene.start+frame,count:boxes.length,issues};
}
