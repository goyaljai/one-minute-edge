import {spacing} from './design.mjs';
import {stableText} from './moves.mjs';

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
    if(element.closest('[data-outgoing]')||+getComputedStyle(element).opacity<.01)continue;
    const name=element.dataset.box;
    const r=element.getBoundingClientRect();
    if(['hook','title','caption'].includes(name)){
      try{stableText({width:r.width,height:r.height,logicalWidth:element.offsetWidth,logicalHeight:element.offsetHeight},scale**-1);}
      catch(e){issues.push(e.message+' · '+name);}
    }
    const visible=rect(r,name);
    // During a comparison slide the entering layer is intentionally clipped.
    // Check the unshifted destination too, so a bad final placement still fails.
    const slide=element.closest('[data-slide]');
    if(slide){
      const dx=(slide.getBoundingClientRect().left-origin.left)*scale;
      visible.left-=dx;
      visible.right-=dx;
    }
    const camera=element.closest('[data-camera]');
    if(camera){
      const clip=JSON.parse(camera.dataset.camera);
      for(const edge of ['top','left'])visible[edge]=Math.max(visible[edge],clip[edge]);
      for(const edge of ['right','bottom'])visible[edge]=Math.min(visible[edge],clip[edge]);
    }
    if(visible.bottom>visible.top&&visible.right>visible.left)boxes.push(visible);
    if(!name.startsWith('screen-') && (element.scrollWidth>element.clientWidth+2 ||
      element.scrollHeight>element.clientHeight+2))issues.push('content overflow: '+name+
        ' ('+element.scrollWidth+'x'+element.scrollHeight+' in '+element.clientWidth+'x'+element.clientHeight+')');
  }
  if(!document.fonts.check('900 57px Nunito'))issues.push('font unavailable');
  for(const element of root.querySelectorAll('[data-check]')){
    if(element.scrollWidth>element.clientWidth+2 || element.scrollHeight>element.clientHeight+2)
      issues.push('internal overflow: '+element.dataset.check);
    if(element.dataset.check==='prop-label'&&!element.closest('[data-outgoing]')){
      const panel=element.closest('[data-box="stage"]');
      const r=element.getBoundingClientRect(),b=panel?.getBoundingClientRect();
      if(!b || r.left<b.left-1 || r.right>b.right+1 || r.top<b.top-1 || r.bottom>b.bottom+1)
        issues.push('prop label outside presentation area');
      const camera=element.closest('[data-camera]');
      if(camera){
        const v=rect(r,'prop-label'),zone=JSON.parse(camera.dataset.camera);
        if(v.left<zone.left || v.right>zone.right || v.top<zone.top || v.bottom>zone.bottom)
          issues.push('camera crops a prop label');
      }
    }
  }
  if(scene.preview==='hook' && (!boxes.some(b=>b.name==='hook') || boxes.some(b=>b.name==='caption')))
    issues.push('opening title or caption error');
  if(scene.preview!=='hook' && scene.layout!=='end' && !boxes.some(b=>b.name==='caption'))
    issues.push('missing caption');
  issues.push(...auditBoxes(boxes));
  return {frame:scene.start+frame,count:boxes.length,issues};
}
