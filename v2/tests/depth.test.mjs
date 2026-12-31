import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {objectPlane,platform,propMaterial,subjectGeometry,schematicGeometry} from '../motion/depth.mjs';

test('larger subjects keep their full rotation between labels and below the verb',()=>{
  for(const height of [611,843]){
    const g=subjectGeometry(height);
    for(let degrees=-34;degrees<=34;degrees++){
      const a=Math.abs(degrees)*Math.PI/180;
      const w=(g.size*Math.cos(a)+g.size*.82*Math.sin(a))*1.06;
      const h=(g.size*Math.sin(a)+g.size*.82*Math.cos(a))*1.06;
      assert(470-w/2>g.labelLeft+g.labelWidth);
      assert(470+w/2<g.labelRight);
      assert(g.cy-h/2>81);
      assert(g.cy+h/2<height-20);
    }
    const floor=platform(height);
    assert(floor.far<floor.front&&floor.front<floor.edge&&floor.edge<height);
  }
});

test('material depth is deterministic and applies only to transparent object assets',()=>{
  for(const width of [200,315,392,500,892]){
    const material=propMaterial(width,'prop');
    assert.deepEqual(propMaterial(width,'prop'),material);
    assert(material.thickness>=3&&material.thickness<=16);
    assert(!material.filter.includes('NaN'));
    for(const kind of ['diagram','scenery','image',undefined]){
      assert.equal(propMaterial(width,kind,{shadow:false}).thickness,0);
      assert.equal(propMaterial(width,kind,{shadow:false}).filter,'none');
    }
  }
  assert.throws(()=>propMaterial(-1,'prop'));
  assert.throws(()=>platform(0));
  assert.deepEqual(objectPlane('prop',true,true),{x:0,y:0});
  assert.deepEqual(objectPlane('diagram',true,false),{x:0,y:0});
  assert(objectPlane('prop',true,false).x>0);
});

test('shared subjects remain visible below explanatory schematics',()=>{
  for(const height of [611,843]){
    const g=schematicGeometry(height,true);
    assert(g.subjectWidth>=240);
    assert(91+g.drawingHeight<g.subjectY);
    assert(g.subjectY+g.subjectWidth*336/410<height-103);
    assert.equal(schematicGeometry(height,false).drawingHeight,height-212);
  }
});
