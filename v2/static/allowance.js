const meter=document.getElementById('allowance');
async function refresh(){
  if(document.hidden)return;
  let a;
  try{
    const response=await fetch(meter.dataset.api,{cache:'no-store'});
    if(response.ok)a=await response.json();
  } catch {}
  meter.querySelector('b').textContent=a?a.remaining+'% left':'—';
  meter.querySelector('p').textContent=a?
    (a.reset?'Resets '+new Date(a.reset*1000).toLocaleString()+' · ':'')+
    'Checked '+new Date(a.checked*1000).toLocaleTimeString():'Usage unavailable. Check again in a few minutes.';
}
refresh();
meter.addEventListener('toggle',()=>{if(meter.open)refresh();});
setInterval(refresh,90000);
