const value=new URLSearchParams(location.hash.slice(1)).get('pair');
if(value) {
  history.replaceState(null,'',location.pathname);
  const form=document.querySelector('#sign-in');
  const hidden=document.createElement('input');
  hidden.type='hidden';
  hidden.name='pair';
  hidden.value=value;
  form.append(hidden);
  form.submit();
}
const link=document.querySelector('#device-link');
if(link) {
  link.value=new URL(link.dataset.path,location.origin).href;
  link.removeAttribute('data-path');
  document.querySelector('#copy-link').onclick=async()=>{
    link.select();
    try {
      await navigator.clipboard.writeText(link.value);
      document.querySelector('#copy-link').textContent='Copied';
    }catch{}
  };
}
