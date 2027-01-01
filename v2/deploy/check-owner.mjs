// Use a fresh one-use login and avoid logging private fragments.
import {chromium} from 'playwright';
import {execFileSync} from 'node:child_process';
import {strict as assert} from 'node:assert';
import {resolve} from 'node:path';
import {readFileSync,readdirSync} from 'node:fs';
import {createHash} from 'node:crypto';

const origin='https://'+process.env.PREVIEW_SITE;
const entry=origin+'/v3/';
const url=entry+'owner/';
const shell=readdirSync('.chromium').find(n=>n.startsWith('chromium_headless_shell-'));
const executablePath=resolve('.chromium',shell,'chrome-headless-shell-linux64/chrome-headless-shell');
const browser=await chromium.launch({executablePath,headless:true});
const code='from pairing import ticket;from config import Settings;print(ticket(Settings.load()))';
const job=process.argv[2];
assert.match(job,/^[a-f0-9]{32}$/);
const artifactDir=execFileSync('.venv/bin/python',['-B','-c',
 'import sys;from config import Settings;from promotion import promoted_edition;from jobs import lookup;c=Settings.load();print(promoted_edition(c,sys.argv[1]) or lookup(c,sys.argv[1]))',job],{encoding:'utf8'}).trim();
const secret=()=>execFileSync('.venv/bin/python',['-B','-c',code],{encoding:'utf8'}).trim();
let value='';
try{
 for(const width of [390,1366]){
   const context=await browser.newContext({viewport:{width,height:854},isMobile:width<600,hasTouch:width<600});
   const page=await context.newPage();
   page.setDefaultTimeout(12000);
   const seen=[];
   page.on('request',r=>seen.push(r.url()));
   const check=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   for(const path of ['videos','guide','library','api/allowance','jobs/'+job,'jobs/'+job+'/video.mp4']){
     assert.equal((await context.request.get(url+path)).status(),401);
   }
   value=secret();
   await page.goto(url+'#pair='+value,{waitUntil:'commit'});
   await page.getByRole('button',{name:'Create video'}).waitFor();
   await check();
   assert.equal(page.url(),url);
   const session=(await context.cookies(url)).find(c=>c.name==='edge_studio_v3_owner');
   assert(session?.secure && session.httpOnly && session.sameSite==='Strict' && session.path==='/v3/owner');
   assert.equal((await context.request.get(entry+'library')).status(),401);
   const meter=await context.request.get(url+'api/allowance');
   assert.equal(meter.status(),200);
   const usage=await meter.json();
   if(usage!==null){
     assert.deepEqual(Object.keys(usage).sort(),['checked','remaining','reset']);
     assert(Number.isInteger(usage.remaining) && usage.remaining>=0 && usage.remaining<=100);
   }
   await page.goto(entry,{waitUntil:'commit'});
   await page.getByRole('button',{name:'Create video'}).waitFor();
   assert.equal(page.url(),url);
   assert.deepEqual(await page.locator('[name=language] option').evaluateAll(nodes=>nodes.map(n=>n.value)),['hinglish','english']);
   assert.equal(await page.inputValue('[name=language]'),'hinglish');
   await page.selectOption('[name=language]','english');
   await page.getByRole('link',{name:'How to use'}).click();
   await page.locator('.help-list').waitFor();
   await check();
   await page.getByRole('link',{name:'My videos'}).first().click();
   await page.locator('#all-films').waitFor();
   await check();
   const entries=page.locator('#all-films .film-row');
   const size=await entries.count();
   assert(size>=1);
   assert(!(await page.locator('main').innerText()).includes('Studio tests'));
   await page.selectOption('#status','playable');
   const link=page.locator('#all-films a[href$="'+job+'"]');
   assert(await link.isVisible());
   const title=(await link.getAttribute('data-title'));
   await page.fill('#query',title);
   await page.selectOption('#language',await link.getAttribute('data-language'));
   await check();
   assert(await link.isVisible());
   console.log(width,'px ·',size,'videos, topic search, guide and filters passed');
   await link.click();
   await page.locator('video').waitFor();
   assert.equal(page.url(),url+'jobs/'+job);
   await check();
   const time=await page.locator('video').evaluate(async v=>{
      await v.play();
      await new Promise(ok=>{v.addEventListener('seeked',ok,{once:true});v.currentTime=v.duration-2;});
      v.pause();
      return v.duration;
   });
   assert(time>0&&time<=75);
   const part=await context.request.get(url+'jobs/'+job+'/video.mp4',{headers:{Range:'bytes=37-1125'}});
   assert.equal(part.status(),206);
   const film=readFileSync(resolve(artifactDir,'video.mp4'));
   assert.equal(part.headers()['content-range'],'bytes 37-1125/'+film.length);
   assert((await part.body()).equals(film.subarray(37,1126)));
   console.log(width,'px, session scope, owner entry, allowance privacy and byte-range playback passed');
   assert(await page.locator('.guide article').count()>2);
   for(const name of ['video.mp4','recording_script.md','post.txt','sources.json','captions.srt']){
     const link=url+'jobs/'+job+'/'+(name==='video.mp4'?name+'?download=1':'material/'+name);
     const response=await context.request.get(link);
     assert.equal(response.status(),200);
     assert.match(response.headers()['content-disposition'],/attachment/);
     const sum=x=>createHash('sha256').update(x).digest('hex');
     assert.equal(sum(await response.body()),sum(readFileSync(resolve(artifactDir,name))));
   }
   await page.getByRole('link',{name:'Artwork'}).click();
   await page.waitForSelector('article img');
   await check();
   await page.getByRole('button',{name:'Sign out'}).click();
   await page.waitForSelector('#sign-in');
   assert.equal((await context.request.get(url+'jobs/'+job)).status(),401);
   assert(!seen.some(p=>p.includes(value)||(!p.startsWith(url)&&![entry,entry+'start.js'].includes(p))));
   console.log(width,'px, owner access, playback, language switch, all five file hashes, layout and logout passed');
   await context.close();
 }
}catch(error){
  console.error(String(error).replaceAll(value,'[redacted]').slice(0,300));
  process.exitCode=1;
}finally{await browser.close();}
