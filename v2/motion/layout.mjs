import {spacing} from './design.mjs';
import {stableText} from './moves.mjs';
import {annotations} from './annotations.mjs';

export const reportPrefix='studio-v2-layout ';

export function auditBoxes(boxes,presenterIssues) {
  const failures=[];
  for(const [i,a] of boxes.entries()){
    if(a.left<0 || a.right>1080 || a.top<spacing.safeTop || a.bottom>spacing.bottom)
      (presenterIssues&&a.name==='presenter'?presenterIssues:failures).push('outside safe area: '+a.name);
    for(const b of boxes.slice(i+1)){
      if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>1 &&
         Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1){
        const actor=a.name==='presenter'||b.name==='presenter';
        (presenterIssues&&actor?presenterIssues:failures).push('overlap: '+a.name+' / '+b.name);
      }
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
  const presented=[];
  const issues=[];
  const rect=(r,name)=>({name,left:(r.left-origin.left)*scale,
    right:(r.right-origin.left)*scale, top:(r.top-origin.top)*scale,
    bottom:(r.bottom-origin.top)*scale});
  for (const element of root.querySelectorAll('[data-box]')){
    if(!painted(element,root))continue;
    // Exiting layers have their own parent clipping rules. Their text is measured
    // with the incoming presenter below, even for fractional opacity.
    if(element.closest('[data-outgoing]'))continue;
    const name=element.dataset.box;
    const r=element.getBoundingClientRect();
    if(['hook','title','caption'].includes(name)){
      try{stableText({width:r.width,height:r.height,logicalWidth:element.offsetWidth,logicalHeight:element.offsetHeight},scale**-1);}
      catch(e){issues.push(e.message+' · '+name);}
    }
    const visible=rect(r,name);
    if(name==="presenter")presented.push(rect(r,name));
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
  const actorIssues=[];
  issues.push(...auditBoxes(boxes,actorIssues));
  const detail=measureActions(root,rect,presented,issues,actorIssues);
  const annotation=annotations(root);
  issues.push(...annotation.issues);
  // Only a purely spatial presenter conflict has a deterministic retry.
  // Keep every blocking issue in the report, including on the second pass.
  if(actorIssues.length&&!issues.length)detail.repair='compact-presenter';
  issues.push(...actorIssues);
  if(annotation.stats.labels)detail.annotations=annotation.stats;
  return {frame:scene.start+frame,count:boxes.length,issues:[...new Set(issues)],...detail};
}

function painted(node,root){
  let alpha=1;
  for(let p=node;p&&p!==root;p=p.parentElement){
    const style=getComputedStyle(p);
    if(style.visibility==='hidden'||style.display==='none')return false;
    alpha*=Number(style.opacity);
    if(alpha<.003)return false;
  }
  return true;
}
const rounded=x=>Number(x.toFixed(4));
function matrixValues(m){
  return [m.a,m.b,m.c,m.d,m.e,m.f].map(rounded);
}
export function relativeTransform(parent,part){
  return matrixValues(parent.inverse().multiply(part));
}
export function collides(a,b){
  return Math.min(a.right,b.right)>Math.max(a.left,b.left)+.5&&
         Math.min(a.bottom,b.bottom)>Math.max(a.top,b.top)+.5;
}
// Recover a layer's pivot from the actual image centre and browser transform.
// This catches an incorrect CSS rotation origin, even for an off-centre pin.
function measureRotations(root,rect,issues){
  const group=[...root.querySelectorAll('[data-turn-body]')].find(g=>!g.closest('[data-outgoing]'));
  if(!group)return;
  const stage=group.closest('[data-box="stage"]');
  const zone=rect(stage.getBoundingClientRect(),'stage');
  const bounds=rect(group.getBoundingClientRect(),'turn');
  if(bounds.left<zone.left||bounds.top<zone.top||bounds.right>zone.right||bounds.bottom>zone.bottom)
    issues.push('rotating subject leaves stage');
  for(const label of stage.querySelectorAll('[data-check="prop-label"]')){
    if(collides(bounds,rect(label.getBoundingClientRect(),'legend')))issues.push('label over rotating subject');
  }
  const matrix=node=>{
    const transform=getComputedStyle(node).transform;
    return transform==='none'?new DOMMatrix():new DOMMatrix(transform);
  };
  const degrees=m=>rounded(Math.atan2(m.b,m.a)*180/Math.PI);
  const body=matrix(group);
  const point=(el,x,y)=>{
    const r=rect(el.getBoundingClientRect(),'layer');
    const m=body.multiply(matrix(el));
    const dx=x-el.offsetWidth/2,dy=y-el.offsetHeight/2;
    return [rounded((r.left+r.right)/2+m.a*dx+m.c*dy),rounded((r.top+r.bottom)/2+m.b*dx+m.d*dy)];
  };
  const rotations={};
  for(const layer of group.querySelectorAll('[data-pivot]')){
    const {parent,x,y}=JSON.parse(layer.dataset.pivot);
    const base=group.querySelector('[data-layer="'+parent+'"]');
    if(!base||!painted(layer,root)||!painted(base,root)){
      issues.push('missing visible rotating part or parent');
      continue;
    }
    rotations[layer.dataset.layer]={pivot:point(layer,x,y),tip:point(layer,x+50,y),
      parentPivot:point(base,x,y),angle:degrees(matrix(layer)),body:degrees(body),
      scale:rounded(Math.hypot(body.a,body.b))};
  }
  return rotations;
}

export function measureActions(root,rect,presenters,issues,actorIssues=issues){
  const result={};
  const rotations=measureRotations(root,rect,issues);
  if(rotations)result.rotations=rotations;
  if(presenters.length){
    const visitor=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
    for(let node=visitor.nextNode();node;node=visitor.nextNode()){
      const el=node.parentElement;
      if(!node.textContent.trim()||el.closest('style,script,defs,[data-box="presenter"]')||!painted(el,root))continue;
      const range=document.createRange();
      range.selectNodeContents(node);
      for(const r of range.getClientRects()){
        const visible=rect(r,'glyphs');
        if(presenters.some(b=>collides(b,visible)))actorIssues.push('presenter over text: '+node.textContent);
      }
    }
    result.presenter=presenters.map(b=>[b.left,b.top,b.right,b.bottom].map(rounded));
  }
  for(const node of root.querySelectorAll('[data-observation]')){
    if(node.closest('[data-outgoing]')||!painted(node,root))continue;
    const id=node.dataset.observation;
    const surface=node.closest('[data-box="stage"]');
    const marker=surface?.querySelector('[data-marker="'+id+'"] [data-post]');
    const b=rect(node.getBoundingClientRect(),id);
    const layers=[...node.querySelectorAll('img')].map(img=>{
      const style=getComputedStyle(img);
      return [style.left,style.top,style.opacity,style.width];
    });
    const state={layers};
    if(marker&&painted(marker,root)){
      const m=rect(marker.getBoundingClientRect(),'marker');
      state.mark=rounded((m.left+m.right)/2);
      state.gap=rounded((b.left+b.right)/2-state.mark);
      const cap=marker.parentElement.querySelector('[data-cap]');
      if(cap&&painted(cap,root)){
        const point=rect(cap.getBoundingClientRect(),'endpoint');
        state.line=rounded((point.left+point.right)/2-state.mark);
      }
    }
    (result.observations??={})[id]=state;
  }
  const active=[...root.querySelectorAll('[data-subject]')].find(g=>!g.closest('[data-outgoing]'));
  if(!active)return result;
  result.subject={action:active.dataset.subject,states:JSON.parse(active.dataset.states)};
  const labels=[];
  for(const el of active.querySelectorAll('[data-public]')){
    if(!painted(el,root))continue;
    const b=rect(el.getBoundingClientRect(),el.textContent);
    if(el.getComputedTextLength()>Number(el.dataset.limit)+1)issues.push('action label exceeds slot: '+el.textContent);
    const parent=active.parentElement.getBoundingClientRect(),bounds=rect(parent,'surface');
    if(b.left<bounds.left||b.right>bounds.right||b.top<bounds.top||b.bottom>bounds.bottom)
       issues.push('action label clipped: '+el.textContent);
    if(labels.some(other=>collides(b,other)))issues.push('action labels overlap: '+el.textContent);
    if(presenters.some(other=>collides(b,other)))actorIssues.push('presenter over label: '+el.textContent);
    labels.push(b);
  }
  const frameBasis=new DOMMatrix().translate(root.getBoundingClientRect().left,root.getBoundingClientRect().top)
                .scale(root.getBoundingClientRect().width/1080);
  const parts=[];
  for(const el of active.querySelectorAll('[data-part]')){
    const parent=el.parentElement.getScreenCTM();
    const self=el.getScreenCTM();
    const obj={name:el.dataset.part,visible:painted(el,root),matrix:relativeTransform(parent,self)};
    if(el.dataset.output){
      obj.output=JSON.parse(el.dataset.output);
      const guide=[...active.querySelectorAll('[data-reference]')].find(g=>g.dataset.reference===el.dataset.part);
      if(guide&&painted(guide,root)){
        obj.guide=relativeTransform(frameBasis,guide.getScreenCTM());
        obj.pose=relativeTransform(guide.getScreenCTM(),self);
      }
    }
    if(el.dataset.travel){
      obj.driver=el.dataset.actuator;
      obj.channel=Number(el.dataset.channel);
      obj.direction=Number(el.dataset.direction);
      obj.phase=Number(el.dataset.phase);
      obj.base=relativeTransform(frameBasis,parent);
    }
    parts.push(obj);
  }
  result.parts=parts;
  return result;
}
