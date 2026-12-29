import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {repeatsPriorOutcome} from '../carry.mjs';

test('a scene does not restate the same two outcomes in a carry overlay',()=>{
  const prior={diagram:{steps:[{label:'Run on a server'},{label:'Run on your phone'}]}};
  const next={diagram:{labels:['Run on a server','✓ Run on your phone']}};
  assert.equal(repeatsPriorOutcome(prior,next),true);
  assert.equal(repeatsPriorOutcome(prior,{diagram:{labels:['Server failed','Phone passed']}}),false);
  assert.equal(repeatsPriorOutcome(null,next),false);
});
