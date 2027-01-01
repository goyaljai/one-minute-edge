// No secrets in process arguments, screenshots or test output.
import {strict as assert} from 'node:assert';
import {execFileSync} from 'node:child_process';
import {resolve} from 'node:path';
import {readdirSync} from 'node:fs';
import {chromium} from 'playwright';

const origin='https://'+process.env.PREVIEW_SITE;
const shell=readdirSync('.chromium').find(x=>x.startsWith('chromium_headless_shell-'));
const executablePath=resolve('.chromium',shell,'chrome-headless-shell-linux64/chrome-headless-shell');
const token=execFileSync('.venv/bin/python',['-B','-c',[
  'from app import preview_signer',
  'env=dict(line.strip().split("=",1) for line in open(".work/preview.env"))',
  'print(preview_signer(env["STUDIO_V3_SECRET"]).dumps(env["STUDIO_V3_PREVIEW"]))'
].join('\n')],{encoding:'utf8'}).trim();
const browser=await chromium.launch({executablePath,headless:true});
try{
  for(const [width,height] of [[390,844],[1366,860]]){
    const context=await browser.newContext({viewport:{width,height},isMobile:width<600,hasTouch:width<600});
    const page=await context.newPage();
    const paths=[];
    page.on('request',r=>paths.push(r.url()));
    const check=async()=>{
      assert(!(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)),'Horizontal overflow');
      assert.equal(await page.locator('form:not([action="/v3/logout"])').count(),0);
    };
    await page.goto(origin+'/v3/#preview='+token,{waitUntil:'commit'});
    await page.waitForURL('**/v3/jobs/*',{timeout:10000});
    await page.waitForSelector('h1');
    await check();
    const url=page.url();
    assert.equal((await context.request.get(origin+'/v3/owner/videos')).status(),401);
    assert.equal((await context.request.get(origin+'/v3/owner/api/allowance')).status(),401);
    if(process.argv.includes('--film')){
      await page.waitForSelector('video',{timeout:7000});
      const length=await page.locator('video').evaluate(async v=>{
        if(v.readyState<1)await new Promise((ok,fail)=>{
          v.addEventListener('loadedmetadata',ok,{once:true});
          v.addEventListener('error',()=>fail(Error('metadata failed')),{once:true});
          v.load();
        });
        await v.play();
        await new Promise((ok,fail)=>{
          v.addEventListener('seeked',ok,{once:true});
          v.addEventListener('error',()=>fail(Error('seek failed')),{once:true});
          v.currentTime=v.duration-3;
        });
        v.pause();
        return v.duration;
      });
      assert(length>0 && length<=75);
      const response=await context.request.get(url+'/video.mp4?download=1',{headers:{Range:'bytes=0-1023'}});
      assert.equal(response.status(),206);
      assert.match(response.headers()['content-disposition'],/attachment/);
      const links=await page.locator('.material a').evaluateAll(nodes=>nodes.map(a=>a.href));
      assert.equal(links.length,4);
      for(const path of links){
        const response=await context.request.get(path);
        assert.equal(response.status(),200);
        assert.match(response.headers()['content-disposition'],/attachment/);
      }
      console.log(width,'px: playback, seek to CTA, range requests and four downloads passed',length);
    }
    if(process.argv.includes('--motion')){
      assert.equal(await page.locator('a[href="/v3/motion/"]').count(),1);
      await context.clearCookies();
      const base=origin+'/v3/motion/';
      assert.equal((await context.request.get(base+'motion.mp4')).status(),401);
      assert.equal((await context.request.get(base+'still-1.png')).status(),401);
      await page.goto(base+'#preview='+token,{waitUntil:'commit'});
      await page.waitForSelector('#frames img',{timeout:12000});
      await page.waitForFunction(()=>document.querySelectorAll('#frames img').length===9 &&
        [...document.querySelectorAll('#frames img')].every(i=>i.naturalWidth===1080 && i.naturalHeight===1920));
      await check();
      assert.equal(page.url(),base);
      const info=await page.locator('video').evaluate(async v=>{
        await v.play();
        await new Promise((ok,fail)=>{
          v.addEventListener('seeked',ok,{once:true});
          v.addEventListener('error',()=>fail(Error('seek failed')),{once:true});
          v.currentTime=9.5;
        });
        v.pause();
        return [v.duration,v.videoWidth,v.videoHeight];
      });
      assert.deepEqual(info,[12,1080,1920]);
      const download=await context.request.get(base+'motion.mp4?download=1',{headers:{Range:'bytes=0-1023'}});
      assert.equal(download.status(),206);
      assert.match(download.headers()['content-disposition'],/attachment/);
      assert.equal((await context.request.get(base+'proof.json')).status(),404);
      await page.getByRole('link',{name:/Open the original/}).click();
      await page.waitForURL(url,{timeout:10000});
      console.log(width,'px: private direct link, 12s portrait playback, seek, download and nine full-res stills passed');
    }
    await page.getByRole('link',{name:'Artwork'}).click();
    await page.waitForSelector('article img');
    await page.waitForFunction(()=>[...document.images].every(img=>img.complete && img.naturalWidth>0));
    await check();
    await page.getByRole('link',{name:'Return to the video'}).click();
    await page.waitForURL(url,{timeout:10000});
    assert.equal(await page.locator('header > a').getAttribute('href'),'/v3/review/');
    assert(!paths.some(p=>p.startsWith(origin+'/v3/owner/')),'Unexpected owner navigation');
    assert(!paths.some(p=>p.includes(token) || !p.startsWith(origin+'/v3/')),'Unexpected network request');
    await page.getByRole('button',{name:'Sign out'}).click();
    await page.waitForSelector('input[type=password]');
    assert.equal((await context.request.get(url)).status(),401);
    console.log(width,'px: private access, artwork, no edit controls, prefix and logout passed');
    await context.close();
  }
} catch(error) {
  console.error(String(error).replaceAll(token,'[private]').slice(0,650));
  process.exitCode=1;
} finally {
  await browser.close();
}
