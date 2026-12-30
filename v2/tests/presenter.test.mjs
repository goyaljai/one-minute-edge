import {strict as assert} from 'node:assert';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {stage} from '../motion/presenter.mjs';
import {swipe} from '../motion/design.mjs';
import {measureCounts,cases} from '../motion/metrics.mjs';
import {movie} from '../motion/contract.mjs';

test('freeze the missed frame until the comparison ends',()=>{
  for(let time=130;time<180;time++){
    const base=swipe(time,50,Infinity,false,102);
    const lag=swipe(time,50,102,false,102);
    assert.equal(lag.distance,56);
    assert(base.distance-lag.distance>400);
    assert.equal(base.target,lag.target);
  }
});

test('fraud grid counts every case once and preserves labels',()=>{
  const {baseline,trial}=JSON.parse(readFileSync('fixtures/classification.json')).diagram;
  const one=cases(baseline),two=cases(trial);
  assert.equal(new Set(one.map(c=>c.row+','+c.col)).size,100);
  assert.deepEqual(one.map(p=>p.positive),two.map(p=>p.positive));
  assert.equal(two.filter(p=>p.positive&&p.alert).length,4);
  assert.equal(two.filter(p=>!p.positive&&p.alert).length,1);
  assert.equal(measureCounts(baseline).precision,'Undefined');
  assert.equal(measureCounts(trial).accuracy,'98%');
});

test('point on the first visual change that reveals the cause',()=>{
  const scene={start:187,layout:'attention',events:[{action:'mix',offset:86}]};
  const actor={id:'bit',position:'right',action:'point'};
  const moment=stage(scene,actor,92);
  assert.equal(moment.clip,'directed-pointup');
  assert.equal(moment.flip,true);
  assert(moment.top+moment.size<1420);
  assert.equal(stage(scene,actor,144).clip,'idle');
});
