import sharp from 'sharp';

// Find the region whose approved SVG layers actually change between poses.
// Static decoration is excluded, so an inspection cue follows the evidence.
export async function movementFocus(layers,parts){
  const moving=parts.map((part,index)=>({part,layer:layers[index]}))
    .filter(({part})=>part.visible!=='both'||part.dx||part.dy||part.anchor);
  if(!moving.length)return null;
  let left=410,top=336,right=-1,bottom=-1;
  for(const {part,layer} of moving){
    const svg='<svg xmlns="http://www.w3.org/2000/svg" width="410" height="336" viewBox="0 0 410 336">'+layer+'</svg>';
    const {data,info}=await sharp(Buffer.from(svg)).ensureAlpha().raw().toBuffer({resolveWithObject:true});
    for(let y=0;y<info.height;y++)for(let x=0;x<info.width;x++){
      if(data[(y*info.width+x)*info.channels+info.channels-1]<16)continue;
      for(const [dx,dy] of [[0,0],[part.dx||0,part.dy||0]]){
        left=Math.min(left,x+dx);top=Math.min(top,y+dy);
        right=Math.max(right,x+dx);bottom=Math.max(bottom,y+dy);
      }
    }
  }
  if(right<left||bottom<top)return null;
  return {x:(left+right)/2,y:(top+bottom)/2,span:Math.max(right-left,bottom-top)};
}
