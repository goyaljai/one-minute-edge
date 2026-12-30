import {readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {plan,normalizeWorksheets,pacePosterClue,holdPreviewOutcome,stageConceptCloseup} from './plan.mjs';
import {prepareTeaching} from './teaching.mjs';
import {directV2} from './direction.mjs';

export function revise(original, repairs) {
  const revised=plan.parse(original);
  if(!Array.isArray(repairs)||!repairs.length||repairs.length>revised.scenes.length) throw Error('Invalid repair count');
  const seen=new Set();
  for(const fix of repairs) {
    const scene=revised.scenes[fix.shot];
    if(!Number.isInteger(fix.shot)||!scene||seen.has(fix.shot)) throw Error('Invalid repair target');
    seen.add(fix.shot);
    const allowed=['teaching','shot','title','afterTitle','titleWord','labels','after','final','finalWord','accents','afterAccents','finalAccents','identifiers','afterIdentifiers','finalIdentifiers','changeWord','environment','route','stepLabels','controlDisabled'];
    allowed.push('finalTitle','finalTitleWord','stepWords','stepReplaces','openingFocus','surface','invitation','before','beforeWord','sideBySide','branch','stepAccents','relation');
    allowed.push('flight','afterFlight','switchWord','switchAfterWord','levelDelayFrames','pauseFrames','labelWord','actionWord','lowSide','challenge','diagonalWord','levelWord','levelAfterWord','reference');
    allowed.push('enableWord','beforeAccents','disableAfterLastPress','control','pulseWords','posterClue','clueWord','posterObject','cardStates','artifact','connected','layout','surfaceAfter','surfaceWord');
    const unknown=Object.keys(fix).filter(key=>!allowed.includes(key));
    if(unknown.length)throw Error('Repair outside the visual contract: '+unknown.join(', '));
    // The spoken opening is approved, but the cover headline is artwork. A
    // visual reviewer must be able to correct that headline without remaking
    // the narration or spending another cut on an unrepairable finding.
    if(fix.shot===0&&fix.title&&fix.title!==scene.title&&
       (!scene.openingPlate||fix.title.length>90||!/^\S[^\r\n]*\?$/u.test(fix.title.trim())))
      throw Error('An opening cover repair needs one short question');
    if(fix.environment){
      scene.environment=fix.environment;
      scene.backdrop=fix.environment;
    }
    if(fix.title&&scene.invitation&&fix.title!==scene.invitation.app){
      if(fix.invitation)throw Error('Use just the invitation hook for the closing question');
      scene.invitation.hook=fix.title.trim().replace(/\s+/g,' ');
    }else if(fix.title)scene.title=fix.title;
    if(fix.openingFocus!==undefined)scene.openingFocus=fix.openingFocus;
    if(fix.artifact===null)delete scene.artifact;
    else if(fix.artifact!==undefined)scene.artifact=fix.artifact;
    if(fix.posterObject!==undefined){
      if(fix.shot!==0||!scene.openingPlate||
        !['quad','phone','chip','folder','book','box','target'].includes(fix.posterObject))
        throw Error('A poster object must be an approved opening hero');
      scene.posterObject=fix.posterObject;
    }
    if(fix.posterClue!==undefined||fix.clueWord!==undefined){
      const clue=fix.posterClue??scene.posterClue;
      const clueKeys=Object.keys(clue??{}).filter(key=>key!=='cue'&&key!=='pending').sort().join(',');
      const cue=Number.isInteger(fix.clueWord)?Math.round((scene.words[fix.clueWord]?.start??-1)*30):
        scene.posterClue?.cue;
      if(fix.shot!==0||!scene.openingPlate||!clue||
        (fix.clueWord!==undefined&&!Number.isInteger(fix.clueWord))||!Number.isInteger(cue)||cue<0||
        !['after,before','after,before,kind'].includes(clueKeys)||
        (clue.kind!==undefined&&!['contrast','sequence'].includes(clue.kind)))
        throw Error('A poster clue needs two short states and a spoken opening word, or may retain its existing cue');
      if([clue.before,clue.after,...(clue.pending!==undefined?[clue.pending]:[])].some(value=>typeof value!=='string'||/[\r\n]/.test(value)))
        throw Error('Poster clue states must be separate single-line labels');
      const evidence=[scene.title,...original.scenes.flatMap(shot=>shot.words.map(word=>word.text))].join(' ');
      const numbers=String(clue.before+' '+clue.after).match(/\d+(?:[.,]\d+)*/g)??[];
      const supported=new Set(evidence.match(/\d+(?:[.,]\d+)*/g)??[]);
      if(numbers.some(number=>!supported.has(number)))throw Error('Poster clue introduces an unsupported number');
      scene.posterClue={before:clue.before,after:clue.after,...(clue.pending!==undefined?{pending:clue.pending}:{}),
        ...(clue.kind?{kind:clue.kind}:{}),cue:Math.min(scene.frames-1,cue)};
    }
    if(fix.invitation!==undefined){
      if(!scene.invitation||!fix.invitation||Object.keys(fix.invitation).length!==1||!fix.invitation.hook?.trim())
        throw Error('Only the invitation hook can change');
      scene.invitation.hook=fix.invitation.hook;
    }
    if(fix.afterTitle)scene.afterTitle=fix.afterTitle;
    if(fix.pauseFrames!==undefined){
      const last=scene.words.at(-1);
      if(!Number.isInteger(fix.pauseFrames)||fix.pauseFrames<12||fix.pauseFrames>24||scene.pauseAfterFrames||
         !last||scene.frames-Math.ceil(last.end*30)>9)
        throw Error('A post-line pause needs a shot that ends with narration and 12–24 added frames');
      scene.pauseAfterFrames=fix.pauseFrames;
      scene.frames+=fix.pauseFrames;
    }
    const at=index=>{
      const word=scene.words[index];
      if(!Number.isInteger(index)||!word)throw Error('Invalid word index');
      return Math.min(scene.frames-1,Math.round(word.start*30));
    };
    if(fix.titleWord!==undefined)scene.titleCue=at(fix.titleWord);
    if(fix.finalTitle)scene.finalTitle=fix.finalTitle;
    if(fix.finalTitleWord!==undefined)scene.finalTitleCue=at(fix.finalTitleWord);
    if(fix.teaching!==undefined){
      const previous=scene.diagram??{};
      scene.diagram={type:'network',labels:[],teaching:prepareTeaching(fix.teaching,at)};
      for(const key of ['control','presses','controlDisabled','disableAfterLastPress','enableCue'])if(previous[key]!==undefined)scene.diagram[key]=previous[key];
      const compatible=['shot','teaching','title','titleWord','finalTitle','finalTitleWord','environment','openingFocus','control','pulseWords','controlDisabled','disableAfterLastPress','enableWord'];
      if(Object.keys(fix).some(key=>!compatible.includes(key)))throw Error('Teaching repair cannot also edit a replaced diagram or artifact');
      for(const key of ['control','controlDisabled','disableAfterLastPress'])if(fix[key]!==undefined)scene.diagram[key]=fix[key];
      if(fix.enableWord!==undefined)scene.diagram.enableCue=at(fix.enableWord);
      if(fix.pulseWords!==undefined){
        if(!Array.isArray(fix.pulseWords))throw Error('Press words must be an array');
        scene.diagram.presses=fix.pulseWords.map(at);
      }
      delete scene.artifact;
      continue;
    }
    const diagram=scene.diagram;
    if(fix.layout!==undefined){
      if(diagram?.type!=='comparison'||!['pair','stack'].includes(fix.layout))
        throw Error('A comparison layout must be pair or stack');
      diagram.layout=fix.layout;
    }
    if(fix.connected!==undefined){
      if(!diagram||typeof fix.connected!=='boolean')throw Error('Connected presentation needs a diagram and a boolean');
      diagram.connected=fix.connected;
    }
    if(fix.pulseWords!==undefined){
      if(!diagram?.control||!Array.isArray(fix.pulseWords)||fix.pulseWords.length<1||fix.pulseWords.length>3)
        throw Error('A control needs one to three spoken press cues');
      const presses=fix.pulseWords.map(at);
      if(presses.some((frame,i)=>i>0&&frame<=presses[i-1]))throw Error('Press cues must rise in time');
      diagram.presses=presses;
    }
    if(fix.cardStates!==undefined){
      if(diagram?.type!=='comparison'||!Array.isArray(fix.cardStates)||
        fix.cardStates.length<2||fix.cardStates.length>5)throw Error('Timed card states need a comparison diagram');
      diagram.states=fix.cardStates.map(state=>({frame:at(state.word),rows:state.rows,
        ...(state.accents?{accents:state.accents}:{})}));
    }
    if(fix.control!==undefined){
      if(!diagram)throw Error('An action control needs a diagram');
      if(fix.control===null){
        if(diagram.presses?.length)throw Error('A measured press cannot lose its control');
        delete diagram.control;
        delete diagram.controlDisabled;
        delete diagram.disableAfterLastPress;
      }else{
        if(typeof fix.control!=='string'||!fix.control.trim()||fix.control.length>30)
          throw Error('Invalid action control label');
        if(!diagram.control&&(diagram.type!=='comparison'||fix.controlDisabled!==true||diagram.presses?.length))
          throw Error('A carried control must be disabled and have no press');
        diagram.control=fix.control.trim();
      }
    }
    if(fix.diagonalWord!==undefined)diagram.diagonalCue=at(fix.diagonalWord);
    if(fix.challenge){
      const {word,side,answerWord}=fix.challenge;
      diagram.challenge={frame:at(word),side,answer:at(answerWord)};
    }
    if(fix.flight!==undefined||fix.afterFlight!==undefined||fix.switchWord!==undefined||fix.switchAfterWord!==undefined){
      if(!['rotors','balance','lift'].includes(diagram?.type))throw Error('A flight repair needs a rotor diagram');
      if(fix.flight!==undefined)diagram.flight=fix.flight;
      if(fix.lowSide!==undefined)diagram.lowSide=fix.lowSide;
      if(fix.afterFlight===null)delete diagram.afterFlight;
      else if(fix.afterFlight!==undefined)diagram.afterFlight=fix.afterFlight;
      if(fix.switchWord!==undefined)diagram.cue=at(fix.switchWord);
      if(fix.switchAfterWord!==undefined){
        const word=scene.words[fix.switchAfterWord];
        if(!Number.isInteger(fix.switchAfterWord)||!word||fix.switchAfterWord!==scene.words.length-1||!scene.pauseAfterFrames)
          throw Error('A post-line switch needs the last spoken word and an inserted pause');
        diagram.cue=Math.ceil(word.end*30)+1;
      }
      if(diagram.flight&&diagram.labels.length===3)diagram.labels=diagram.labels.slice(1);
      if(fix.afterFlight!==undefined&&diagram.afterFlight!=='roll'){
        delete diagram.levelCue;
        delete diagram.challenge;
      }
      if(diagram.reference&&(diagram.flight!=='balanced'||diagram.afterFlight!=='flow'))delete diagram.reference;
    }
    if(fix.lowSide!==undefined&&fix.flight===undefined&&fix.afterFlight===undefined){
      if(!diagram?.flight||!['left','right'].includes(fix.lowSide))throw Error('A dipped side needs a flight shot');
      diagram.lowSide=fix.lowSide;
    }
    if(fix.levelWord!==undefined&&diagram?.afterFlight==='roll')diagram.levelCue=at(fix.levelWord);
    if(fix.levelDelayFrames!==undefined){
      if(diagram?.afterFlight!=='roll'||!Number.isInteger(fix.levelDelayFrames)||
         fix.levelDelayFrames<6||fix.levelDelayFrames>24||!scene.pauseAfterFrames)
        throw Error('A delayed level cue needs a roll and an inserted post-line pause');
      diagram.levelCue=diagram.cue+fix.levelDelayFrames;
      if(scene.frames-diagram.levelCue<9)
        throw Error('No readable level hold after the delayed roll');
    }
    if(fix.pauseFrames&&diagram?.afterFlight==='roll'){
      const next=revised.scenes[fix.shot+1]?.diagram;
      if(next?.flight==='tilt'&&next.lowSide===diagram.lowSide&&(next.cue??0)===0)
        throw Error('Do not recover during a pause when the next shot continues the same dipped-state test');
    }
    if(fix.levelAfterWord!==undefined){
      if(diagram?.afterFlight!=='roll'||!Number.isInteger(fix.levelAfterWord)||!scene.words[fix.levelAfterWord])
        throw Error('A completed-word level cue needs a roll shot and a spoken word');
      diagram.levelCue=Math.min(scene.frames-1,Math.ceil(scene.words[fix.levelAfterWord].end*30)+1);
      if(scene.frames-diagram.levelCue<9)
        throw Error('No readable level hold after that word; shorten the spoken comparison or leave the result for a later shot');
    }
    if(fix.labelWord!==undefined){
      if(!diagram?.afterFlight||diagram.labels.length!==2)throw Error('A stage label needs two flight states');
      diagram.labelCue=at(fix.labelWord);
    }
    if(fix.actionWord!==undefined){
      if(!['controller','tilt'].includes(diagram?.flight)||diagram.afterFlight!=='roll')
        throw Error('A motor action cue needs a controller-to-roll scene');
      diagram.actionCue=at(fix.actionWord);
    }
    if(fix.reference!==undefined){
      if(fix.reference===null){
        if(!diagram)throw Error('A reference repair needs a flight diagram');
        delete diagram.reference;
      }
      else {
        const reference=fix.reference;
        if(!diagram||!['rotors','balance','lift'].includes(diagram.type)||
          diagram.flight!=='balanced'||diagram.afterFlight!=='flow'||
          Object.keys(reference).sort().join(',')!=='compareWord,horizonWord,kind,levelWord'||
          reference.kind!=='horizon-drift')
          throw Error('Horizon drift needs an existing balanced-to-flow flight shot');
        diagram.reference={kind:'horizon-drift',compareCue:at(reference.compareWord),
          horizonCue:at(reference.horizonWord),levelCue:at(reference.levelWord)};
      }
    }
    // An untimed two-label fallback can receive two complete comparison
    // states from the reviewer even when it omits the layout hint.
    const plainPair=diagram?.type==='flow'&&!diagram.steps&&diagram.labels.length===2;
    const comparison=plainPair&&fix.labels?.length===2&&fix.after?.length===2&&Number.isInteger(fix.changeWord);
    if(fix.sideBySide!==undefined||comparison){
      if((fix.sideBySide!==undefined&&fix.sideBySide!==true)||!plainPair)
        throw Error('Only a two-label flow without timed steps can become a comparison');
      diagram.type='comparison';
      diagram.layout='pair';
      delete diagram.cue;
    }
    if(diagram?.type==='flow'&&!diagram.steps&&fix.stepLabels!==undefined&&fix.stepWords!==undefined){
      if(!Array.isArray(fix.stepLabels)||!Array.isArray(fix.stepWords)||
        fix.stepLabels.length<2||fix.stepLabels.length>3||fix.stepLabels.length!==fix.stepWords.length)
        throw Error('A new timed flow needs two or three labels with matching spoken cues');
      diagram.steps=fix.stepLabels.map((label,i)=>({label,frame:at(fix.stepWords[i])}));
      diagram.labels=fix.stepLabels;
    }
    if(fix.branch!==undefined){
      if(typeof fix.branch!=='boolean'||diagram?.steps?.length!==3)throw Error('A decision needs three timed steps');
      diagram.branch=fix.branch;
    }
    if(fix.relation!==undefined){
      if(fix.relation!==null&&fix.relation!=='contrast')throw Error('Unknown relationship between observations');
      if(diagram?.type!=='flow'||diagram.steps?.length!==2||diagram.branch)
        throw Error('A contrast needs exactly two timed observations');
      if(fix.relation===null)delete diagram.relation;
      else diagram.relation=fix.relation;
    }
    if(fix.stepAccents!==undefined){
      if(!diagram?.branch||fix.accents||!Array.isArray(fix.stepAccents)||fix.stepAccents.length!==3||fix.stepAccents[0]!=='neutral')
        throw Error('Use a neutral question and one color for each outcome');
      diagram.accents=fix.stepAccents.slice(1);
    }
    if(fix.surface!==undefined){
      if(fix.surface===null){
        if(diagram?.control&&diagram.surface)
          throw Error('Remove the control before replacing its device surface');
        delete diagram.surface;
        delete diagram.surfaceAfter;
        delete diagram.surfaceCue;
      }else{
        const surface=diagram?.control&&fix.surface!=='device'?'device':fix.surface;
        const process=diagram?.type==='flow'&&diagram.steps?.length>=2&&!diagram.branch&&
          ['console','document','blueprint'].includes(surface);
        if(diagram?.type!=='comparison'&&!process)throw Error('Surface needs a comparison or timed process');
        if(diagram.icon&&surface)delete diagram.icon;
        diagram.surface=surface;
      }
    }
    if(fix.surfaceAfter!==undefined||fix.surfaceWord!==undefined){
      if(fix.surfaceAfter!=='diagnostic'||!Number.isInteger(fix.surfaceWord)||
        diagram?.type!=='comparison'||diagram.surface!=='device'||!diagram.presses?.length||
        diagram.presses?.some(frame=>frame>=at(fix.surfaceWord)))
        throw Error('A diagnostic surface must follow the measured device action');
      diagram.surfaceAfter='diagnostic';
      diagram.surfaceCue=at(fix.surfaceWord);
    }
    if(fix.stepWords!==undefined){
      if(!diagram?.steps||!Array.isArray(fix.stepWords)||fix.stepWords.length!==diagram.steps.length)
        throw Error('Invalid flow cue count');
      diagram.steps.forEach((step,i)=>step.frame=at(fix.stepWords[i]));
    }
    if(fix.stepLabels!==undefined){
      if(!diagram?.steps||!Array.isArray(fix.stepLabels)||fix.stepLabels.length!==diagram.steps.length)
        throw Error('Invalid flow step count');
      diagram.steps.forEach((step,i)=>step.label=fix.stepLabels[i]);
      diagram.labels=fix.stepLabels;
    }
    if(fix.stepReplaces!==undefined){
      if(!diagram?.steps||!Array.isArray(fix.stepReplaces)||fix.stepReplaces.length!==diagram.steps.length||
        fix.stepReplaces.some(flag=>typeof flag!=='boolean')||fix.stepReplaces[0])
        throw Error('Invalid process state replacement');
      diagram.steps.forEach((step,i)=>step.replacePrevious=fix.stepReplaces[i]);
    }
    if(diagram?.steps&&(fix.before!==undefined||fix.beforeWord!==undefined)){
      if(fix.before===null)delete diagram.setup;
      else{
        const label=Array.isArray(fix.before)&&fix.before.length===1?fix.before[0]:fix.before;
        if(typeof label!=='string'||!Number.isInteger(fix.beforeWord))
          throw Error('Use one setup label and a word before the first step');
        diagram.setup={label,frame:at(fix.beforeWord)};
      }
    }
    if(!diagram||diagram.type!=='comparison'){
      if(diagram?.flight&&fix.labels){
        if(!Array.isArray(fix.labels)||fix.labels.length!==diagram.labels.length)throw Error('Keep the existing flight stages');
        diagram.labels=fix.labels;
        continue;
      }
      if(diagram?.branch&&fix.accents)diagram.accents=fix.accents;
      if(diagram?.steps&&!diagram.branch&&fix.accents!==undefined){
        if(!Array.isArray(fix.accents)||fix.accents.length!==diagram.steps.length)
          throw Error('Use one accent per timed process step');
        diagram.accents=fix.accents;
      }
      if(fix.labels||fix.after||fix.accents&&!diagram?.steps&&!diagram?.branch)
        throw Error('Use stepLabels for a timed process');
      continue;
    }
    if(fix.controlDisabled!==undefined){
      if(!diagram.control||typeof fix.controlDisabled!=='boolean')throw Error('Invalid control state');
      diagram.controlDisabled=fix.controlDisabled;
      if(fix.controlDisabled){
        diagram.presses=[];
        delete diagram.enableCue;
      }
    }
    if(fix.disableAfterLastPress!==undefined){
      if(!diagram?.control||typeof fix.disableAfterLastPress!=='boolean')throw Error('Invalid after-press control state');
      diagram.disableAfterLastPress=fix.disableAfterLastPress;
    }
    if(fix.enableWord!==undefined)diagram.enableCue=at(fix.enableWord);
    // Keep an existing response and its visible result on one clock when
    // an editor only retimes the result. Server-side saves and lost replies
    // can have separate events and must keep their original timing.
    const reply=diagram.route?.reply;
    const tiedResponse=reply!==undefined&&!diagram.route.lost&&reply===diagram.cue;
    const responseWord=fix.finalWord??(!fix.final?fix.changeWord:undefined);
    if(tiedResponse&&fix.route===undefined&&responseWord!==undefined){
      diagram.route.reply=at(responseWord);
      if(scene.titleCue===reply&&fix.titleWord===undefined)scene.titleCue=diagram.route.reply;
    }
    if(fix.route===null)delete diagram.route;
    else if(fix.route){
      const {from,to,sendWord,replyStartWord,replyWord,arrivalAtCut,lost,scope}=fix.route;
      if(arrivalAtCut!==undefined&&(arrivalAtCut!==true||replyWord!==undefined||replyStartWord===undefined||lost))
        throw Error('A cut arrival needs a return cue and no other arrival');
      diagram.route={from,to,send:at(sendWord),replyStart:replyStartWord===undefined?undefined:at(replyStartWord),
        reply:arrivalAtCut?scene.frames-1:replyWord===undefined?undefined:at(replyWord),lost,scope};
    }
    for(const key of ['before','labels','after','final','accents','beforeAccents','afterAccents','finalAccents','identifiers','afterIdentifiers','finalIdentifiers']){
      if(fix[key]===undefined)continue;
      if(fix[key]===null&&['after','afterAccents','afterIdentifiers'].includes(key)&&!diagram.final){
        delete diagram[key];
        continue;
      }
      if(!Array.isArray(fix[key])||fix[key].length!==diagram.labels.length)throw Error('Invalid row count');
      diagram[key]=fix[key];
    }
    for(const [key,target] of [['beforeWord','beforeCue'],['changeWord','cue'],['finalWord','finalCue']]){
      if(fix[key]===undefined)continue;
      diagram[target]=at(fix[key]);
    }
    const outcome=diagram?.finalCue??diagram?.cue;
    // Emphasis pulses on a comparison can follow its outcome. Only a control has presses.
    if(diagram?.control&&outcome!==undefined&&diagram.presses?.some(press=>press>outcome))throw Error('Result before action');
  }
  const identities=new Map();
  const originalPhases=new Map();
  for(const shot of original.scenes){
    const item=shot.artifact;
    if(item){
      if(!originalPhases.has(item.id))originalPhases.set(item.id,new Set());
      originalPhases.get(item.id).add(item.phase);
    }
  }
  const revisedPhases=new Map();
  for(const shot of revised.scenes){
    const item=shot.artifact;
    if(!item)continue;
    if(!revisedPhases.has(item.id))revisedPhases.set(item.id,new Set());
    revisedPhases.get(item.id).add(item.phase);
    const identity=[item.sourceText,item.outputText,item.minimumCharacters??0].join('\u0000');
    if(identities.has(item.id)&&identities.get(item.id)!==identity)
      throw Error('One artifact ID must keep the same source and output across scenes');
    identities.set(item.id,identity);
  }
  for(const [id,phases] of originalPhases){
    if((phases.has('input')||phases.has('processing'))&&phases.has('output')){
      const next=revisedPhases.get(id)||new Set();
      if(!(next.has('input')||next.has('processing'))||!next.has('output'))
        throw Error('Keep the source and completed output for the same artifact ID');
    }
  }
  const result=plan.parse(directV2(holdPreviewOutcome(pacePosterClue(stageConceptCloseup(normalizeWorksheets(revised))))));
  if(JSON.stringify(plan.parse(original))===JSON.stringify(result))throw Error('No meaningful edits');
  return result;
}

if(process.argv[1]===new URL(import.meta.url).pathname){
  const dir=resolve(process.argv[2]);
  const current=JSON.parse(readFileSync(resolve(dir,'plan.json')));
  const proposal=JSON.parse(readFileSync(0,'utf8'));
  writeFileSync(resolve(dir,'plan-repaired.json'),JSON.stringify(revise(current,proposal),null,2));
}
