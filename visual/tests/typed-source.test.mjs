import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {typedSourceSteps,typedSourceText} from '../typed-source.mjs';

test('a source excerpt becomes a timed entry only when every step spells that excerpt',()=>{
  const scene={artifact:{phase:'input',view:'source',excerpt:'Move the release to Monday.'},
    diagram:{steps:[{label:'Move the release',frame:12},{label:'to Monday.',frame:45}]}};
  const steps=typedSourceSteps(scene);
  assert.equal(steps,scene.diagram.steps);
  assert.equal(typedSourceText(steps,0),'');
  assert.equal(typedSourceText(steps,12),'M');
  assert.equal(typedSourceText(steps,26),'Move the release');
  assert.equal(typedSourceText(steps,59),'Move the release to Monday.');
  assert.equal(typedSourceSteps({...scene,artifact:{...scene.artifact,phase:'output'}}),null);
  assert.equal(typedSourceSteps({...scene,diagram:{steps:[{label:'Search',frame:12},{label:'Summarize',frame:45}]}}),null);
});
