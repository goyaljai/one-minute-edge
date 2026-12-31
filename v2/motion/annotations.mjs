// Check painted screen geometry, including nested transforms and outgoing fades.
// The reference is scoped to the illustration so two copies never satisfy each other.
function alpha(el,root){
  let value=1;
  for(let p=el;p&&p!==root;p=p.parentElement){
    const css=getComputedStyle(p);
    if(css.visibility!=='visible'||css.display==='none')return 0;
    value*=Number(css.opacity);
  }
  return value;
}
function intersects(rect,r,pad){
  return rect.right+pad>=r.left&&rect.bottom+pad>=r.top&&rect.left-pad<=r.right&&rect.top-pad<=r.bottom;
}
function throughText(wire,labels,root){
  const matrix=wire.getScreenCTM();
  if(!matrix||!wire.getTotalLength||alpha(wire,root)<.003)return [];
  const scale=Math.max(Math.hypot(matrix.a,matrix.b),Math.hypot(matrix.c,matrix.d));
  const css=getComputedStyle(wire);
  if(css.stroke==='none'||Number(css.strokeOpacity)<.003)return [];
  const padding=(parseFloat(css.strokeWidth)||1)*scale/2;
  const rect=wire.getBoundingClientRect();
  const around=labels.filter(l=>intersects(rect,l.r,padding));
  if(!around.length)return [];
  // Use the actual stroked geometry, not the bounding box of the curve.
  // isPointInStroke accounts for dash gaps, line caps and animated reveals.
  const length=wire.getTotalLength();
  const steps=Math.max(1,Math.min(5000,Math.ceil(length*scale/1.25)));
  const hits=new Set();
  for(let i=0;i<=steps;i++){
    const point=wire.getPointAtLength(length*i/steps);
    const p=point.matrixTransform(matrix);
    for(const {el,r} of around){
      if(hits.has(el))continue;
      const dx=p.x-Math.max(r.left,Math.min(r.right,p.x));
      const dy=p.y-Math.max(r.top,Math.min(r.bottom,p.y));
      if(dx*dx+dy*dy<=padding*padding && wire.isPointInStroke(point))hits.add(el);
    }
  }
  return [...hits];
}

export function annotations(root){
  const errors=[];
  const stats={labels:0,connections:0,bindings:0};
  const zoom=root.getBoundingClientRect().width/1080;
  for(const layer of root.querySelectorAll('[data-subject],[data-annotations]')){
    if(alpha(layer,root)<.003)continue;
    const labels=[];
    for(const el of layer.querySelectorAll('[data-public],[data-for],[data-check="prop-label"]')){
      const opacity=alpha(el,root);
      if(opacity<.003)continue;
      const words=el.textContent.trim();
      if(!words)continue;
      const r=el.getBoundingClientRect();
      labels.push({el,r});
      stats.labels++;
      const name=el.dataset.for;
      if(!name)continue;
      stats.bindings++;
      const matches=[...layer.querySelectorAll('[data-anchor],[data-part]')].filter(n=>
        n.dataset.anchor===name||n.dataset.part===name);
      if(matches.length!==1){
        errors.push('unresolved label target '+name+' · '+words);
        continue;
      }
      const target=matches[0],b=target.getBoundingClientRect(),clip=layer.getBoundingClientRect();
      const visibleWidth=Math.min(b.right,clip.right)-Math.max(b.left,clip.left);
      const visibleHeight=Math.min(b.bottom,clip.bottom)-Math.max(b.top,clip.top);
      const min=zoom*Number(target.dataset.minimum??6);
      const amount=alpha(target,root);
      if(amount<.003||opacity>amount+.025||Math.min(visibleHeight,visibleWidth)<min)
        errors.push('label without visible target '+name+' · '+words);
    }
    for(const wire of layer.querySelectorAll('[data-connector]')){
      stats.connections++;
      for(const el of throughText(wire,labels,root))errors.push('connector across label · '+el.textContent.trim());
    }
  }
  return {issues:[...new Set(errors)],stats};
}
