import { chromium } from 'playwright'
import fs from 'node:fs'
const access=fs.readFileSync(process.env.STUDIO_ACCESS_FILE||'/var/lib/edge-studio/access','utf8').trim()
const host=process.env.STUDIO_URL
if(!host?.startsWith('https://')||!host.endsWith('/')) throw Error('Set STUDIO_URL to the HTTPS studio URL with a trailing slash')
const browser=await chromium.launch({executablePath:process.env.STUDIO_CHROMIUM||'./chromium/chrome-headless-shell'})
const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true})
page.on('pageerror', e=>console.log(e.message))
try{
  await page.goto(host+'#'+access)
  await page.waitForSelector('.online')
  await page.screenshot({path:'/tmp/edge-mobile.png',fullPage:true})
  console.log('Mobile width',await page.evaluate(()=>document.documentElement.scrollWidth))
  await page.setViewportSize({width:1440,height:900})
  await page.screenshot({path:'/tmp/edge-desktop.png',fullPage:true})
  if(process.argv[2]==='create'){
    await page.fill('#topic',process.env.STUDIO_TOPIC||`Every Android engineer building an on-device AI feature should know this distinction. Open on a developer whose small language model fits on a phone but still keeps users waiting. Make the first five seconds a sharp question about that delay. Teach what QLoRA actually does: train small adapters while the quantized base stays frozen. Make clear that this is a fine-tuning technique and does not guarantee faster Android inference. Use the phone and a timer as visual anchors. End with one test on real hardware: measure time to first token for the same prompt and check answer quality. Use a friendly, plain-English voice. Keep the CTA short. Choose a punchy title and explain technical terms in context. Use the full phrase “small language model” and speak QLoRA as “Q Laura”.`)
    console.log('Voice',await page.inputValue('#voice'))
    await page.click('button[type=submit]')
    await page.waitForURL(/run=/)
    console.log('Started',page.url())
    fs.writeFileSync(process.env.STUDIO_TEST_PATH||'/tmp/edge-run-id',new URL(page.url()).searchParams.get('run'))
  }
  if(process.argv[2]==='progress'){
    await page.setViewportSize({width:390,height:844})
    await page.goto(host+'?run='+(process.env.STUDIO_TEST_ID||fs.readFileSync('/tmp/edge-run-id','utf8')))
    await page.waitForSelector('.agent-view')
    console.log('Production',await page.locator('progress').getAttribute('value'))
    await page.locator('.agent-view').screenshot({path:'/tmp/edge-agents.png'})
    console.log('Video page width',await page.evaluate(()=>document.documentElement.scrollWidth))
  }
  if(process.argv[2]==='review'){
    await page.setViewportSize({width:390,height:844})
    await page.goto(host+'?run='+(process.env.STUDIO_TEST_ID||fs.readFileSync('/tmp/edge-run-id','utf8')))
    await page.waitForSelector('video')
    await page.locator('video').evaluate(v=>v.play())
    await page.waitForTimeout(1500)
    console.log('Playback',await page.locator('video').evaluate(v=>[v.currentTime,v.duration,v.videoWidth,v.videoHeight]))
    await page.screenshot({path:'/tmp/edge-review.png',fullPage:true})
    await page.locator('video').evaluate(v=>new Promise((resolve,reject)=>{
      v.onended=resolve
      v.onerror=reject
      v.playbackRate=2
    }))
    console.log('Playback ended',await page.locator('video').evaluate(v=>[v.ended,v.currentTime]))
    const media=await page.locator('a[download]').evaluateAll(links=>links.map(a=>a.href.split('?')[0]))
    for(const url of media){
      const response=await page.request.get(url)
      console.log('Media bytes',response.status(),(await response.body()).length)
    }
  }
}finally{await browser.close()}
