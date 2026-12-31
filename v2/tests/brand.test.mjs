import test from 'node:test';
import assert from 'node:assert/strict';
import {nameLayout} from '../motion/brand.mjs';

test('fit the actual glyphs inside the end card without removing text',()=>{
  const width=s=>[...s].reduce((n,c)=>n+(c==='W'?76:c===' '?16:35),0);
  for(const label of ['Short','A short name','W'.repeat(36),'A wide '+'W'.repeat(23),'W'.repeat(17)+' '+'W'.repeat(17)]){
    const {size,lines}=nameLayout(label,width);
    assert.ok(size>0&&size<=72&&lines.length<=2);
    assert.equal(lines.join('').replaceAll(' ',''),label.replaceAll(' ',''));
    assert.ok(lines.every(s=>width(s)*size/72<=800));
  }
  assert.equal(nameLayout('W'.repeat(36),width).lines.length,2);
  assert.equal(nameLayout('Short',width).size,72);
});
