// Original editable geometry and typeset exports. No application runtime secrets.
import {readFileSync,writeFileSync,mkdirSync,readdirSync,statSync} from 'node:fs';
import {resolve,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import sharp from 'sharp';
import {chromium} from 'playwright';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const out=resolve(root,'branding_assets/identity-v2');mkdirSync(out,{recursive:true});
sharp.concurrency(1);
const colors={forest:'#173D35',orange:'#E66B35',cream:'#FFFDF7',muted:'#63746C'};
const font=readFileSync(resolve(root,'node_modules/@fontsource/nunito/files/nunito-latin-900-normal.woff2'));
const fontHeavy=readFileSync(resolve(root,'node_modules/@fontsource/nunito/files/nunito-latin-1000-normal.woff2'));
const fontCss=`@font-face{font-family:Nunito;src:url(data:font/woff2;base64,${font.toString('base64')}) format('woff2');font-weight:900}@font-face{font-family:Nunito;src:url(data:font/woff2;base64,${fontHeavy.toString('base64')}) format('woff2');font-weight:1000}`;
// Two original paths, not a tracing of generated pixels: a stepped J and a forward corner.
const body='M104 304H170V346C170 377 190 396 220 396C250 396 270 377 270 346V266Q270 250 286 250H334V196Q334 180 350 180H398V112H464V230H400V300H336V346C336 415 289 462 220 462C151 462 104 415 104 346Z';
const corner='M398 112V71Q398 50 417 61L483 99Q501 110 483 121L417 159Q398 170 398 149Z';
const paths=(main=colors.forest,accent=colors.orange)=>`<path d="${body}" fill="${main}"/><path d="${corner}" fill="${accent}"/>`;
function svg(w,h,inside,fonts=false){return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img">${fonts?`<defs><style>${fontCss}</style></defs>`:''}${inside}</svg>`;}
const mark=(main,accent)=>svg(512,512,`<g transform="translate(-24 0)">${paths(main,accent)}</g>`);
const word=(dark=false)=>svg(2000,640,`${dark?'<rect width="2000" height="640" fill="#173D35"/>':''}<g transform="translate(4 30) scale(1.07)">${paths(dark?colors.cream:colors.forest)}</g><g font-family="Nunito" fill="${dark?colors.cream:colors.forest}"><text x="612" y="306" font-size="150" font-weight="1000" letter-spacing="-6">LevelUp with Jai</text><text x="620" y="413" font-size="52" font-weight="900" letter-spacing="-.8" fill="${dark?'#D4DDD6':colors.muted}">Level up your career with Jai</text></g>`,true);
const files=[];
function save(name,data,purpose,extra={}){const p=resolve(out,name);mkdirSync(dirname(p),{recursive:true});writeFileSync(p,data);files.push({path:name,purpose,...extra,sha256:createHash('sha256').update(data).digest('hex')});}
async function bitmap(name,source,w,h,purpose,{alpha=true,...rest}={}){let pipeline=sharp(Buffer.from(source)).resize(w,h);if(!alpha)pipeline=pipeline.flatten({background:colors.cream}).removeAlpha();const data=await pipeline.png({compressionLevel:9}).toBuffer();save(name,data,purpose,{width:w,height:h,alpha,...rest});}
save('design/tokens.json',JSON.stringify({colors,typeFamily:'Nunito',weights:[900,1000],clearSpace:'at least one step thickness around the standalone mark',smallSize:'use symbol only; do not add the tagline to a profile icon'},null,2),'Reusable design tokens');
save('source/design-notes.md',`# Original identity source\n\nThe production symbol is an original two-path SVG authored for this project: a J-shaped base, deliberate ascending steps and a forward corner. It is not a traced bitmap and has no embedded raster image. Text uses bundled Nunito under the included SIL Open Font License.\n\nImage-generation exploration was used before production: an abstract rising ribbon / stepped J, forest green and burnt orange, no text. The generated exploration contained glow and soft gradients, so neither exploration raster was adopted. Production uses clean editable geometry and exactly typeset approved wording.\n\nPrimary wording: LevelUp with Jai\nTagline: Level up your career with Jai\n\nNo app screenshots, courses, ratings, deadline or outcome claims were created.\n`,'Creative provenance and source explanation');
save('source/mark.svg',mark(),'Original editable vector brand mark');
save('source/mark-forest.svg',mark(colors.forest,colors.forest),'Single-colour editable mark');
save('source/mark-ivory.svg',mark(colors.cream,colors.cream),'Single-colour editable inverse mark');
save('source/wordmark.svg',word(),'Editable typeset vector wordmark with embedded licensed Nunito');
save('source/wordmark-dark.svg',word(true),'Editable dark-background vector wordmark with embedded Nunito');
save('fonts/Nunito-OFL.txt',readFileSync(resolve(root,'node_modules/@fontsource/nunito/LICENSE'),'utf8').split('\n').map(s=>s.trimEnd()).join('\n'),'Nunito font licence');
save('fonts/Nunito-900.woff2',font,'Locally bundled font used by wordmark');
save('fonts/Nunito-1000.woff2',fontHeavy,'Locally bundled font used by wordmark');
await bitmap('logo/mark-transparent-2048.png',mark(),2048,2048,'Transparent high-resolution mark');
await bitmap('logo/mark-forest-1024.png',mark(colors.forest,colors.forest),1024,1024,'One-colour forest mark');
await bitmap('logo/mark-ivory-1024.png',mark(colors.cream,colors.cream),1024,1024,'One-colour ivory mark');
const icon=svg(512,512,`<rect width="512" height="512" fill="${colors.cream}"/><g transform="translate(4 0) scale(.94)">${paths()}</g>`);
await bitmap('play-store/app-icon-512.png',icon,512,512,'Google Play listing icon; full square, no baked mask/shadow',{alpha:true});
await bitmap('social/profile-1080.png',svg(1080,1080,`<rect width="1080" height="1080" fill="${colors.forest}"/><g transform="translate(45 111) scale(1.65)">${paths(colors.cream)}</g>`),1080,1080,'Instagram or social avatar; preview in a circular crop',{alpha:false});
for(const [density,size] of [['mdpi',48],['hdpi',72],['xhdpi',96],['xxhdpi',144],['xxxhdpi',192]])await bitmap(`android/res/mipmap-${density}/ic_launcher.png`,icon,size,size,'Legacy Android launcher icon',{alpha:true});
const adaptive=svg(432,432,`<g transform="translate(66 86) scale(.5)">${paths()}</g>`);
await bitmap('android/res/drawable-nodpi/ic_launcher_foreground.png',adaptive,432,432,'Adaptive launcher foreground; transparent safe zone');
save('android/res/mipmap-anydpi-v26/ic_launcher.xml','<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android"><background android:drawable="@color/brand_launcher_background"/><foreground android:drawable="@drawable/ic_launcher_foreground"/></adaptive-icon>\n','Android adaptive icon wiring');
save('android/res/values/brand_colors.xml','<?xml version="1.0" encoding="utf-8"?>\n<resources><color name="brand_launcher_background">#FFFDF7</color></resources>\n','Android launcher background');
// Typeset masters use the same local font files as Studio and await font readiness.
const browserRoot=resolve(root,'.chromium');const version=readdirSync(browserRoot).find(n=>n.startsWith('chromium_headless_shell-'));
const browser=await chromium.launch({executablePath:resolve(browserRoot,version,'chrome-headless-shell-linux64/chrome-headless-shell'),headless:true});
try{
 const page=await browser.newPage();
 async function typeAsset(name,source,w,h,purpose,alpha=true){await page.setViewportSize({width:w,height:h});await page.setContent(`<html><style>html,body{margin:0;width:100%;height:100%;overflow:hidden}${fontCss}</style><body>${source}</body></html>`);await page.evaluate(()=>document.fonts.ready);await page.evaluate(()=>Promise.all([900,1000].map(n=>document.fonts.load(n+' 72px Nunito'))));const png=await page.screenshot({omitBackground:alpha});let data=await sharp(png).png({compressionLevel:9}).toBuffer();if(!alpha)data=await sharp(data).flatten({background:colors.cream}).removeAlpha().png({compressionLevel:9}).toBuffer();save(name,data,purpose,{width:w,height:h,alpha});}
 await typeAsset('logo/wordmark-light-2000.png',word(),2000,640,'Transparent primary horizontal logo');
 await typeAsset('logo/wordmark-dark-2000.png',word(true),2000,640,'Horizontal logo on forest background',false);
 const feature=svg(1024,500,`<rect width="1024" height="500" fill="#F5E5CA"/><path d="M684 500V332H773V232H862V132H1024V500" fill="#173D35"/><path d="M773 332V232H862V132H1024V158H888V258H799V358H684V332" fill="#E66B35"/><g font-family="Nunito" fill="#173D35"><text x="74" y="192" font-size="72" font-weight="1000" letter-spacing="-2">LevelUp</text><text x="78" y="267" font-size="58" font-weight="900">with Jai</text><text x="78" y="346" font-size="28" font-weight="900">Level up your career with Jai</text></g>`,true);
 save('source/feature-graphic.svg',feature,'Editable feature graphic; branding, no fabricated app UI');
 await typeAsset('play-store/feature-graphic-1024x500.png',feature,1024,500,'Google Play feature graphic, RGB without alpha',false);
 const social=svg(1080,1080,`<rect width="1080" height="1080" fill="#173D35"/><g transform="translate(250 70) scale(1.1)">${paths(colors.cream)}</g><g font-family="Nunito" text-anchor="middle" fill="#FFFDF7"><text x="540" y="770" font-size="98" font-weight="1000" letter-spacing="-4">LevelUp with Jai</text><text x="540" y="860" font-size="40" font-weight="900">Level up your career with Jai</text></g>`,true);
 await typeAsset('social/brand-post-1080.png',social,1080,1080,'Square social brand introduction',false);
 const story=svg(1080,1920,`<rect width="1080" height="1920" fill="#173D35"/><g transform="translate(230 400) scale(1.18)">${paths(colors.cream)}</g><g font-family="Nunito" text-anchor="middle" fill="#FFFDF7"><text x="540" y="1110" font-size="100" font-weight="1000" letter-spacing="-4">LevelUp with Jai</text><text x="540" y="1215" font-size="41" font-weight="900">Level up your career with Jai</text></g><path d="M200 1370H880" stroke="#E66B35" stroke-width="8"/>`,true);
 await typeAsset('social/story-1080x1920.png',story,1080,1920,'Portrait social brand card with safe central placement',false);
}finally{await browser.close();}
const metadata={version:2,displayBrand:'LevelUp with Jai',tagline:'Level up your career with Jai',configuredAppName:'Level up with Jai',colors,
 typography:'Nunito 900 and 1000; SIL Open Font License included',productionSource:'Original authored SVG paths and typeset layouts. Image-generation ribbon exploration informed direction but is not used as production artwork.',sources:[{title:'Google Play preview assets',url:'https://support.google.com/googleplay/android-developer/answer/9866151?hl=en'},{title:'Google Play icon design specifications',url:'https://developer.android.com/distribute/google-play/resources/icon-design-specifications'}],checked:'2026-12-31',files};
writeFileSync(resolve(out,'manifest.json'),JSON.stringify(metadata,null,2)+'\n');
console.log('Prepared',files.length,'brand assets');
