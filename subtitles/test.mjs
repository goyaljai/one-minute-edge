import {test} from 'node:test';
import assert from 'node:assert/strict';
import {currentWord, pageAtFrame, timedWords} from './timing.mjs';
import {layoutCues} from './layout.mjs';
import {geometry, subtitleSettings} from './settings.mjs';

test('caption pages change on the nearest diagram cue frame', () => {
  const pages = [{start:0, end:1.01}, {start:1.01, end:2}];
  assert.equal(pageAtFrame(pages, 29, 30), pages[0]);
  assert.equal(pageAtFrame(pages, 30, 30), pages[1]);
  assert.equal(pageAtFrame(pages, 60, 30), undefined);
});

test('respect exact starts, ends and gaps at each frame rate', () => {
  const words = timedWords({start:0, end:1, words:[
    {text:'So',start:0,end:.2}, {text:'her',start:.25}, {text:'dark',start:.5}, {text:'room',start:.75},
  ]});
  for (const fps of [24,30,60]) {
    for (let frame=0; frame<fps; frame++) {
      const t = frame/fps;
      assert.equal(currentWord(words,t), t>=.2 && t<.25 ? -1 : Math.floor(t*4));
    }
  }
});
test('fill only missing intervals and attach punctuation', () => {
  const cue = {start:1, end:3, words:[{text:'So',start:1,end:1.2},{text:'her'}, {text:'dark'}, {text:'room',start:2.4},{text:'!'}]};
  const words = timedWords(cue, 'uniform');
  assert.deepEqual(words.map(w=>Math.round(w.start*1000)), [1000,1200,1800,2400]);
  assert.equal(words.at(-1).text,'room!');
  assert.equal(cue.words[1].start,undefined);
  assert.deepEqual(timedWords({start:0,end:1,text:'a long'},'weighted').map(w=>w.start),[0,.2]);
  assert.throws(()=>timedWords({start:0,end:1,words:[{text:'x',start:2}]}));
});
test('a restored code operator keeps its own word timing',()=>{
  const cue={start:0,end:1,words:[{text:'for',start:0,end:.4},
    {text:'??.',start:.4,end:1,literal:true}]};
  assert.deepEqual(timedWords(cue).map(word=>word.text),['for','??.']);
  assert.equal(timedWords(cue)[1].start,.4);
});
test('no overflow across aspect ratios and page changes', () => {
  const context = {measureText: text => ({width:text.length*32})};
  const text = 'So her dark room is full of things. trainer.train(). veryLongIdentifierThatMustFit';
  for (const [width,height] of [[1080,1920],[1920,1080],[1080,1080],[720,1280]]) {
    const settings = {...subtitleSettings, maxWordsPerLine:3};
    const g = geometry(width,height,settings);
    const pages = layoutCues([{text,start:0,end:4}],width,height,settings,context);
    assert.equal(pages.flatMap(p=>p.rows.flat().map(w=>w.text)).join(' '),text);
    for (const page of pages) {
      assert.ok(page.rows.length*page.rowHeight+2*page.padding<=g.maxHeight);
      for (const row of page.rows) {
        assert.ok(row.length<=3);
        assert.ok(row.reduce((w, item)=>w+item.width,0)+page.gap*(row.length-1)+2*page.padding<=width-2*g.margin);
      }
    }
  }
});
