// Relative lengths only. All projections share an origin and the same scale.
export const vectors=new Set(['balance','pivot','resolve','project','compensate']);
export function vectorPose(view,progress){
  const p=Math.max(0,Math.min(1,progress));
  if(!vectors.has(view))throw Error('Unknown vector view');
  const degrees=view==='balance'?0:view==='pivot'?19*p:view==='resolve'?34*p:34;
  const a=degrees*Math.PI/180;
  const magnitude=view==='compensate'?1+(1/Math.cos(a)-1)*p:1;
  return {degrees,x:magnitude*Math.sin(a),y:magnitude*Math.cos(a),magnitude,
    left:1+.35*p,right:1-.35*p};
}

export function appliedForces(pose,span,length){
  const angle=pose.degrees*Math.PI/180;
  return [-1,1].map((side,i)=>{
    const strength=i?pose.right:pose.left;
    return {x:side*span*Math.cos(angle),y:side*span*Math.sin(angle),
      dx:length*strength*Math.sin(angle),dy:-length*strength*Math.cos(angle)};
  });
}
