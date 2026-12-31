// Fit complete SVG labels using the loaded font. Never drop characters.
export function fitLabel(el,width,fit){
  el.removeAttribute('textLength');
  if(fit && el.getComputedTextLength()>width)el.setAttribute('textLength',String(width));
}
