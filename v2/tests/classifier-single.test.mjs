import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {diagram} from '../motion/contract.mjs';
import {cases,measureCounts} from '../motion/metrics.mjs';

const single={kind:'classifier_single',positive:'Spam',negative:'Legitimate',item:'emails',
  counts:{tp:20,fp:20,fn:30,tn:930},illustrative:true};

test('one-model confusion matrix keeps exact rates and labels',()=>{
  assert.equal(diagram.parse(single).kind,'classifier_single');
  assert.deepEqual(measureCounts(single.counts),{tp:20,fp:20,fn:30,tn:930,
    alerts:40,positives:50,total:1000,accuracy:'95%',recall:'40%',precision:'50%'});
  for(const changed of [
    {...single,positive:'legitimate'},
    {...single,counts:{tp:0,fp:0,fn:0,tn:1000}},
    {...single,counts:{tp:20,fp:20,fn:30,tn:10001}},
  ])assert.throws(()=>diagram.parse(changed));
});

test('large populations use an explicitly labelled proportional dot sample',()=>{
  const marks=cases(single.counts);
  assert.equal(marks.length,100);
  assert.equal(marks.filter(x=>x.positive).length,5);
  assert.equal(marks.filter(x=>x.alert).length,4);
  assert.equal(cases({tp:1,fp:0,fn:4,tn:95}).length,100);
});

test('the same component accepts unrelated production failure counts',()=>{
  const other={...single,positive:'Failure',negative:'Normal',item:'deploys',
    counts:{tp:4,fp:1,fn:1,tn:94}};
  assert.equal(diagram.parse(other).kind,'classifier_single');
  assert.deepEqual([measureCounts(other.counts).accuracy,measureCounts(other.counts).recall],['98%','80%']);
  assert.equal(cases(other.counts).filter(x=>x.positive).length,5);
});
