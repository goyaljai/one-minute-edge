// Frame-normalized, data-only choreography shared by acceptance samples and Remotion.
export function layerOpacity(part,phase){
  const t=Math.max(0,Math.min(1,(phase-.25)/.5));
  const blend=t*t*(3-2*t);
  if(part.visible==='before')return 1-blend;
  if(part.visible==='after')return blend;
  if(part.visible===undefined||part.visible==='both')return 1;
  throw Error('Unknown layer visibility');
}
export function motionAt(keys,time){
  if(!keys?.length)return {x:0,y:0,angle:0,scale:1};
  const t=Math.max(0,Math.min(1,time))*100;
  const i=Math.max(1,keys.findIndex(k=>k.at>=t));
  const a=keys[i-1],b=keys[i];
  let p=(t-a.at)/(b.at-a.at);
  p=p*p*(3-2*p);
  const mix=k=>a[k]+(b[k]-a[k])*p;
  return {x:mix('x'),y:mix('y'),angle:mix('angle'),scale:mix('scale')/100};
}

export function pose(keys,time){
  const {x,y,angle,scale}=motionAt(keys,time);
  return 'translate('+x+'%,'+y+'%) rotate('+angle+'deg) scale('+scale+')';
}
export function plateAt(keys,time,count){
  const t=Math.max(0,Math.min(1,time))*100;
  const i=Math.max(1,keys.findIndex(k=>k.at>=t));
  const a=keys[i-1],b=keys[i];
  const p=(t-a.at)/(b.at-a.at);
  const phase=(a.plate??a.at)*(1-p)+(b.plate??b.at)*p;
  return Math.round(phase*(count-1)/100);
}
export function withinFrame(keys){
  if(!Array.isArray(keys)||keys.length<3||keys.length>7)return false;
  for(const [i,k] of keys.entries()){
    if(keys.some(v=>v.plate!==undefined)&&(!Number.isInteger(k.plate)||k.plate<0||k.plate>100||
        (!i&&k.plate!==0)||(i===keys.length-1&&k.plate!==100)))return false;
    if(![k.x,k.y,k.angle,k.scale,k.at].every(Number.isInteger))return false;
    if((i===0?k.at!==0:k.at-keys[i-1].at<8)||Math.abs(k.x)>8||Math.abs(k.y)>7||
        Math.abs(k.angle)>11||k.scale<90||k.scale>105)return false;
    if((!i||i===keys.length-1)&&(k.x||k.y||k.angle||k.scale!==100))return false;
  }
  return keys.at(-1).at===100 && keys.some(k=>Math.abs(k.angle)>=4||Math.abs(k.x)>=4||Math.abs(k.y)>=4);
}
