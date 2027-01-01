import assert from 'node:assert/strict';
import test from 'node:test';
import {movementFocus} from '../motion/focus.mjs';

test('inspection focus follows changed SVG layers rather than a fixed side',async()=>{
  const layers=['<g id="body"><rect x="20" y="20" width="370" height="290"/></g>',
    '<g id="before"><circle cx="119" cy="157" r="20"/></g>',
    '<g id="after"><circle cx="147" cy="157" r="20"/></g>'];
  const parts=[{visible:'both',dx:0,dy:0},{visible:'before',dx:0,dy:0},
    {visible:'after',dx:0,dy:0}];
  const focus=await movementFocus(layers,parts);
  assert.ok(focus.x>130&&focus.x<138);
  assert.ok(focus.y>154&&focus.y<160);
  assert.ok(focus.span<75);
  assert.equal(await movementFocus(layers.slice(0,1),parts.slice(0,1)),null);
});
