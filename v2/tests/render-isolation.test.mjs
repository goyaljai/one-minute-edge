import assert from 'node:assert/strict';
import test from 'node:test';
import {spawnSync} from 'node:child_process';
import {realpathSync, mkdtempSync, mkdirSync, writeFileSync, readdirSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

test('direct renderer rejects imported originals and corrections before reading plans',()=>{
  const root=realpathSync(mkdtempSync(join(tmpdir(),'studio-render-')));
  const id='a'.repeat(32);
  try{
    writeFileSync(join(root,'inherited.json'),JSON.stringify({version:1,jobs:[id]}));
    for(const store of [root,join(root,'corrections')]){
      const job=join(store,'jobs',id);
      mkdirSync(job,{recursive:true});
      const result=spawnSync(process.execPath,['motion/render.mjs',job,'preflight'],
        {encoding:'utf8',env:{...process.env,STUDIO_V3_DATA:store}});
      assert.equal(result.status,1);
      assert.match(result.stderr,/Inherited jobs are read-only/);
      assert.deepEqual(readdirSync(job),[]);
    }
  }finally{rmSync(root,{recursive:true,force:true});}
});
