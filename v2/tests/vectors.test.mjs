import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {appliedForces,vectorPose} from '../motion/vectors.mjs';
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

test('applied forces rotate with their body and remain normal to its surface',()=>{
  for(let frame=0;frame<=120;frame++){
    const pose=vectorPose('pivot',frame/120),a=pose.degrees*Math.PI/180;
    const forces=appliedForces(pose,100,120);
    assert(Math.hypot(forces[0].x+forces[1].x,forces[0].y+forces[1].y)<1e-8);
    for(const force of forces){
      assert(Math.abs(force.dx*Math.cos(a)+force.dy*Math.sin(a))<1e-8);
      assert(force.dy<0);
    }
    assert(Math.abs(Math.hypot(forces[0].dx,forces[0].dy)-120*pose.left)<1e-8);
    assert(Math.abs(Math.hypot(forces[1].dx,forces[1].dy)-120*pose.right)<1e-8);
  }
});
