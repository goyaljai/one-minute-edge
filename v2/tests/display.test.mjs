import test from 'node:test';
import assert from 'node:assert/strict';
import {readout,exposed,displayFields} from '../motion/display.mjs';

const scene={id:'mix',title:'Signals',layout:'detail',copy:{detail:'Incoming',result:'OK',label:'Example'},
  diagram:{kind:'story'}};
test('The renderer hides story note fields except on an explicit comparison',()=>{
  const compare={views:{mix:'compare'}};
  assert.equal(readout(scene,{}).copy.detail,'');
  assert.equal(readout(scene,compare).copy.detail,'Incoming');
  assert.deepEqual(exposed({...scene,code:{}},compare),['title']);
  assert.deepEqual(exposed({...scene,preview:'hook'},compare),[]);
  assert.deepEqual(exposed(scene,{...compare,instruments:{mix:{kind:'differential'}}}),['title']);
  const long={...scene,copy:{...scene.copy,detail:'Roll, pitch, yaw aur throttle'}};
  assert.throws(()=>readout(long,compare,true),/exceeds 25/);
  assert.equal(displayFields['copy.detail'].maxLength,25);
  assert.equal(long.copy.detail.length,29);
});
