import {staticFile} from 'remotion';
import loadCanvas from '../node_modules/@rive-app/canvas-advanced/canvas_advanced.mjs';

// Use the pinned runtime in the bundle instead of fetching a CDN at render time.
export default function loadRive(options){
  return loadCanvas({...options,locateFile:()=>staticFile('rive.wasm')});
}
