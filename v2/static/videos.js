const filters=['query','status','language'].map(k=>document.getElementById(k));
function apply(){
  const [q,status,language]=filters.map(el=>el.value.trim().toLowerCase());
  let count=0;
  for(const link of document.querySelectorAll('#all-films .film-row')){
    const film=link.dataset;
    link.hidden=!film.title.toLowerCase().includes(q)||(language&&film.language!==language)||(status&&status!==film.bucket);
    if(!link.hidden)count++;
  }
  document.getElementById('no-match').hidden=count>0;
}
for(const f of filters)f.addEventListener('input',apply);
apply();
