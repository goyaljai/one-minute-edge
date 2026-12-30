import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {vectorPose} from '../motion/vectors.mjs';
test('one object pivots and projections stay physically consistent throughout the move',()=>{
  for(let f=0;f<=120;f++){
    const p=f/120;
    const pivot=vectorPose('pivot',p);
    assert.equal(pivot.left+pivot.right,2);
    assert.equal(pivot.left>pivot.right,p>0);
    const tilted=vectorPose('resolve',p);
    assert(Math.abs(Math.hypot(tilted.x,tilted.y)-1)<1e-8);
    assert.equal(tilted.y<1,p>0);
    const adjusted=vectorPose('compensate',p);
    assert(adjusted.y<=1+1e-9&&adjusted.y>=vectorPose('project',p).y);
  }
  assert(Math.abs(vectorPose('compensate',1).y-1)<1e-9);
  assert.equal(vectorPose('balance',1).x,0);
  assert.throws(()=>vectorPose('bad',0));
});
