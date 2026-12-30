// Fragments are never part of the request URL or the proxy's access log.
const token = new URLSearchParams(location.hash.slice(1)).get('preview');
if (token) {
  history.replaceState(null,'',location.pathname);
  const form=document.querySelector('form[action="/v2/session"]');
  const key=document.createElement('input');
  key.type='hidden';
  key.name='preview';
  key.value=token;
  form.append(key);
  form.submit();
}
