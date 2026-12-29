const $=s=>document.querySelector(s)
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const labels={intake:'Topic owner',research:'Researcher',audience:'Audience strategist',writer:'Scriptwriter',feed:'First impression',critic:'Script critic',narration:'Spoken answer',audio:'Narration',director:'Creative director',artist:'3D artist',editor:'Board review',render:'Animation & edit',review:'Reviewer',comparison:'Cut selection',listening:'Audio review'}
const statuses={queued:'Queued',running:'In production',needs_user_input:'Your input needed',failed:'Interrupted',quality_blocked:'Draft',needs_visual_review:'Ready for playback',approved:'Approved',superseded:'Replaced'}
const url=new URL(location.href)
const id=url.searchParams.get('run')
const library=url.searchParams.has('runs')
const guide=url.searchParams.has('guide')&&!library&&!id
let current, timer, chosen
function fail(e){$('#error').textContent=e.message;$('#error').hidden=false}
function showCodexUsage(info){
  const box=$('#codex-budget'),value=$('#codex-remaining'),reset=$('#codex-reset')
  if(info?.status==='ready'&&Number.isInteger(info.remainingPercent)){
    const remaining=Math.max(0,Math.min(100,info.remainingPercent))
    box.dataset.state=remaining<=15?'low':'ready'
    value.textContent=remaining+'% left'
    const date=info.resetsAt?new Date(info.resetsAt*1000):null
    reset.textContent=date&&!Number.isNaN(date.getTime())?'Resets '+date.toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'Reset time unavailable'
    box.title='Codex account weekly allowance. '+reset.textContent+'. Refreshed every two minutes.'
  }else{
    box.dataset.state='unavailable'
    value.textContent='Unavailable'
    reset.textContent='Check Codex usage'
    box.title='Codex did not return a current weekly allowance. Check ChatGPT Settings → Usage.'
  }
}
async function refreshCodexUsage(){
  try{showCodexUsage(await request('api/codex-usage'))}
  catch{showCodexUsage({status:'unavailable'})}
}
async function request(endpoint,body){
  const r=await fetch(endpoint,{method:body?'POST':'GET',body,headers:{'X-Studio':'1'}})
  if(!r.ok){
    const detail=(await r.clone().json().catch(()=>null))?.error
    throw Error(detail||({401:'Open your private studio link to continue.',403:'This link has expired. Open your private studio link again.',404:'This run is no longer available.',413:'The upload is too large.',429:'The production queue is full.',400:'Check the topic, fields and attachments.'})[r.status]||'The studio returned an error. Try again.')
  }
  return r.json()
}
$('#options').onclick=()=>{
  $('#advanced').hidden=!$('#advanced').hidden
  $('#options').setAttribute('aria-expanded',!$('#advanced').hidden)
}
$('#listen').onclick=()=>$('#sample').paused?$('#sample').play():$('#sample').pause()
$('#sample').onplay=()=>$('.sound').textContent='Ⅱ'
$('#sample').onpause=()=>$('.sound').textContent='▶'
let voiceState
function setLanguage(value){
  if(value==='english')$('#voice-production').checked=false
  const comparison=$('#voice-production')?.checked
  $('#voice-preferences').hidden=!comparison
  const choice={
    english:['english','eric','US English · Eric','static/voice.mp3'],
    hinglish:['hinglish','indic','Hinglish · IndicF5',comparison?'api/voice/compare/indic':'api/voice/sample'],
    rohit:['hinglish','rohit','Hinglish · Rohit',comparison?'api/voice/compare/rohit':'api/parler/sample']
  }[value]
  $('#language').value=choice[0]
  $('#voice').value=choice[1]
  $('#voice-name').textContent=choice[2]
  $('#voice-done').textContent='Use '+choice[2]
  $('#sample').src=choice[3]
  $('#mixed-sample').src=choice[3]
  for(const name of ['english','hinglish','rohit']) $('#'+name).classList.toggle('selected',name===value)
}
async function voiceStatus(){
  voiceState=await request('api/voice')
  const ready=voiceState.status==='ready'
  const loading=voiceState.status==='loading'
  $('#voice-setup').hidden=ready||loading
  $('#voice-message').textContent=loading?'Downloading IndicF5 and testing the CPU voice. This can take a few minutes.':voiceState.message||''
  if(ready) $('#voice-message').textContent='Play the selected voice before you start.'
  if(!ready&&$('#voice').value==='indic')setLanguage('english')
  if(loading)setTimeout(()=>voiceStatus().catch(fail),5000)
}
$('#voice-settings').onclick=()=>{
  $('#sample').pause()
  $('#voice-dialog').showModal()
  parlerStatus().catch(fail)
}
$('#voice-dialog').onclose=()=>$('#mixed-sample').pause()
$('#close-voice').onclick=()=>$('#voice-dialog').close()
$('#voice-done').onclick=()=>$('#voice-dialog').close()
$('#english').onclick=()=>setLanguage('english')
$('#rohit').onclick=()=>setLanguage('rohit')
$('#close-parler').onclick=()=>$('#parler-dialog').close()
$('#parler-ready').onclick=()=>{
  setLanguage('rohit')
  $('#parler-dialog').close()
  $('#voice-dialog').showModal()
}
async function parlerStatus(){
  const status=await request('api/parler')
  const ready=status.status==='ready'
  const loading=status.status==='loading'
  $('#rohit').hidden=!ready
  $('#parler-form').hidden=loading||ready
  $('#parler-ready').hidden=!ready
  $('#parler-message').textContent=status.message||'The model download is about 3.5 GiB. The token is used for this download only.'
  if(loading)setTimeout(()=>parlerStatus().catch(fail),5000)
  if(!ready&&$('#voice').value==='rohit')setLanguage('english')
}
$('#parler-form').onsubmit=async e=>{
  e.preventDefault()
  const form=e.target
  const data=new FormData(form)
  form.reset()
  form.querySelector('button').disabled=true
  try{
    await request('api/parler',data)
    await parlerStatus()
  }catch(error){$('#parler-message').textContent=error.message}
  finally{form.querySelector('button').disabled=false}
}
$('#hinglish').onclick=()=>{
  if(voiceState?.status==='ready')setLanguage('hinglish')
  else $('#voice-form input').focus()
}
$('#voice-form').onsubmit=async e=>{
  e.preventDefault()
  const form=e.target
  const data=new FormData(form)
  form.reset()
  form.querySelector('button').disabled=true
  try{
    await request('api/voice',data)
    await voiceStatus()
    if(voiceState.status==='ready')setLanguage('hinglish')
  }catch(error){$('#voice-message').textContent=error.message}
  finally{form.querySelector('button').disabled=false}
}
$('#topic').oninput=()=>$('#chars').textContent=$('#topic').value.length+' / 4,000'
$('#voice-production').onchange=e=>{
  if(e.target.checked&&$('#voice').value==='eric')setLanguage($('#rohit').hidden?'hinglish':'rohit')
  else setLanguage($('#voice').value==='indic'?'hinglish':$('#voice').value==='rohit'?'rohit':'english')
}
$('#runs').onclick=()=>location.assign('?runs')
let storeReady
function loadStoreDefaults(){return request('api/store-settings').then(settings=>{
  for(const key of ['app','store_url']){
    const input=$('#brief').elements[key]
    if(!input.value) input.value=settings[key]
  }
})}
$('#brief').onsubmit=async e=>{
  e.preventDefault()
  const submit=e.target.querySelector('[type=submit]')
  submit.disabled=true
  try{
    await storeReady
    const data=new FormData(e.target)
    if(data.get('language')!=='hinglish')data.delete('voice_production')
    if(!data.has('voice_production')){
      data.delete('voice_profile')
      data.delete('pronunciation')
    }
    const run=await request('api/jobs',data)
    location.assign('?run='+run.id)
  }catch(e){fail(e);submit.disabled=false}
}
$('#script-language').onchange=e=>setLanguage(e.target.value==='hinglish'?'rohit':'english')
async function action(name,body={}){
  try{
    const result=await request('api/jobs/'+id+'/'+name,JSON.stringify(body))
    if(['improve','opening','remake','visual','silent'].includes(name)) return location.assign('?run='+result.id)
    if(name==='delete') location.assign('./')
    else location.reload()
  }catch(e){fail(e)}
}
function briefTitle(j){
  const line=j.topic.split(/\r?\n/)[0].trim()
  const first=line.length<=96?line:(line.match(/^.*?[.!?](?=\s|$)/)?.[0]||line)
  return first.length<=96?first:first.slice(0,94).replace(/\s+\S*$/,'')+'…'
}
function episodeTitle(j){
  // The original brief is the promise; a generated example is the opening.
  if(j.topic?.split(/\r?\n/)[0].trim().length<=96)return briefTitle(j)
  const heading=j.timed_out?null:j.story?.title||j.title
  return heading&&heading.length<=65?heading:briefTitle(j)
}
function videoOpening(j){return (j.story?.title||j.title||'').trim()}
function rows(jobs){
  return jobs.map(j=>{
    const title=episodeTitle(j)
    const brief=briefTitle(j)
    const opening=videoOpening(j)
    const original=opening&&opening!==title?'<small>Video opening: '+esc(opening)+'</small>':
      title===brief?'':'<small>Original topic: '+esc(brief)+'</small>'
    const englishRemake=j.active_language==='english'&&j.language==='hinglish'
    const status=englishRemake?(j.active_status==='queued'?'English queued':'English in production'):j.active_revision?(j.active_status==='queued'?'Revision queued':'Revising'):statuses[j.status]
    return '<a class="row" href="?run='+j.id+'"><strong>'+esc(title)+original+'</strong><span class="tag">'+status+'</span><span>›</span></a>'
  }).join('')
}
function clock(){
  if(!current)return
  const start=current.production_started||current.created
  const end=current.resume_at||(['running','queued'].includes(current.status)?Date.now()/1000:current.updated)
  const seconds=Math.max(0,Math.floor(end-start))
  $('#elapsed').textContent=Math.floor(seconds/60)+'m '+seconds%60+'s'
}
function blockedStatus(status){
  return ['quality_blocked','failed'].includes(status)
}
function agents(j){
  const steps=Object.entries(labels).filter(([key])=>!['feed','comparison','narration','listening'].includes(key)||j.history.some(s=>s.role===key))
  const index=steps.findIndex(([key])=>key===(j.stage==='board'?'editor':j.stage))
  const complete=!!j.winner && ['approved','needs_visual_review'].includes(j.status)
  const completed=complete?steps.length:Math.max(index,0)
  const percent=Math.round(completed/steps.length*100)
  const waiting=j.status==='needs_user_input'
  const blocked=['quality_blocked','failed'].includes(j.status)
  const active=complete?statuses[j.status]:j.status==='queued'?'Waiting for a production slot':waiting?'Waiting on you':blocked?'Stopped at '+labels[j.stage]:labels[j.stage]||'Board repair'
  const work=steps.map(([key,value],n)=>{
    const done=n<completed
    const running=n===index&&!complete
    const state=done?'done':running?(blocked?'blocked':waiting?'waiting':'current'):'pending'
    const label=done?'Done':running?(blocked?'Blocked':waiting?'Your input':j.status==='queued'?'Queued':'Working'):'Waiting'
    return '<div class="agent '+state+'"><span class="agent-icon">'+(done?'✓':String(n+1).padStart(2,'0'))+'</span><div><strong>'+value+'</strong>'+(running?'<small>'+esc(j.message)+'</small>':'')+'</div><span class="agent-label">'+label+'</span></div>'
  }).join('')
  return '<div class="card agent-view"><div class="agent-heading"><h2>Production team</h2><strong>'+percent+'%</strong></div><progress max="100" value="'+percent+'" aria-label="Completed production stages"></progress><div class="agent-info"><span>'+esc(active)+'</span><span>'+completed+' of '+steps.length+' stages</span></div><details class="activity"><summary>View production team</summary><div class="agents">'+work+'</div></details></div>'
}
function draftWarning(j){
  const review=j.comparison||j.review
  if(j.status!=='quality_blocked'||!j.files['cut'+(j.winner||1)+'.mp4']) return esc(j.message)
  const critical=f=>/^(blocker|block|blocking|major|critical)$/i.test(f.severity)
  const speech=(j.speech?.findings||[]).filter(critical)
  const rejected=(j.rejected_repair?.findings||[]).filter(critical)
  const audio=review?.soundtrack
  const gaps=(audio?.silences||[]).map(([start,end])=>({timestamp:start+'–'+end+'s',evidence:'A long pause interrupts the narration.'}))
  if(audio?.clipped_samples)gaps.push({evidence:'Audio peaks clipped in the exported video.'})
  const findings=[...rejected,...speech,...(j.listening?.defects||[]),...(review?.defects||[]),...(review?.findings||[]),...gaps]
  const reason=rejected.length?'The rewrite failed review. This video uses the earlier recording.':
    speech.length||j.listening?.approved===false?'The voice check could not confirm a key phrase.':
    esc(findings[0]?.evidence||findings[0]?.observation||'The last review found a problem with this cut.')
  const low=Object.entries(review?.scores||{}).filter(([,score])=>score<4)
  const ratings=low.map(([key,score])=>esc(key)+' '+esc(score)+'/5').join(' · ')
  const notes=(rejected.length||speech.length||j.listening?.approved===false?findings:findings.slice(1)).map(f=>'<p><strong>'+esc(f.timestamp||f.line||'')+'</strong> '+esc(f.evidence||f)+'</p>').join('')
  const summary=notes?'<details><summary>Other findings</summary>'+notes+'</details>':''
  const repair=j.revision_status==='needs_visual_review'||j.revision_status==='approved'?'Corrected video ready':j.revision_message?'Studio is fixing this automatically.':j.revision?'See the latest review':''
  if(repair)return '<strong>'+repair+'</strong><p>'+esc(j.revision_message||'The original draft remains available.')+'</p>'
  return '<strong>Draft · check before publishing</strong><p>'+reason+(ratings?' '+ratings+' (minimum 4/5).':'')+'</p>'+summary
}
function render(j){
  const story=j.story
  const files=j.files
  const hasCut=!!files['cut'+(j.winner||1)+'.mp4']
  const done=['approved','needs_visual_review','quality_blocked','failed','superseded'].includes(j.status)
  const title=episodeTitle(j)
  const warn=['quality_blocked','failed'].includes(j.status)
  const followup=j.latest_revision||j.revision||j.remake
  const repaired=['approved','needs_visual_review'].includes(j.revision_status)
  const next=followup?'<a class="next-cut" href="?run='+esc(followup)+'">'+(repaired?'Watch corrected video':j.remake?'View remake':j.revision_message?'Track repair':'View latest cut')+'</a>':''
  const role=j.status==='queued'?'In queue':labels[j.stage]||'Preparing the video'
  const source=j.source?'<a class="original" href="?run='+esc(j.source)+'">Original video</a>':''
  const opening=videoOpening(j)
  $('#summary').innerHTML='<div class="tools"><a href="./">← New episode</a><span class="tag">'+statuses[j.status]+'</span>'+source+'</div><h1>'+esc(title)+'</h1>'+(opening&&opening!==title?'<p class="muted">Video opening: '+esc(opening)+'</p>':'')+(j.scope_notice?'<p class="production-note">'+esc(j.scope_notice)+'</p>':'')+'<p>'+esc(role)+' · <span id="elapsed"></span> · Updated '+new Date(j.updated*1000).toLocaleTimeString()+'</p>'+(warn?'<div class="warn">'+draftWarning(j)+'</div>':'')
  clock()
  let panel=done&&!hasCut?next:''
  if(!done&&!j.questions.length){
    const messages={intake:'Understanding your topic',research:'Checking the facts',audience:'Choosing an angle',writer:'Writing the opening and script',feed:'Testing the first impression',critic:'Checking the story',narration:'Checking the spoken explanation',audio:j.message,director:'Planning the scenes',artist:'Preparing the animation',editor:'Checking the visuals',render:j.message,review:'Reviewing the video',comparison:'Comparing the cuts',listening:'Checking the final audio'}
    panel='<p class="production-note" role="status">'+esc(j.status==='queued'?'Waiting for the next production slot':messages[j.stage]||j.message)+'</p>'
  }
  if(j.questions.length){
    panel='<form id="answers" class="card"><h2>One detail before we continue</h2>'+j.questions.map((q,i)=>'<label>'+esc(labels[q.role])+' · '+esc(q.question)+'<small>'+esc(q.why_material)+'</small><textarea rows="2" name="'+i+'" maxlength="1000" required></textarea></label>').join('')+'<button class="primary">Continue production</button></form>'
  }
  const download=(name,text)=>files[name]?'<a href="'+esc(files[name])+'?download=1" download>'+text+'</a>':''
  if(hasCut&&done){
    chosen=chosen||j.winner||1
    const cut='cut'+chosen+'.mp4'
    if(next) panel+=next
    const cuts=[1,2,3].filter(n=>files['cut'+n+'.mp4'])
    const choices=cuts.length>1?'<div class="tools">'+cuts.map(n=>'<button data-cut="'+n+'" class="'+(n===chosen?'selected':'')+'">Cut '+n+(n===j.winner&&j.status!=='quality_blocked'?' · Best':'')+'</button>').join('')+'</div>':''
    panel+='<div class="card player">'+choices+'<video playsinline controls preload="metadata" src="'+esc(files[cut])+'"></video><div class="tools">'+download(cut,j.status==='quality_blocked'||chosen!==j.winner?'Download cut '+chosen:'Download MP4')+source+(j.story?.store_url?' <a href="'+esc(j.story.store_url)+'" target="_blank" rel="noopener">Google Play listing</a>':'')+'</div>'
    panel+='</div>'
    if(j.silent&&files['recording-guide.txt'])panel+='<div class="card"><h3>Record your voice</h3><p>Read the captions at a natural pace. The scene timings in this guide are approximate.</p>'+download('recording-guide.txt','Download recording guide')+'</div>'
  }else{
    panel+=agents(j)
  }
  if(done&&!hasCut&&files['performance.mp4']) panel+='<div class="card"><h3>Opening test</h3><video controls playsinline preload="metadata" src="'+esc(files['performance.mp4'])+'"></video></div>'
  const narration=chosen===3&&files['narration3.mp3']?'narration3.mp3':'narration.mp3'
  if(files[narration]) panel+='<details class="card"><summary>Narration</summary><audio controls preload="none" src="'+esc(files[narration])+'"></audio><div class="tools">'+download(narration,'Download MP3')+'</div></details>'
  if(j.voice_production){
    const voice=j.voice_production
    const lines=voice.sections.map(item=>{
      const waveform=item.metrics.waveform.map((n,i)=>'<rect x="'+i+'" y="'+(20-19*n)+'" width=".76" height="'+Math.max(1,38*n)+'" fill="#5ad4bb"/>').join('')
      return '<details class="voice-line"><summary>'+esc(item.display_text)+'</summary><p lang="hi">'+esc(item.spoken_text)+'</p><svg viewBox="0 0 96 40" width="100%" height="48" aria-label="Audio waveform">'+waveform+'</svg><audio controls preload="none" src="'+esc(files[item.raw])+'"></audio><small>'+esc(item.metrics.duration)+'s · '+esc(item.direction)+'</small></details>'
    }).join('')
    panel+='<details class="card"><summary>Voice production · '+esc(voice.narrator.name)+'</summary><p>Mastered narration</p><audio controls preload="none" src="'+esc(files['master.wav'])+'"></audio>'+lines+'</details>'
  }
  if(j.visual_plan){
    if(!j.silent&&j.story)panel+='<button id="silent-export" class="primary">Create slower silent version</button>'
    const plans=j.visual_plan.scenes.map((scene,index)=>{
      const options=Object.entries({studio:'Editorial studio',lab:'Engineering lab',workspace:'Developer workspace',stage:'Presentation stage'})
        .map(([key,label])=>'<option value="'+key+'" '+(scene.environment===key?'selected':'')+'>'+label+'</option>').join('')
      const actor=scene.character?'Bit · '+scene.character.position:'No presenter'
      return '<div class="visual-scene"><strong>'+esc(scene.title)+'</strong><p>'+esc(scene.reason)+'</p><small>'+esc(actor+' · '+(scene.diagram?.type||'Title')+' · '+scene.camera)+'</small><select aria-label="Background for '+esc(scene.title)+'" name="'+index+'">'+options+'</select></div>'
    }).join('')
    panel+='<details class="card"><summary>Visual plan · '+j.visual_plan.scenes.length+' scenes</summary><form id="visual-plan">'+plans+(done?'<button class="primary">Render new version</button>':'')+'</form></details>'
    if(done&&hasCut&&j.speech?.verified)panel+='<button id="restage">Refresh the visual direction</button>'
    if(j.visual_plan.productionVersion===2)panel+='<p class="muted">Studio v2 · directed motion and presentation</p>'
    else if(done&&hasCut&&j.visual==='reel'&&j.speech?.verified&&!followup)panel+='<button id="upgrade-v2">Create Studio v2 version</button>'
    if(done&&hasCut&&j.visual==='reel'&&j.speech?.verified&&!warn&&!followup)panel+='<button id="refresh-theme">Match the opening to this topic</button>'
    if(done&&hasCut&&j.visual==='reel'&&j.story?.discovery&&j.speech?.verified&&!j.visual_plan.scenes[0]?.openingPlate&&!warn&&!followup)panel+='<button id="opening-plate">Create title-only opening</button>'
    if(done&&hasCut&&j.speech?.verified&&!warn&&!followup)panel+='<details class="card"><summary>Refine a scene</summary><form id="scene-notes"><label>What should change on screen?<textarea name="notes" rows="3" required maxlength="1200" placeholder="Describe the scene and what is unclear."></textarea></label><button class="primary">Revise visuals with this voice</button></form></details>'
    if(files['contact.jpg'])panel+='<a href="'+esc(files['contact.jpg'])+'" target="_blank" rel="noreferrer">View scene contact sheet</a>'
    if(files['opening.jpg'])panel+='<a href="'+esc(files['opening.jpg'])+'" target="_blank" rel="noreferrer">First five seconds</a>'
    if(done&&!j.remake)panel+='<details class="card"><summary>Remake from the brief</summary><form id="remake-form"><label>Feedback<textarea maxlength="1200" name="notes" rows="3" placeholder="What should the viewer understand sooner?"></textarea></label>'+(j.language==='hinglish'?'<label><input type="checkbox" name="english">Remake in US English with Eric</label>':'')+'<button class="primary">Remake episode</button></form></details>'
  }else if(done&&hasCut){
    panel+='<div class="tools"><button id="editorial">Create a landscape version</button><button id="reel">Create a Reel</button></div>'
  }
  if(j.latest_episode){
    const latest=j.latest_episode
    const key='cut'+(latest.winner||1)+'.mp4'
    const file=latest.files?.[key]||latest.files?.['cut1.mp4']
    if(file){
      const draft=latest.status==='quality_blocked'||latest.status==='failed'
      const pending=latest.pending_status
      panel='<div class="card player latest-version"><div class="tools"><h2>'+(pending?'Latest playable version':'Latest version')+'</h2><span class="tag">'+esc(statuses[latest.status]||latest.status)+'</span></div>'+
        (pending?'<p>'+(['failed','quality_blocked'].includes(pending)?'A newer repair could not render. This is the last playable draft.':'A newer repair is in progress. This version remains available.')+'</p>':draft?'<p>Review this draft before publishing.</p>':'')+
        '<video playsinline controls preload="metadata" src="'+esc(file)+'"></video><div class="tools"><a href="'+esc(file)+'?download=1" download>Download this MP4</a><a href="?run='+esc(latest.id)+'">Open version details</a></div></div>'+panel
    }
  }
  $('#preview').innerHTML=panel
  if(j.status==='queued'){
    const controls=document.createElement('div')
    controls.className='tools'
    const priority=document.createElement('button')
    priority.textContent=j.focus_rank?'Use normal queue order':'Run next'
    priority.onclick=()=>{priority.disabled=true;action('priority',{rank:j.focus_rank?0:1})}
    controls.append(priority)
    $('#preview').append(controls)
  }
  if($('#remake-form'))$('#remake-form').onsubmit=e=>{
    e.preventDefault()
    e.target.querySelector('button').disabled=true
    action('remake',{notes:e.target.elements.notes.value,language:e.target.elements.english?.checked?'english':undefined})
  }
  if($('#editorial'))$('#editorial').onclick=()=>action('visual')
  if($('#reel'))$('#reel').onclick=()=>action('visual',{format:'reel'})
  if($('#silent-export'))$('#silent-export').onclick=()=>{
    $('#silent-export').disabled=true
    action('silent')
  }
  if($('#refresh-theme'))$('#refresh-theme').onclick=()=>{
    $('#refresh-theme').disabled=true
    action('visual',{refresh_theme:true})
  }
  if($('#opening-plate'))$('#opening-plate').onclick=()=>{
    $('#opening-plate').disabled=true
    action('visual',{opening_plate:true})
  }
  if($('#restage'))$('#restage').onclick=()=>{
    $('#restage').disabled=true
    action('visual',{restage:true,presenter:'mixed'})
  }
  if($('#scene-notes')) $('#scene-notes').onsubmit=e=>{
    e.preventDefault()
    const notes=e.target.elements.notes.value.trim()
    if(notes)action('visual',{notes})
  }
  if($('#visual-plan')) $('#visual-plan').onsubmit=e=>{
    e.preventDefault()
    if(done)action('visual',{environments:Object.fromEntries(new FormData(e.target))})
  }
  if($('#answers')) $('#answers').onsubmit=e=>{
    e.preventDefault()
    action('answer',Object.fromEntries(j.questions.map((q,i)=>[q.question,e.target.elements[i].value])))
  }
  if($('#approve')) $('#approve').onclick=()=>action('approve')
  if($('#upgrade-v2')) $('#upgrade-v2').onclick=()=>action('visual',{production_version:2})
  document.querySelectorAll('[data-cut]').forEach(b=>b.onclick=()=>{chosen=Number(b.dataset.cut);render(j)})
  let details=hasCut&&done?agents(j):''
  if(j.review){
    const report=j.comparison||j.review
    const notes=report.findings??(Array.isArray(report.evidence)?report.evidence:Object.entries(report.evidence||{}).map(([key,value])=>({timestamp:key.replaceAll('_',' '),observation:value})))
    const scorecard=Object.entries(report.scores||{}).map(([k,v])=>'<div><span>'+esc(k)+'</span><strong>'+esc(v)+' / 5</strong></div>').join('')
    const findings=notes.map(n=>'<p><strong>'+esc(n.timestamp||'')+'</strong> '+esc(n.observation||n.evidence||n)+'</p>').join('')
    const selected=(report.defects||[]).filter(d=>(!d.version||d.version===j.winner)&&(!d.versions||d.versions.includes(j.winner)))
    const defects=selected.length?'<details><summary>Selected cut notes</summary>'+selected.map(d=>'<p>'+esc(d.timestamp||d.severity||'')+' · '+esc(d.evidence||'')+' '+esc(d.repair||'')+'</p>').join('')+'</details>':''
    if(j.verification) details+='<details class="card"><summary>Independent check of selected cut</summary><p>'+esc(j.verification.remaining_caveat||'')+'</p></details>'
    const original=j.review.defects||j.review.findings
    if(j.comparison && original?.length) details+='<details class="card"><summary>First cut feedback</summary>'+original.map(d=>'<p>'+esc(d.timestamp)+' · '+esc(d.evidence)+' '+esc(d.repair)+'</p>').join('')+'</details>'
    const checks=(report.checked_shots||[]).filter(s=>s.evidence).map(s=>'<p>'+esc(s.evidence)+'</p>').join('')
    const verdict=report.approved===true?'Passed':report.approved===false?'Needs changes':''
    const title=j.winner?'Studio review · Cut '+j.winner:'Studio review'
    const notesBody=(report.remaining_caveat?'<p>'+esc(report.remaining_caveat)+'</p>':'')+findings+checks
    details+='<div class="card"><h2>'+title+'</h2><p>'+esc(verdict)+(j.score?' · '+j.score.toFixed(1)+' / 5':'')+'</p><div class="scorecard">'+scorecard+'</div>'+(notesBody?'<details><summary>Reviewer notes</summary>'+notesBody+'</details>':'')+defects+'</div>'
  }
  details+='<details class="card"><summary>Creative brief</summary><p>'+esc(j.topic)+'</p></details>'
  const boardFile=files['board'+(j.winner||1)+'.png']||files['board1.png']
  if(story) details+='<div class="card"><h2>Script & storyboard</h2>'+story.beats.map((b,i)=>'<details '+(i===0?'open':'')+'><summary>'+(i+1)+' · '+esc(b.screen)+'</summary><p>'+esc(b.text)+'</p><small>'+esc(b.direction?.bit_action)+' · '+esc(b.label)+'</small></details>').join('')+(boardFile?'<a target="_blank" href="'+esc(boardFile)+'">Open the contact sheet</a>':'')+'</div>'
  if(j.research)details+='<div class="card"><h2>Source notes</h2>'+j.research.claims.map(c=>'<details><summary>'+esc(c.claim)+'</summary><p>'+esc(c.support_location)+'</p><p>'+esc(c.caveat)+'</p>'+(c.url.startsWith('https://')?'<a rel="noreferrer" target="_blank" href="'+esc(c.url)+'">'+esc(c.source_title)+'</a>':esc(c.source_title))+'</details>').join('')+'</div>'
  if(j.plan?.series_plan?.length>1) details+='<div class="card"><h2>Series plan</h2>'+j.plan.series_plan.map(ep=>'<p>'+esc(ep.promise)+' · '+esc(ep.standalone_payoff)+'</p>').join('')+'</div>'
  if(j.spoken_answer?.approved) details+='<details class="card"><summary>Spoken answer</summary><p>'+esc(j.spoken_answer.question)+'</p><p>“'+esc(j.spoken_answer.answer)+'”</p></details>'
  if(j.spoken_answer?.approved===false) details+='<details class="card"><summary>Spoken answer needs work</summary>'+j.spoken_answer.findings.map(f=>'<p>'+esc(f.evidence)+' '+esc(f.repair)+'</p>').join('')+'</details>'
  if(j.listening){
    const notes=[...(j.listening.observations||[]),...(j.listening.limitations||[])]
    details+='<details class="card"><summary>Audio review · selected MP4</summary>'+notes.map(note=>'<p>'+esc(note)+'</p>').join('')+(j.listening.defects||[]).map(d=>'<p>'+esc(d.evidence)+' '+esc(d.repair)+'</p>').join('')+'</details>'
  }
  if(j.speech?.findings?.length){
    const findings=j.speech.findings.map(f=>'<p><strong>'+esc(f.line||'')+'</strong> '+esc(f.evidence||f)+'</p><p>'+esc(f.repair||'')+'</p>').join('')
    details+='<div class="card"><h3>Voice review</h3>'+findings+'</div>'
  }
  const board=j.latest_editor||j.editor
  if(board?.approved===false && board.findings?.length){
    details+='<div class="card"><h3>Storyboard review</h3>'+board.findings.map(f=>'<p><strong>'+esc(f.timestamp)+'</strong> '+esc(f.evidence)+'</p><p>'+esc(f.repair)+'</p>').join('')+'</div>'
  }
  if(j.latest_editor && j.editor?.approved===false && j.editor.findings?.length){
    details+='<details class="card"><summary>Earlier storyboard feedback</summary>'+j.editor.findings.map(f=>'<p>'+esc(f.timestamp)+' · '+esc(f.evidence)+'</p>').join('')+'</details>'
  }
  if(j.speech?.differences?.length) details+='<div class="card"><h3>Pronunciation check</h3>'+j.speech.differences.map(item=>'<p>Script “'+esc(item.expected.join(' '))+'” · Heard “'+esc(item.heard.join(' '))+'”</p>').join('')+'</div>'
  if(j.assumptions.length) details+='<div class="card"><details><summary>Assumptions</summary>'+[...new Set(j.assumptions)].map(a=>'<p>'+esc(a)+'</p>').join('')+'</details></div>'
  details+='<div class="card"><h3>Run details</h3><details><summary>Agent activity</summary>'+j.history.map(e=>'<p>'+esc(labels[e.role]||'Board repair')+' · '+esc(e.message)+'</p>').join('')+'</details><details><summary>Production files</summary><div class="tools">'+Object.keys(files).filter(n=>!n.endsWith('.mp4')&&!n.endsWith('.mp3')&&!n.endsWith('.zip')).map(n=>download(n,n)).join('')+'</div></details><p>'+(j.expires?'Expires '+new Date(j.expires*1000).toLocaleString():'Kept until 24 hours after your first download.')+'</p><div class="tools">'+(j.status==='failed'&&!followup?'<button id="retry">Retry</button>':'')+(j.status!=='running'?'<button id="remove">Delete project</button>':'')+'</div></div>'
  const selected=hasCut&&done
  $('#details').innerHTML=selected?'<details class="production"><summary>Production details</summary>'+details+'</details>':details
  $('.workspace').classList.toggle('finished',selected)
  if($('#remove')) $('#remove').onclick=()=>{if(confirm('Delete this project and all its files?'))action('delete')}
  if($('#retry')) $('#retry').onclick=()=>action('retry')
  if(['approved','needs_visual_review'].includes(j.status)&&hasCut&&j.review){
    const opening=document.createElement('button')
    opening.textContent=j.revision?'Open revised episode':'Rewrite title and opening'
    opening.onclick=()=>{opening.disabled=true;action('opening')}
    $('#details').append(opening)
  }
  if(j.status==='quality_blocked'&&hasCut&&j.review&&!followup&&!j.visual){
    const improve=document.createElement('button')
    improve.className='primary'
    improve.textContent=j.revision?'Open improved version':'Improve draft'
    improve.onclick=()=>{improve.disabled=true;action('improve')}
    $('#details').append(improve)
  }
  if(j.status==='quality_blocked'&&hasCut&&j.visual&&!followup){
    const improve=document.createElement('button')
    improve.className='primary'
    const report=j.comparison||j.review
    const retry=j.speech?.verified&&(report?.findings?.length||report?.soundtrack?.silences?.length)&&!j.automatic_repair
    improve.textContent=retry?'Fix flagged scenes':'Remake from the brief'
    improve.onclick=()=>{improve.disabled=true;action(retry?'improve':'remake')}
    $('#preview').prepend(improve)
  }
  if(j.status==='quality_blocked'&&!hasCut&&!followup){
    if(!j.review){
      const retry=document.createElement('button')
      retry.className='primary'
      retry.textContent='Retry production'
      retry.onclick=()=>{retry.disabled=true;action('retry')}
      $('#preview').append(retry)
    }
    const revise=document.createElement('button')
    revise.textContent='Revise brief'
    revise.onclick=()=>{
      sessionStorage.setItem('revise',j.topic)
      location.assign('./')
    }
    $('#preview').prepend(revise)
  }
}
async function refresh(){
  try{
    const j=await request('api/jobs/'+id)
    if(j.latest_revision&&j.latest_revision!==j.id){
      let latest=await request('api/jobs/'+j.latest_revision)
      const pending=latest.status
      for(let depth=0;depth<32&&latest.id!==j.id;depth++){
        if(latest.files?.['cut'+(latest.winner||1)+'.mp4']||latest.files?.['cut1.mp4']){
          j.latest_episode={id:latest.id,status:latest.status,winner:latest.winner,files:latest.files,
            pending_status:latest.id===j.latest_revision?null:pending}
          break
        }
        if(!latest.source||latest.source===latest.id)break
        latest=await request('api/jobs/'+latest.source)
      }
    }
    const latestKey=x=>x?.latest_episode?.id+'|'+x?.latest_episode?.status+'|'+x?.latest_episode?.pending_status+'|'+Object.keys(x?.latest_episode?.files||{}).join(',')
    const sameLatest=latestKey(current)===latestKey(j)
    if(current?.revision_message&&j.revision_message&&current.latest_revision===j.latest_revision&&current.status===j.status&&sameLatest){
      // Updating a repair must not restart the viewer's draft playback.
      current=j
      const message=$('#summary .warn p')
      if(message)message.textContent=j.revision_message
    }else if(!current||!sameLatest||current.latest_revision!==j.latest_revision||current.revision!==j.revision||current.revision_status!==j.revision_status||current.remake!==j.remake||current.revision_message!==j.revision_message||current.status!==j.status||current.message!==j.message||episodeTitle(current)!==episodeTitle(j)||current.history.length!==j.history.length||Object.keys(current.files).length!==Object.keys(j.files).length){
      if(current?.winner!==j.winner) chosen=j.winner||1
      current=j
      render(j)
    }else current=j
    if(j.revision_message||['running','queued'].includes(j.status)) timer=setTimeout(refresh,3500)
  }catch(e){fail(e);timer=setTimeout(refresh,12000)}
}
async function init(){
  if(location.hash.length>1){
    await request('session',location.hash.slice(1))
    history.replaceState(null,'',location.pathname+location.search)
  }
  refreshCodexUsage()
  setInterval(refreshCodexUsage,120000)
  if(guide){
    $('#compose').hidden=true
    $('#panel').hidden=true
    $('#library').hidden=true
    $('#guide').hidden=false
    $('.status').hidden=true
    $('#guide-link').classList.add('active')
    $('#guide-link').setAttribute('aria-current','page')
    document.title=$('#guide-title').textContent+' · One-Minute Edge'
    return
  }
  storeReady=loadStoreDefaults().catch(error=>{fail(error)})
  await storeReady
  const [health,jobs]=await Promise.all([request('health'),request('api/jobs?view=episodes')])
  setLanguage('english')
  $('#voice-production').disabled=true
  $('#health').textContent=health.ready?'Studio online':'Worker offline'
  $('.status').classList.toggle('online',health.ready)
  $('#count').textContent=jobs.length||''
  if(!id&&!library&&!guide&&sessionStorage.getItem('revise')){
    $('#topic').value=sessionStorage.getItem('revise')
    $('#topic').oninput()
    sessionStorage.removeItem('revise')
  }
  $('#compose').hidden=!!(library||id||guide)
  $('#panel').hidden=!id
  $('#library').hidden=!library
  $('#guide').hidden=!guide
  $(guide?'#guide-link':library?'#runs':'#new').classList.add('active')
  if(id){refresh();setInterval(clock,1000)}
  else if(library) $('#list').innerHTML=rows(jobs)||'<p>Start a new episode in Studio.</p>'
  else if(jobs.length) $('#recent').innerHTML='<h2>Recent runs</h2>'+rows(jobs.slice(0,3))
}
init().catch(e=>{fail(e);$('#compose').hidden=true})
