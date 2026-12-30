// Text-free plates with one key light. Bake the soft focus and fine grain once.
import sharp from 'sharp';

const repeat = (length, draw) => Array.from({length}, (_,i)=>draw(i)).join('');
const wall = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="2020">
  <defs>
    <radialGradient id="warm" cx="0" cy=".35" r=".91">
      <stop stop-color="#875538"/><stop offset=".28" stop-color="#453126"/>
      <stop offset=".68" stop-color="#211f20"/><stop offset="1" stop-color="#121518"/>
    </radialGradient>
    <linearGradient id="slat"><stop stop-color="#100d0b"/><stop offset=".17" stop-color="#704e34"/>
      <stop offset=".25" stop-color="#3a3029"/><stop offset="1" stop-color="#181716"/></linearGradient>
    <linearGradient id="table" x1="0" x2="0.2" y1="0" y2="1">
      <stop stop-color="#151312"/><stop offset=".045" stop-color="#594032"/>
      <stop offset=".28" stop-color="#372c26"/><stop offset="1" stop-color="#131417"/>
    </linearGradient>
    <linearGradient id="light"><stop stop-color="#ffb65e"/><stop offset="1" stop-color="#ffb65e" stop-opacity="0"/></linearGradient>
    <radialGradient id="shade"><stop offset=".44" stop-color="#130f11" stop-opacity="0"/><stop offset="1" stop-color="#0d0e12" stop-opacity=".62"/></radialGradient>
    <radialGradient id="pool" cx=".28" cy=".22" r=".62"><stop stop-color="#cf8850" stop-opacity=".42"/><stop offset="1" stop-color="#d08343" stop-opacity="0"/></radialGradient>
  </defs>
  <rect width="1200" height="2020" fill="url(#warm)"/>
  <g opacity=".5">${repeat(11,i=>`<rect x="${961+i*29}" y="0" width="27" height="1330" fill="url(#slat)"/>`)}</g>
  <g transform="skewY(-32)" opacity=".17">${repeat(5,i=>`<rect x="0" y="${830+i*140}" width="830" height="46" fill="url(#light)"/>`)}</g>
  <path fill="#1c1b1b" d="M0 1250h1200v100H0z"/>
  <rect x="0" y="1250" width="1200" height="4" fill="url(#light)"/>
  <rect x="0" y="1330" width="1200" height="700" fill="url(#table)"/>
  <rect x="0" y="1330" width="1200" height="700" fill="url(#pool)"/>
  <rect width="1200" height="2020" fill="url(#shade)"/>
</svg>`;

const desk = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="2020">
  <defs>
    <linearGradient id="rim" x2="0" y2="1"><stop stop-color="#ffcf89"/><stop offset=".22" stop-color="#b9804a"/><stop offset="1" stop-color="#412214"/></linearGradient>
    <linearGradient id="key" x2=".1" y2="1"><stop stop-color="#68645c"/><stop offset=".09" stop-color="#403f3f"/><stop offset="1" stop-color="#282729"/></linearGradient>
  </defs>
  <path d="M-20 1760 Q30 1590 200 1720 T540 1780" stroke="#140f0b" stroke-width="18" fill="none"/>
  <path d="M-20 1755 Q30 1585 200 1715 T540 1775" stroke="#664830" stroke-width="5" fill="none"/>
  <g transform="translate(-70,1810) rotate(-14) skewX(19)">
    <rect x="-10" y="-10" width="764" height="340" rx="40" fill="#100e0c"/>
    <rect width="744" height="324" rx="32" fill="#262424" stroke="#a08460" stroke-width="5"/>
    ${repeat(5,row=>repeat(10,col=>`<rect x="${18+col*72}" y="${16+row*60}" width="65" height="53" rx="10" fill="${row===0&&col===0?'url(#rim)':'url(#key)'}" stroke="#111" stroke-width="3"/>`))}
  </g>
  <g transform="translate(927,1628) rotate(17)">
    <path d="M0 30q0-26 28-26H430V500H0Z" fill="#141111"/>
    <rect x="10" y="0" width="420" height="472" rx="25" fill="#dbb682"/>
    <rect x="0" y="-22" width="420" height="478" rx="22" fill="#42362b" stroke="#947355" stroke-width="4"/>
    <path d="M39-23V460" stroke="#161210" stroke-width="4"/>
    <rect x="102" y="7" width="25" height="393" rx="10" fill="url(#rim)" transform="rotate(8 107 17)"/>
  </g>
</svg>`;

export async function environment(folder) {
  const plate = await sharp(Buffer.from(wall)).blur(6).removeAlpha().raw().toBuffer();
  // Stable, low-contrast surface grain. No per-frame randomness.
  let seed = 47;
  for (let i=0;i<plate.length;i+=3) {
    seed=(1664525 * seed + 1013904223) >>> 0;
    const value=(seed>>>29)-3;
    for(let k=0;k<3;k++) plate[i+k]=Math.max(0,Math.min(255,plate[i+k]+value));
  }
  await sharp(plate, {raw:{width:1200,height:2020,channels:3}}).webp({quality:91}).toFile(folder+'/wall.webp');
  await sharp(Buffer.from(desk)).blur(3).webp({quality:92}).toFile(folder+'/desk.webp');
}
