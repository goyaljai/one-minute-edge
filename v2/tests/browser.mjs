import {strict as assert} from 'node:assert';
import {chromium} from 'playwright';
import {resolve} from 'node:path';
import {readdirSync} from 'node:fs';
import sharp from 'sharp';

const shell=readdirSync('.chromium').find(item=>item.startsWith('chromium_headless_shell-'));
const executablePath=resolve('.chromium',shell,'chrome-headless-shell-linux64/chrome-headless-shell');
const browser=await chromium.launch({executablePath,headless:true});
const base=process.env.TEST_ORIGIN;
if(!base.startsWith('http://127.0.0.1:'))throw Error('This test only targets the local test instance');
try{
  for (const width of [390,1366]){
    const ctx=await browser.newContext({viewport:{width,height:844},isMobile:width<500,hasTouch:width<500});
    const page=await ctx.newPage();
    page.setDefaultTimeout(7000);
    const check=async()=>assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
    const link=async name=>page.getByRole('link',{name}).first().click();
    const button=async name=>page.getByRole('button',{name}).first().click();
    const logo=page.getByRole('img',{name:'Current logo',exact:true});
    const upload=async (name,colour)=>{
      const buffer=await sharp({create:{width:800,height:800,channels:4,background:colour}}).png().toBuffer();
      await page.locator('input[type=file]').setInputFiles({name:'sample.png',mimeType:'image/png',buffer});
      await button(name);
      await page.waitForSelector('[role=status]');
      await page.waitForFunction(()=>document.querySelector('img[alt="Current logo"]')?.naturalWidth===640);
      await check();
      return logo.getAttribute('src');
    };
    await page.goto(base);
    await page.fill('[name=access]',process.env.TEST_LOGIN);
    await button('Sign in');
    assert.equal(await page.inputValue('[name=language]'),'hinglish');
    await link('How to use');
    await page.getByText('How to use Studio',{exact:true}).waitFor();
    await check();
    await link('My videos');
    await page.locator('#query').fill('test');
    await check();
    await link('New video');
    await link('Logo');
    await check();
    const saved=await upload('Save default logo','#ec6540');
    await link('Back to Studio');
    await page.fill('[name=title]','A queue under pressure');
    const listing='https://play.google.com/store/apps/details?id=org.example.education';
    await page.fill('[name=appName]','My sample');
    await page.fill('[name=storeUrl]',listing);
    await page.fill('[name=brief]','Compare slow and healthy consumers.');
    await button('Save draft');
    await check();
    const draft=page.url();
    assert.equal(await page.inputValue('[name=storeUrl]'),listing);
    assert.equal(await page.inputValue('[name=appName]'),'My sample');
    await link('Change this video');
    const different=await upload('Use for this video','#17736f');
    assert.notEqual(new URL(different,base).search,new URL(saved,base).search);
    await button('Restore Studio default');
    await page.waitForSelector('[role=status]');
    assert.equal(new URL(await logo.getAttribute('src'),base).search,new URL(saved,base).search);
    await link('Back to script');
    assert.equal(page.url(),draft);
    await check();
    await ctx.close();
    console.log(width+'px · owner login, default, override, reset, navigation and width OK');
  }
} finally {await browser.close();}
