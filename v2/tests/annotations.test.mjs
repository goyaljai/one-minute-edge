import assert from 'node:assert/strict';
import test from 'node:test';
import {existsSync,readFileSync,readdirSync} from 'node:fs';
import {resolve} from 'node:path';
import {chromium} from 'playwright';

test('rendered annotation regressions at phone and full sizes, including exit fades', async()=>{
  const shell=existsSync('.chromium')&&readdirSync('.chromium').find(x=>x.startsWith('chromium_headless_shell-'));
  const executablePath=shell?resolve('.chromium',shell,'chrome-headless-shell-linux64/chrome-headless-shell'):undefined;
  const browser=await chromium.launch({executablePath,headless:true});
  try{
    const page=await browser.newPage();
    const font=readFileSync('node_modules/@fontsource/nunito/files/nunito-latin-900-normal.woff2').toString('base64');
    await page.setContent('<style>@font-face{font-family:Nunito;src:url(data:font/woff2;base64,'+font+');font-weight:900}text{font:900 33px Nunito;letter-spacing:-.025em;text-anchor:middle;dominant-baseline:central}path{stroke:#fec;stroke-width:7px;fill:none}</style><main/>');
    await page.addScriptTag({content:readFileSync('motion/annotations.mjs','utf8').replace('export function annotations','window.annotations=function')});
    await page.addScriptTag({content:readFileSync('motion/label.mjs','utf8').replace('export function fitLabel','window.fitLabel=function')});
    await page.evaluate(()=>document.fonts.load('900 33px Nunito'));
    for(const width of [360,1080]){
      for(const label of ['Naya token 1','Next token 3','Previously cached 2']){
        const check=await page.evaluate(({width,label})=>{
          const root=document.querySelector('main');root.style.width=width+'px';
          root.innerHTML='<svg width="100%" viewBox="0 0 960 600" data-annotations=""><text data-public="" x="38" y="184" style="font-size:34px;text-anchor:start" lengthAdjust="spacingAndGlyphs"></text><path data-connector="" d="M300 185H322"/></svg>';
          const el=root.querySelector('text');el.textContent=label;
          window.fitLabel(el,247,true);
          return {length:el.getComputedTextLength(),text:el.textContent,issues:window.annotations(root).issues};
        },{width,label});
        assert(check.length<=248);assert.equal(check.text,label);assert.deepEqual(check.issues,[]);
      }
      const read=(body,alpha=1)=>page.evaluate(({width,body,alpha})=>{
        const div=document.querySelector('main');
        div.style.width=width+'px';
        div.innerHTML='<svg width="100%" viewBox="0 0 960 600" data-annotations=""><g data-outgoing="" transform="translate(55 56) scale(.87)" opacity="'+alpha+'">'+body+'</g></svg>';
        return window.annotations(div);
      },{width,body,alpha});
      const branch='<path data-connector="" d="M210 482C264 482 253 298 320 298"/>';
      const tag=(x,y)=>'<text data-public="" x="'+x+'" y="'+y+'">AP_Motors</text>';
      assert.match((await read(branch+tag(330,399))).issues.join(),/connector across/);
      assert.deepEqual((await read(branch+tag(395,407))).issues,[]);
      const limit='<path data-connector="" d="M526 151L650 260H858"/>';
      assert.match((await read(limit+'<text data-public="" x="739" y="246">Available RAM</text>')).issues.join(),/connector across/);
      assert.deepEqual((await read(limit+'<text data-public="" x="739" y="339">Available RAM</text>')).issues,[]);
      const around='<path data-connector="" d="M30 30H800V570"/>';
      assert.deepEqual((await read(around+tag(360,330))).issues,[]);
      const binding=(scale,alpha,text)=>'<g data-part="activity" opacity="'+alpha+'" transform="translate(128 250) scale(1 '+scale+')">'+
        '<rect width="282" height="133"/></g><text data-public="" data-for="activity" opacity="'+text+'" x="625" y="290">Temporary</text>';
      assert.match((await read(binding(.012,1,1))).issues.join(),/without visible/);
      assert.match((await read(binding(1,.02,.3),.4)).issues.join(),/without visible/);
      assert.deepEqual((await read(binding(1,.5,.5),.4)).issues,[]);
      assert.deepEqual((await read(binding(.012,1,0))).issues,[]);
      assert.match((await read('<text data-for="no-object" x="200" y="50">Detached</text>')).issues.join(),/unresolved/);
    }
  }finally{await browser.close();}
});
