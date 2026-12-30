const live=document.getElementById('live');
async function poll() {
  if (!document.hidden) {
    try {
      const response=await fetch(live.dataset.endpoint,{cache:'no-store'});
      if(response.status===401){location.assign(live.dataset.home);return;}
      if(response.ok){
        const state=await response.json();
        if(state.stage!==live.dataset.stage || (state.revision && state.revision.join('-')!==live.dataset.revision)){
          location.reload();return;
        }
        if(state.progress && state.stage==='rendering'){
          live.querySelector('progress').value=state.progress.percent;
          live.querySelector('[aria-live]').textContent=state.message+' · '+state.progress.percent+'%';
        }
      }
    } catch { /* Keep the in-progress view if the connection drops. */ }
  }
  setTimeout(poll,4000);
}
poll();
