import {z} from 'zod';
import {teachingVisual,prepareTeaching,teachingCues} from './teaching.mjs';

export const environments = {
  studio: {name: 'Editorial studio', tags: ['introduction','teaching','home','mobile','design','question'], reason: 'A quiet wall leaves space for the opening question.'},
  lab: {name: 'Engineering lab', tags: ['flight','motors','drone','rotation','torque','server','api','network','architecture','training','code','data'], reason: 'The clear centre provides room for a technical diagram.'},
  workspace:{name:'Developer workspace',tags:['debug','debugging','review','interview','project','phone','app','android','mobile','desktop','ticket','tickets','timeout','checkout','retry','test','testing'],reason:'A quiet desk keeps the device and its result in view.'},
  stage: {name: 'Presentation stage', tags: ['takeaway','conclusion','summary','result','lesson','invitation','test','verify','check','compare','proof'], reason: 'The warm background separates the takeaway from the demonstration.'}
};
const brief = z.string().trim().min(1).max(86);
// Reel establishing plates have different lighting from the demonstration
// rooms. These tags describe the artwork, independently of episode titles.
export const backdrops={
  hangar:{color:204,tags:['drone','propeller','flight','aircraft','aerodynamics','rotor','motor','aviation']},
  airfield:{color:198,tags:['wind','gust','stability','balance','quadrotor','outdoor','flight','drone']},
  operations:{color:162,tags:['app','phone','mobile','android','api','request','production','debug','server','users','scale']},
  analysis:{color:147,tags:['analysis','architecture','algorithm','reasoning','system','testing','engineering','ai','model','inference','training','machine','network','computing']},
  reading:{color:33,tags:['books','experience','teaching','story','education','reading','literature','history']},
  interview:{color:335,tags:['résumé','resume','recruiter','candidate','interview','portfolio','hiring','recruitment']},
  terrace:{color:16,tags:['career','job','jobs','layoff','laid','transition','opportunity','change','future','city']},
  archive:{color:114,tags:['promotion','promoted','ownership','leadership','records','decisions','management','review']},
  workbench:{color:25,tags:['repair','debug','debugging','troubleshooting','tools','maintenance','hardware','broken']},
  observatory:{color:243,tags:['learning','knowledge','curiosity','science','deeply','research','astronomy','observation']},
  lab:{color:192,tags:['model','artificial','inference','training','machine','network','computing','ai']},
  workspace:{color:164,tags:['development','project','architecture','design','software','tutorial','building','code']},
  studio:{color:275,tags:['presentation','communication','media','creative','video','art','music','photography','coding','verification','judgement','judgment','write']},
  stage:{color:308,tags:['users','production','scalability','monitoring','load','traffic','performance','uptime']}
};
export function selectTheme(topic,seed){
  const words=new Set(topic.toLowerCase().match(/[\p{L}]+/gu)??[]);
  const headline=new Set(topic.split('\n')[0].toLowerCase().match(/[\p{L}]+/gu)??[]);
  // The legacy lab is a cyan-neon set. Keep it available to stored plans,
  // but ground new editorial episodes in the approved physical rooms.
  const ranked=Object.entries(backdrops).filter(([name])=>name!=='lab').map(([name,entry])=>({
    name,score:entry.tags.filter(tag=>words.has(tag)).length+2*entry.tags.filter(tag=>headline.has(tag)).length
  })).sort((a,b)=>b.score-a.score);
  const matches=ranked.filter(item=>item.score===ranked[0].score);
  const backdrop=matches[seed[2]%matches.length].name;
  const color=(backdrops[backdrop].color+seed[3]%31-15+360)%360;
  return {backdrop,color};
}
export function rotateSceneBackdrops(input,topic){
  const result=plan.parse(input);
  if(result.height!==1920||!result.theme)return result;
  const tokens=text=>new Set((text??'').toLowerCase().match(/[\p{L}]+/gu)??[]);
  const topicWords=tokens(topic);
  const physical=['drone','propeller','rotor','flight','aircraft','motor','hardware'].some(word=>topicWords.has(word));
  let previous=result.theme.backdrop;
  let lastChange=0;
  for(const [index,shot] of result.scenes.entries()){
    if(shot.reason.startsWith('Selected by the viewer.')){
      shot.backdrop=shot.backdrop??shot.environment;
      if(shot.backdrop!==previous)lastChange=index;
      previous=shot.backdrop;
      continue;
    }
    if(physical&&shot.type!=='conclusion'&&(shot.diagram?.flight||shot.environment==='lab')){
      const prior=result.scenes[index-1];
      const newChapter=index-lastChange>=3&&shot.diagram?.flight&&prior?.diagram?.flight&&
        shot.diagram.flight!==prior.diagram.flight;
      shot.backdrop=newChapter?(previous==='hangar'?'airfield':'hangar'):previous;
      if(shot.backdrop!==previous)lastChange=index;
      previous=shot.backdrop;
      continue;
    }
    if(shot.type==='conclusion'||shot.environment==='stage'&&!shot.diagram?.control){
      // A takeaway or branded stage belongs to the topic's visual world.
      shot.backdrop=result.theme.backdrop;
      continue;
    }
    if(!physical&&shot.environment==='stage'&&shot.diagram?.control){
      shot.backdrop=result.theme.backdrop==='workspace'?'operations':'workspace';
      previous=shot.backdrop;
      lastChange=index;
      continue;
    }
    if(!['establishing','detail'].includes(shot.type)){
      if(!physical&&!shot.diagram?.flight&&shot.environment==='lab'&&
        ['comparison','explanation'].includes(shot.type)){
        const prior=result.scenes[index-1];
        const newProcess=shot.diagram?.type==='flow'&&!!shot.diagram.steps?.length&&prior?.diagram?.type!=='flow';
        if(prior?.environment==='lab'&&['comparison','explanation'].includes(prior.type)&&
           prior.backdrop&&!newProcess){
          // Keep one demonstration in one room. A new establishing/detail
          // shot or an explicit viewer choice can start a new setting.
          shot.backdrop=prior.backdrop;
          previous=shot.backdrop;
          continue;
        }
        const labels=[shot.title,shot.afterTitle,shot.diagram?.labels?.join(' '),shot.diagram?.steps?.map(step=>step.label).join(' ')].join(' ');
        const sceneWords=tokens(labels);
        const device=shot.diagram?.surface==='device'||shot.diagram?.icon==='phone'||
          ['phone','mobile','app','checkout','payment','transaction','screen'].some(word=>sceneWords.has(word));
        const candidate=newProcess?'analysis':device?'operations':'analysis';
        shot.backdrop=newProcess||candidate===previous||index===1||index-lastChange>=2?candidate:previous;
        if(shot.backdrop!==previous)lastChange=index;
        previous=shot.backdrop;
      }
      continue;
    }
    const prior=result.scenes[index-1];
    if(prior?.diagram?.flight&&shot.diagram?.flight&&prior.diagram.flight===shot.diagram.flight){
      shot.backdrop=prior.backdrop??previous;
      continue;
    }
    if(index>0&&index-lastChange<2){
      shot.backdrop=previous;
      continue;
    }
    const sceneWords=tokens([shot.title,shot.afterTitle,shot.diagram?.labels?.join(' '),shot.reason].join(' '));
    const ranked=Object.entries(backdrops).filter(([name])=>name!=='lab').map(([name,item])=>({name,
      score:item.tags.reduce((sum,tag)=>sum+(topicWords.has(tag)?1:0)+(sceneWords.has(tag)?3:0),0)+
        (name===result.theme.backdrop?2:0)})).sort((a,b)=>b.score-a.score||a.name.localeCompare(b.name));
    // A secondary setting must still match the story, even when rotation is due.
    const relevant=ranked.filter(item=>item.score>=3&&item.score>=ranked[0].score-6);
    const choice=index>0&&relevant.length>1?relevant.find(item=>item.name!==previous)??relevant[0]:relevant[0];
    shot.backdrop=choice?.name??result.theme.backdrop;
    if(shot.backdrop!==previous)lastChange=index;
    previous=shot.backdrop;
  }
  return plan.parse(result);
}
export function preserveTraceIdentity(input){
  const result=plan.parse(input);
  if(result.productionVersion!==2)return result;
  for(const shot of result.scenes){
    const diagram=shot.diagram;
    if(!diagram||diagram.traceBack||diagram.type!=='flow'||diagram.surface!=='console'||
       !diagram.steps?.length||!/(?:trace back|backtrace|backward trace)/i.test(diagram.setup?.label??'')||
       !diagram.steps[0].label.includes('←'))continue;
    diagram.traceBack=true;
    diagram.traceAnswer=diagram.steps[0].label.split('←')[0].trim();
  }
  return plan.parse(result);
}
export function retainTraceIdentity(input,ancestor){
  const result=plan.parse(input);
  const prior=preserveTraceIdentity(ancestor);
  if(result.productionVersion!==2)return result;
  for(const [index,shot] of result.scenes.entries()){
    const before=prior.scenes[index];
    if(!before?.diagram?.traceBack||!shot.diagram||shot.diagram.traceBack||
      shot.diagram.type!==before.diagram.type||shot.diagram.surface!==before.diagram.surface||
      shot.words.map(word=>word.text).join(' ')!==before.words.map(word=>word.text).join(' '))continue;
    shot.diagram.traceBack=true;
    shot.diagram.traceAnswer=before.diagram.traceAnswer;
  }
  return plan.parse(result);
}
export function diversifyEvidenceSurfaces(input){
  const result=plan.parse(input);
  if(result.height!==1920||!result.reelStyle)return result;
  const comparisons=result.scenes.filter(shot=>shot.diagram?.type==='comparison');
  const eligible=result.scenes.filter(shot=>shot.diagram?.type==='comparison'&&shot.diagram.labels.length===2&&
    !shot.diagram.route);
  if(comparisons.length<3||!eligible.length)return result;
  const terms={
    document:['resume','bullet','portfolio','claim','report'],
    receipt:['order','orders','purchase','payment','transaction','receipt'],
    timeline:['retry','retrying','twice','before','after','first','second','again','sequence','reload','reloading','refresh'],
    console:['log','logs','code','exception','stack','terminal','trace'],
    device:['phone','app','mobile','tap','screen','checkout','browser'],
    diagnostic:['check','verify','diagnose','inspect','debug','troubleshoot','installed'],
    blueprint:['model','architecture','network','layer','layers','database','constraint','server','motor','mechanism']
  };
  let lastStyled=-2;
  for(const [index,shot] of result.scenes.entries()){
    const d=shot.diagram;
    if(!d||!eligible.includes(shot)||d.surface){
      if(d?.surface)lastStyled=index;
      continue;
    }
    if(index-lastStyled<2)continue;
    if(d.control){
      const words=new Set((shot.title+' '+d.labels.join(' ')+' '+d.control).toLowerCase().match(/[a-z]+/g)??[]);
      if(['app','tracker','browser','phone','screen','mobile','checkout','order','orders'].some(word=>words.has(word))){
        d.surface='device';delete d.icon;
        if(shot.camera==='push')d.layout='stack';
        lastStyled=index;
      }
      continue;
    }
    const comparedStates=[d.labels,d.before,d.after,d.final].filter(Boolean);
    if(comparedStates.every(rows=>measurementRows(rows))){
      d.surface='metrics';delete d.icon;lastStyled=index;continue;
    }
    const titleWords=new Set(shot.title.toLowerCase().match(/[a-z]+/g)??[]);
    const labelWords=new Set(d.labels.join(' ').toLowerCase().match(/[a-z]+/g)??[]);
    const iconSurface={phone:'device',book:'document',chip:'blueprint'}[d.icon];
    const ranked=Object.entries(terms).map(([name,tags])=>({name,score:
      3*tags.filter(tag=>labelWords.has(tag)).length+tags.filter(tag=>titleWords.has(tag)).length+
      (name===iconSurface?1:0)+(name==='document'&&['resume','bullet','portfolio','report'].some(tag=>titleWords.has(tag))?4:0)+
      (name==='receipt'&&['order','orders','purchase','payment','transaction','receipt'].some(tag=>labelWords.has(tag))?2:0)}))
      .sort((a,b)=>b.score-a.score);
    const selected=ranked[0].score?ranked[0].name:iconSurface;
    if(selected){
      d.surface=selected;delete d.icon;
      if(selected==='device'&&shot.camera==='push')d.layout='stack';
      lastStyled=index;
    }
  }
  return plan.parse(result);
}
export function holdPreviewOutcome(input,minFrames=42){
  const result=plan.parse(input);
  if(result.height!==1920||!result.reelStyle)return result;
  for(const shot of result.scenes){
    const d=shot.diagram;
    const cue=shot.titleCue;
    if(!d||d.type!=='comparison'||d.control||d.route||!Array.isArray(d.states)||
       !/\bpreview\b/iu.test(shot.title)||!/\breplay\b/iu.test(shot.afterTitle??'')||!Number.isInteger(cue))continue;
    const prior=d.states.filter(state=>state.frame<cue).at(-1);
    const reset=d.states.find(state=>state.frame===cue);
    if(!prior||!reset||JSON.stringify(prior.rows)===JSON.stringify(reset.rows))continue;
    const last=d.states.at(-1).frame;
    const target=Math.min(shot.frames-1-(last-cue),Math.max(cue,prior.frame+minFrames));
    if(target<=cue)continue;
    const shift=target-cue;
    shot.titleCue=target;
    for(const state of d.states)if(state.frame>=cue)state.frame+=shift;
    for(const key of ['cue','resultCue','finalCue'])if(d[key]!==undefined&&d[key]>=cue)d[key]+=shift;
  }
  return plan.parse(result);
}
export function holdLateFlowOutcome(input,minFrames=30){
  const result=plan.parse(input);
  if(result.height!==1920||!result.reelStyle)return result;
  let budget=Math.min(72,MAX_EPISODE_FRAMES-result.scenes.reduce((total,scene)=>total+scene.frames,0));
  for(let index=0;index<result.scenes.length-1&&budget>=12;index++){
    const scene=result.scenes[index];
    const lastStep=scene.diagram?.steps?.at(-1);
    const lastWord=scene.words.at(-1);
    if(scene.diagram?.type!=='flow'||!scene.diagram.setup||scene.pauseAfterFrames||
       !lastStep||!lastWord||scene.frames-Math.ceil(lastWord.end*30)>9||
       Math.abs(lastStep.frame-Math.round(lastWord.start*30))>3)continue;
    const missing=minFrames-(scene.frames-lastStep.frame);
    if(missing<=0)continue;
    const added=Math.max(12,Math.min(24,missing));
    if(added>budget)continue;
    scene.pauseAfterFrames=added;
    scene.frames+=added;
    budget-=added;
  }
  return plan.parse(result);
}
export function diversifyProcessSurfaces(input){
  const result=plan.parse(input);
  if(result.height!==1920||!result.reelStyle)return result;
  const tokens=text=>new Set((text??'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'')
    .toLowerCase().match(/[a-z_]+/g)??[]);
  for(const shot of result.scenes){
    const diagram=shot.diagram;
    if(diagram?.type!=='flow'||!diagram.steps||diagram.surface)continue;
    const words=tokens([shot.title,...diagram.steps.map(step=>step.label)].join(' '));
    const has=(...terms)=>terms.some(term=>words.has(term));
    if(has('resume','bullet','portfolio','document','report','application'))diagram.surface='document';
    else if(has('median','metric','metrics','architecture','network','controller','motor','indexed'))diagram.surface='blueprint';
    else if(has('query','sql','explain','scan','trace','log','logs','terminal','code',
      'falsy','undefined','nullish','fallback','operator'))diagram.surface='console';
  }
  return plan.parse(result);
}
export function normalizeWorksheets(input){
  const result=plan.parse(input);
  for(const shot of result.scenes){
    const diagram=shot.diagram;
    if(diagram?.type!=='flow'||!diagram.steps||diagram.branch)continue;
    const unanswered=diagram.purpose==='worksheet'||diagram.steps.every(step=>step.label.includes('?'));
    if(!unanswered)continue;
    diagram.purpose='worksheet';
    diagram.steps=diagram.steps.map(step=>({...step,
      label:step.label.replace(/\s*(?:_{2,}|\.{3,}|…+)\s*$/u,'').trim()}));
    diagram.labels=diagram.steps.map(step=>step.label);
    diagram.accents=diagram.steps.map(()=>'neutral');
  }
  return plan.parse(result);
}
export function retainPhysicalSubject(input){
  const result=plan.parse(input);
  for(let index=1;index<result.scenes.length-1;index++){
    const shot=result.scenes[index];
    const diagram=shot.diagram;
    if(diagram?.type!=='flow'||!diagram.steps?.length||diagram.subjectFlight)continue;
    if(!result.scenes[index-1].diagram?.flight||!result.scenes[index+1].diagram?.flight)continue;
    const text=[shot.title,...shot.words.map(word=>word.text),...diagram.steps.map(step=>step.label)].join(' ');
    if(!/\b(?:yaw|spin\w*|turn\w*|rotat\w*|twist\w*|stripe|torque)\b/i.test(text))continue;
    // Keep the same physical subject visible across a timed explanation.
    // Its spoken labels and word cues stay exactly as recorded.
    diagram.subjectFlight='coast';
    if(shot.character)shot.character.guide=true;
  }
  return plan.parse(result);
}
export function pacePosterClue(input){
  // The cue is measured from the narration. A headline that previews the
  // answer does not authorize showing it before the corresponding word.
  // Retain this adapter for older callers without changing stored plans.
  return plan.parse(input);
}
export function stageConceptCloseup(input){
  const result=plan.parse(input);
  if(result.height!==1920||!result.depthStyle||result.scenes.some(s=>s.type==='detail'))return result;
  let staged=false;
  for(let i=2;i<result.scenes.length-1;i++){
    const shot=result.scenes[i];
    const prior=result.scenes.slice(i-2,i);
    if(staged||shot.type!=='explanation'||shot.diagram?.type!=='flow'||
       !['console','document','blueprint'].includes(shot.diagram.surface)||
       prior.some(s=>!s.diagram)||shot.diagram.flight)continue;
    shot.type='detail';
    shot.camera='push';
    if(shot.character)shot.character.guide=true;
    staged=true;
  }
  return plan.parse(result);
}
const accents=z.array(z.enum(['blue','gold','red','green','mint','yellow','neutral'])).max(6).optional();
const flight=z.enum(['assembly','spin','slow','balanced','gust','tilt','controller','motor','lift','roll','flow','boost']);
const diagram = z.object({
  type:z.enum(['rotors','balance','lift','flow','comparison','chart','code','equation','timeline','network','transformer']),
  labels:z.array(brief).max(6).default([]),
  teaching:teachingVisual.optional(),
  before:z.array(brief).max(6).optional(),
  beforeCue:z.number().int().positive().optional(),
  after:z.array(brief).max(6).optional(),
  final:z.array(brief).max(6).optional(),
  finalCue:z.number().int().nonnegative().optional(),
  accents,beforeAccents:accents,afterAccents:accents,finalAccents:accents,
  identifiers:accents,afterIdentifiers:accents,finalIdentifiers:accents,
  layout:z.enum(['stack','pair']).optional(),
  surface:z.enum(['receipt','document','console','timeline','metrics','device','diagnostic','blueprint']).optional(),
  surfaceAfter:z.literal('diagnostic').optional(),
  surfaceCue:z.number().int().nonnegative().optional(),
  flight:flight.optional(),afterFlight:flight.optional(),lowSide:z.enum(['left','right']).optional(),
  labelCue:z.number().int().nonnegative().optional(),
  actionCue:z.number().int().nonnegative().optional(),
  reference:z.object({kind:z.literal('horizon-drift'),compareCue:z.number().int().nonnegative(),
    horizonCue:z.number().int().nonnegative(),levelCue:z.number().int().nonnegative()}).optional(),
  subjectFlight:z.literal('coast').optional(),
  levelCue:z.number().int().nonnegative().optional(),
  challenge:z.object({frame:z.number().int().nonnegative(),side:z.enum(['left','right']),answer:z.number().int().nonnegative()}).optional(),
  diagonalCue:z.number().int().nonnegative().optional(),
  previewCue:z.number().int().nonnegative().optional(),
  control:brief.optional(),
  controlDisabled:z.boolean().optional(),
  disableAfterLastPress:z.boolean().optional(),
  enableCue:z.number().int().nonnegative().optional(),
  route:z.object({from:brief.max(16),to:brief.max(16),send:z.number().int().nonnegative(),
    replyStart:z.number().int().nonnegative().optional(),reply:z.number().int().nonnegative().optional(),lost:z.boolean().optional(),
    scope:z.enum(['device','network']).optional()}).optional(),
  steps:z.array(z.object({label:brief.max(36),frame:z.number().int().nonnegative(),replacePrevious:z.boolean().optional()})).min(2).max(3).optional(),
  relation:z.literal('contrast').optional(),
  connected:z.boolean().optional(),
  traceBack:z.boolean().optional(),
  traceAnswer:brief.max(36).optional(),
  purpose:z.literal('worksheet').optional(),
  setup:z.object({label:brief.max(36),frame:z.number().int().nonnegative()}).optional(),
  branch:z.boolean().optional(),
  presses:z.array(z.number().int().nonnegative()).max(3).optional(),
  states:z.array(z.object({frame:z.number().int().nonnegative(),rows:z.array(brief).length(2),
    accents:accents})).min(2).max(5).optional(),
  icon:z.enum(['mug','box','book','chip','phone','timer','chat','target']).optional(),
  values:z.array(z.number().finite()).max(6).optional(),
  cue:z.number().int().nonnegative().optional(),
  resultCue:z.number().int().nonnegative().optional()
});
const character=z.object({id:z.literal('bit'),guide:z.boolean().optional(),position:z.enum(['left','right','center']),gesture:z.enum(['Greet','Talk','PointRight','PointLeft','Celebrate','Idle']),cue:z.number().int().nonnegative().default(0)});
const textArtifact=z.object({
  id:z.string().trim().min(1).max(24),phase:z.enum(['preview','input','processing','output']),
  sourceText:z.string().trim().min(1).max(1600),excerpt:z.string().trim().min(1).max(140),
  outputText:z.string().trim().min(1).max(160),highlight:z.string().trim().min(1).max(48).optional(),
  minimumCharacters:z.preprocess(value=>value===null?undefined:value,z.number().int().min(1).max(1600).optional()),
  view:z.enum(['pair','source','result','compare']).optional(),
  revealCue:z.number().int().nonnegative().optional(),
  compareCue:z.number().int().nonnegative().optional(),
  statusStates:z.array(z.object({frame:z.number().int().nonnegative(),text:brief.max(36)})).max(5).optional()
}).superRefine((item,ctx)=>{
  const compact=value=>value.replace(/\s+/g,' ').trim().toLowerCase();
  if(!compact(item.sourceText).includes(compact(item.excerpt)))
    ctx.addIssue({code:'custom',message:'The visible excerpt must occur in the full source text'});
  if(item.minimumCharacters&&item.sourceText.length<item.minimumCharacters)
    ctx.addIssue({code:'custom',message:'The source text is shorter than its stated input minimum'});
  if(item.highlight&&!compact(item.excerpt).includes(compact(item.highlight)))
    ctx.addIssue({code:'custom',message:'The highlighted condition must occur in the visible excerpt'});
});
export const MAX_EPISODE_FRAMES=75*30;
export const scene=z.object({
  type:z.enum(['establishing','presenter','explanation','detail','comparison','conclusion']),
  frames:z.number().int().positive().max(MAX_EPISODE_FRAMES),
  pauseAfterFrames:z.number().int().min(12).max(24).optional(),
  environment:z.enum(['studio','lab','stage','workspace']), reason:brief,
  backdrop:z.enum(Object.keys(backdrops)).optional(),
  camera:z.enum(['locked','push','pan']), title:brief,
  discovery:z.boolean().optional(),
  openingPlate:z.boolean().optional(),
  posterObject:z.enum(['quad','phone','chip','folder','book','box','target']).optional(),
  posterClue:z.object({before:brief.max(24),after:brief.max(24),pending:brief.max(32).optional(),cue:z.number().int().nonnegative(),
    kind:z.enum(['contrast','sequence']).optional()}).optional(),
  openingFocus:brief.max(34).regex(/^[^\r\n]+$/).optional(),
  wordHighlights:z.boolean().optional(),
  emphasis:z.array(z.number().nonnegative()).max(3).optional(),
  mouth:z.array(z.object({shape:z.string().max(8),start:z.number().nonnegative(),end:z.number().positive()})).optional(),
  invitation:z.object({app:brief,simple:z.boolean().optional(),url:z.string().url().max(512).optional(),hook:z.string().max(44),language:z.enum(['english','hinglish']),
    cue:z.number().int().nonnegative().optional()}).optional(),
  subtitle:brief.optional(), afterTitle:brief.optional(), titleCue:z.number().int().nonnegative().optional(), character:character.optional(),diagram:diagram.optional(),artifact:textArtifact.optional(),
  finalTitle:brief.optional(),finalTitleCue:z.number().int().nonnegative().optional(),
  captions:z.array(z.object({start:z.number().nonnegative(),end:z.number().positive(),
    words:z.array(z.object({text:z.string(),start:z.number().nonnegative(),end:z.number().positive(),literal:z.boolean().optional()})).min(1)})).optional(),
  words:z.array(z.object({text:z.string(),start:z.number().nonnegative(),end:z.number().positive()})).default([])
}).superRefine((s,ctx)=>{
  if(s.diagram?.teaching&&s.diagram.teaching.kind!=='request-path'&&s.diagram.control)ctx.addIssue({code:'custom',message:'Only a request path supports a teaching action button'});
  if(s.diagram?.teaching&&(s.artifact||s.openingPlate||s.invitation))ctx.addIssue({code:'custom',message:'Teaching visual cannot overlap an artifact, cover or invitation'});
  if(s.diagram?.teaching&&teachingCues(s.diagram.teaching).some(f=>f>=s.frames))ctx.addIssue({code:'custom',message:'Teaching cue outside scene'});
  if(s.artifact?.revealCue!==undefined&&s.artifact.revealCue>=s.frames)
    ctx.addIssue({code:'custom',message:'Artifact result cue outside scene'});
  if(s.artifact?.compareCue!==undefined&&s.artifact.compareCue>=s.frames)
    ctx.addIssue({code:'custom',message:'Artifact comparison cue outside scene'});
  if(s.artifact?.statusStates?.some((state,i,all)=>state.frame>=s.frames||i>0&&state.frame<=all[i-1].frame))
    ctx.addIssue({code:'custom',message:'Artifact status cues must increase within the scene'});
  if(s.character?.position==='center'&&s.diagram)ctx.addIssue({code:'custom',message:'Centre presenter cannot cover a diagram'});
  if((s.invitation?.cue??0)>=s.frames)ctx.addIssue({code:'custom',message:'Invitation outside scene'});
  if(s.diagram?.surface){
    const comparison=s.diagram.type==='comparison'&&s.diagram.labels.length===2&&
      !s.diagram.route&&!s.diagram.icon&&(!s.diagram.control||s.diagram.surface==='device');
    const process=s.diagram.type==='flow'&&s.diagram.steps?.length>=2&&!s.diagram.branch&&
      ['console','document','blueprint'].includes(s.diagram.surface);
    if(!comparison&&!process)ctx.addIssue({code:'custom',message:'A custom surface needs two plain comparison rows or a supported timed process'});
  }
  if(s.diagram?.surfaceAfter!==undefined||s.diagram?.surfaceCue!==undefined){
    const d=s.diagram;
    if(d?.type!=='comparison'||d.surface!=='device'||d.surfaceAfter!=='diagnostic'||
      !Number.isInteger(d.surfaceCue)||d.surfaceCue>=s.frames||!d.presses?.length||
      d.presses?.some(frame=>frame>=d.surfaceCue))
      ctx.addIssue({code:'custom',message:'A diagnostic view must follow a measured device action inside the scene'});
  }
  if(s.diagram?.afterFlight&&(!s.diagram.flight||s.diagram.cue===undefined))
    ctx.addIssue({code:'custom',message:'A flight transition needs a measured cue'});
  if(s.diagram?.labelCue!==undefined&&(!s.diagram.afterFlight||s.diagram.labels.length!==2||
    s.diagram.labelCue>=s.frames||s.diagram.afterFlight!=='gust'&&s.diagram.labelCue>s.diagram.cue))
    ctx.addIssue({code:'custom',message:'A flight stage label must precede the physical change, except a gust followed by its measured sensor explanation'});
  if(s.diagram?.actionCue!==undefined&&(!['controller','tilt'].includes(s.diagram.flight)||
    s.diagram.afterFlight!=='roll'||s.diagram.actionCue>s.diagram.cue))
    ctx.addIssue({code:'custom',message:'A controller action must precede its body response'});
  if(['tilt','boost'].includes(s.diagram?.flight)||['tilt','boost'].includes(s.diagram?.afterFlight)){
    if(!s.diagram.lowSide)ctx.addIssue({code:'custom',message:'A held tilt or boost needs the dipped side'});
  }
  const reference=s.diagram?.reference;
  if(reference&&(s.diagram.flight!=='balanced'||s.diagram.afterFlight!=='flow'||
    !(reference.compareCue<reference.horizonCue&&reference.horizonCue<reference.levelCue&&
      reference.levelCue<s.diagram.cue&&s.diagram.cue<s.frames)))
    ctx.addIssue({code:'custom',message:'Horizon drift needs ordered, measured reference and flow cues'});
  if(s.diagram?.subjectFlight&&(s.diagram.type!=='flow'||!s.diagram.steps?.length))
    ctx.addIssue({code:'custom',message:'A physical process needs timed steps'});
  const challenge=s.diagram?.challenge;
  const level=s.diagram?.levelCue;
  if(level!==undefined&&(s.diagram.afterFlight!=='roll'||level<=s.diagram.cue||level>=(challenge?.frame??s.frames)))
    ctx.addIssue({code:'custom',message:'Level recovery must finish before the next challenge'});
  if(challenge&&(s.diagram.afterFlight!=='roll'||challenge.frame<=s.diagram.cue||challenge.answer<=challenge.frame||challenge.answer>=s.frames))
    ctx.addIssue({code:'custom',message:'A second roll needs a later question and answer'});
  if(s.diagram?.diagonalCue!==undefined&&(s.diagram.flight!=='assembly'||s.diagram.diagonalCue>=(s.diagram.afterFlight?s.diagram.cue:s.frames)))
    ctx.addIssue({code:'custom',message:'Mark the diagonal during assembly'});
  if(s.diagram?.before&&(s.diagram.type!=='comparison'||s.diagram.before.length!==s.diagram.labels.length||
    !s.diagram.beforeCue||s.diagram.beforeCue>=(s.diagram.cue??s.frames)))
    ctx.addIssue({code:'custom',message:'Invalid setup state'});
  if((s.character?.cue??0)>=s.frames||(s.diagram?.cue??0)>=s.frames||(s.diagram?.resultCue??0)>=s.frames||(s.diagram?.finalCue??0)>=s.frames)ctx.addIssue({code:'custom',message:'Cue outside scene'});
  const states=s.diagram?.states;
  if(states&&(s.diagram.type!=='comparison'||states.some((item,i)=>item.frame>=s.frames||
      i>0&&item.frame<=states[i-1].frame||item.accents&&item.accents.length!==item.rows.length)))
    ctx.addIssue({code:'custom',message:'Card states need two rows and ascending spoken cues'});
  if(s.posterClue&&(!s.openingPlate||s.posterClue.cue>=s.frames||s.posterClue.before===s.posterClue.after))
    ctx.addIssue({code:'custom',message:'A poster clue needs two distinct states inside the opening shot'});
  if(s.posterClue&&s.posterObject!=='phone'&&
      [s.posterClue.before,s.posterClue.after].some(value=>value.length>18))
    ctx.addIssue({code:'custom',message:'Non-phone poster labels must fit in 18 characters'});
  if(s.diagram?.final&&(s.diagram.finalCue===undefined||s.diagram.finalCue<=(s.diagram.cue??0)))ctx.addIssue({code:'custom',message:'Final state precedes the action'});
  const route=s.diagram?.route;
  if(s.diagram?.controlDisabled&&(!s.diagram.control||s.diagram.presses?.length))
    ctx.addIssue({code:'custom',message:'A disabled control cannot be pressed'});
  if(s.diagram?.disableAfterLastPress&&(!s.diagram.control||!s.diagram.presses?.length||s.diagram.controlDisabled))
    ctx.addIssue({code:'custom',message:'A control needs a press before it can stay disabled'});
  const enable=s.diagram?.enableCue;
  if(enable!==undefined&&(!s.diagram.control||s.diagram.controlDisabled||enable>=s.frames||s.diagram.presses?.some(press=>press<enable)))
    ctx.addIssue({code:'custom',message:'A control must be enabled before its first press'});
  if(s.diagram?.beforeAccents&&(!s.diagram.before||s.diagram.beforeAccents.length!==s.diagram.labels.length))
    ctx.addIssue({code:'custom',message:'Setup colors require matching rows'});
  if(route&&(s.diagram.type!=='comparison'||s.diagram.labels.length!==2||route.send>=s.frames||
      (route.replyStart!==undefined&&(route.reply===undefined||route.replyStart<=route.send||route.replyStart>=route.reply))||
      (route.reply!==undefined&&(route.reply<=route.send||route.reply>=s.frames))||route.lost&&route.reply===undefined))
    ctx.addIssue({code:'custom',message:'Invalid transmission timing'});
  const steps=s.diagram?.steps;
  if(s.diagram?.setup&&(!steps||s.diagram.setup.frame>=steps[0].frame))
    ctx.addIssue({code:'custom',message:'The setup must precede the first process step'});
  if(s.diagram?.branch&&steps?.length!==3)ctx.addIssue({code:'custom',message:'A decision requires a question and two outcomes'});
  if(s.diagram?.branch&&s.diagram.accents&&s.diagram.accents.length!==2)ctx.addIssue({code:'custom',message:'A decision needs one color per outcome'});
  if(steps&&!s.diagram.branch&&s.diagram.accents&&s.diagram.accents.length!==steps.length)
    ctx.addIssue({code:'custom',message:'A timed process needs one color per step'});
  if(s.diagram?.purpose==='worksheet'&&(!steps||s.diagram.type!=='flow'||s.diagram.branch||
    s.diagram.accents?.some(color=>color!=='neutral')||steps.some(step=>/_{2,}|\.{3,}|…+/u.test(step.label))))
    ctx.addIssue({code:'custom',message:'An unanswered worksheet needs neutral prompts without filler'});
  if(steps&&(s.diagram.type!=='flow'||steps.some((step,i)=>step.frame>=s.frames||i>0&&step.frame<=steps[i-1].frame)))
    ctx.addIssue({code:'custom',message:'Invalid flow sequence'});
  if(steps?.[0]?.replacePrevious)ctx.addIssue({code:'custom',message:'The first process state cannot replace a prior state'});
  if(s.diagram?.relation&&!(s.diagram.type==='flow'&&steps?.length===2&&!s.diagram.branch))
    ctx.addIssue({code:'custom',message:'A contrast needs exactly two timed observations'});
  if(s.diagram?.connected&&!(s.diagram.type==='flow'&&steps?.length>=2&&!s.diagram.branch&&!s.diagram.relation&&!s.diagram.purpose&&!steps.some(step=>step.replacePrevious)))
    ctx.addIssue({code:'custom',message:'A connected process requires explicit forward steps, without a contrast or replacement'});
  if((s.titleCue??0)>=s.frames)ctx.addIssue({code:'custom',message:'Heading change outside scene'});
  if((s.finalTitle||s.finalTitleCue!==undefined)&&(!s.finalTitle||
      s.finalTitleCue===undefined||s.finalTitleCue>=s.frames||s.finalTitleCue<=(s.titleCue??s.diagram?.cue??0)))
    ctx.addIssue({code:'custom',message:'Invalid final heading cue'});
  if(s.words.some(w=>w.start>=w.end||w.end>s.frames/30+.001))ctx.addIssue({code:'custom',message:'Speech outside scene'});
});
export const plan=z.object({
  version:z.literal(1), fps:z.literal(30),width:z.union([z.literal(1280),z.literal(1080)]),height:z.union([z.literal(720),z.literal(1920)]),
  scenes:z.array(scene).min(1).max(24),
  mascot:z.enum(['illustrated','rive','blender']).default('illustrated'),
  reelStyle:z.literal('editorial').optional(),
  depthStyle:z.boolean().optional(),
  productionVersion:z.literal(2).optional(),
  theme:z.object({color:z.number().int().min(0).max(359),backdrop:z.enum(Object.keys(backdrops))}).optional(),
  layers:z.object({lighting:z.boolean(),parallax:z.boolean(),captions:z.boolean()}).default({lighting:true,parallax:true,captions:true})
}).refine(p=>p.scenes.every((s,i)=>(!s.openingFocus&&!s.openingPlate)||i===0&&p.height===1920),'Opening treatment is reserved for the first Reel shot')
  .refine(p=>{
    const seen=new Map();
    for(const shot of p.scenes){
      const item=shot.artifact;
      if(!item)continue;
      const identity=[item.sourceText,item.outputText,item.minimumCharacters??0].join('\u0000');
      if(seen.has(item.id)&&seen.get(item.id)!==identity)return false;
      seen.set(item.id,identity);
    }
    return true;
  },'One artifact ID must keep the same source and output across scenes')
  .refine(p=>!p.reelStyle||p.height===1920,'Editorial styling requires a Reel')
  .refine(p=>p.width===1280?p.height===720:p.height===1920,'Unsupported output format')
  .refine(p=>p.scenes.reduce((n,s)=>n+s.frames,0)<=MAX_EPISODE_FRAMES,'Maximum episode length is 75 seconds');

export function headingAt(scene,frame){
  if(scene.finalTitle&&frame>=scene.finalTitleCue)return scene.finalTitle;
  // A close-up heading belongs to the close-up, not to the preparatory state.
  if(scene.afterTitle&&scene.artifact?.phase==='input'&&Number.isInteger(scene.artifact.revealCue)&&
     frame<scene.artifact.revealCue&&(scene.titleCue??0)<scene.artifact.revealCue)return scene.title;
  // A motor-correction headline describes a temporary imbalance. Once the
  // measured roll has settled, let the diagram's level state carry the result
  // instead of leaving an obsolete speed claim above it.
  if(scene.afterTitle&&scene.diagram?.afterFlight==='roll'&&!scene.diagram.challenge&&
     frame>=(scene.diagram.cue??Infinity)&&rollMotion(scene.diagram,frame,scene.frames).level)return '';
  if(scene.afterTitle&&frame>=(scene.titleCue??scene.diagram?.cue??scene.frames))return scene.afterTitle;
  return scene.title;
}

export function visualEvidenceLayer(scene,frame){
  if(!scene.artifact)return scene.diagram?'diagram':null;
  const cue=scene.artifact.revealCue;
  if(scene.diagram&&Number.isInteger(cue)&&cue>=0){
    if((scene.artifact.phase==='input'||scene.artifact.phase==='output')&&frame<cue)
      return 'diagram';
    // The verified output gets its own close-up. A later, explicitly timed
    // comparison or failure branch takes the board back for the last beat.
    if(scene.artifact.phase==='output'){
      const next=scene.diagram.states?.find(state=>state.frame>cue)?.frame??scene.diagram.finalCue;
      if(Number.isInteger(next)&&next>cue&&frame>=next)return 'diagram';
    }
  }
  return 'artifact';
}

export function hypotheticalSampleAt(artifact,frame){
  return artifact?.phase==='processing'&&['pair','source'].includes(artifact.view)&&
    Number.isInteger(artifact.compareCue)&&frame>=artifact.compareCue;
}

// A process step may update a state already on screen. Keep its visual slot
// instead of displaying the pending and completed versions simultaneously.
export function processRowsAt(steps,frame){
  const rows=[];
  for(const step of steps??[]){
    if(step.frame>frame)break;
    if(step.replacePrevious&&rows.length)rows[rows.length-1]=step;
    else rows.push(step);
  }
  return rows;
}

export function measurementRows(rows){
  // Only compare explicitly labeled, nonnegative readings on the same scale.
  if(rows.length!==2)return null;
  const data=rows.map(row=>{
    const match=row.trim().match(/^([^\d]{1,34}?)\s*[:•]?\s*((?:≈|~)?\s*([0-9]+(?:\.[0-9]+)?)\s*(ms|s|sec|seconds|minutes|hours|%|KB|MB|GB|fps|px|Hz))$/i);
    if(!match||/[-−–+]\s*$/.test(match[1]))return null;
    return {name:match[1].trim(),display:match[2],value:Number(match[3]),unit:match[4].toLowerCase()};
  });
  if(data.some(d=>!d||!Number.isFinite(d.value))||data[0].unit!==data[1].unit)return null;
  const maximum=Math.max(...data.map(d=>d.value));
  return data.map(d=>({...d,ratio:maximum?d.value/maximum:0}));
}

export function comparisonLines(row){
  const parts=row.split(/\s*•\s*|\n|:\s+/).filter(Boolean);
  const lines=[];
  for(const part of parts){
    let current='';
    for(const word of part.split(/\s+/)){
      // A long dotted path can wrap at a property boundary without
      // shrinking the whole card or breaking the spelling of an identifier.
      const path=word.length>16&&/^[\w$]+(?:\.[\w$]+)+$/.test(word);
      const pieces=path?word.match(/[^.]+\.?/g):[word];
      for(const [index,piece] of pieces.entries()){
        const separator=current&&index===0?' ':'';
        if(current&&current.length+piece.length+separator.length>13){
          lines.push(current);
          current='';
        }
        current+=(current?separator:'')+piece;
      }
    }
    if(current)lines.push(current);
  }
  return {lines,hasLabel:parts.length>1};
}
export function deviceDisplayRow(row){
  // Preserve the authored text while separating a compact outcome status
  // from the value. Device screens render these lines at different sizes.
  return /\s(?:expected|observed|pass|fail|pending)$/iu.test(row)&&/[→⇒]/u.test(row)&&!row.includes('\n')
    ?row.replace(/\s+(expected|observed|pass|fail|pending)$/iu,'\n$1')
    :row;
}
export function comparisonTooDense(diagram){
  const states=[diagram.labels,diagram.before,diagram.after,diagram.final].filter(Boolean);
  return states.some(rows=>rows.some(row=>comparisonLines(row).lines.length>4));
}

export function rollMotion(diagram,frame,frames){
  const {cue,challenge}=diagram;
  const level=diagram.levelCue??Math.ceil(cue+.65*((challenge?.frame??frames)-cue));
  const span=Math.max(1,level-cue);
  const elapsed=Math.max(0,Math.min(span,frame-cue));
  const progress=elapsed/span;
  // Integrate the decreasing boost so the propeller's angle stays continuous
  // when the motor returns to normal speed or a new gust arrives.
  const lead=side=>diagram.flight==='controller'?6*Math.max(0,Math.min(frame,cue)-Math.max(diagram.actionCue??0,diagram[side]??0)):0;
  const recoveryBoost=6*elapsed*(1-progress/2);
  const lowBoost=lead('speedCue')+recoveryBoost;
  const highBoost=lead('slowCue')+recoveryBoost;
  const sign=diagram.lowSide==='left'?-1:1;
  const asking=!!challenge&&frame>=challenge.frame;
  const answer=asking&&frame>=challenge.answer;
  const nextBoost=answer?6*(frame-challenge.answer):0;
  return {
    tilt:12*(1-progress)**.4,level:frame>=level,
    highlight:asking?(answer?challenge.side:null):frame<level?(diagram.lowSide??'right'):null,
    left:frame*10+(sign<0?lowBoost:-highBoost)+(challenge?.side==='left'?nextBoost:-nextBoost),
    right:frame*10+(sign>0?lowBoost:-highBoost)+(challenge?.side==='right'?nextBoost:-nextBoost)
  };
}

export function comparisonAccents(diagram,frame){
  if(diagram.before&&frame<diagram.beforeCue)return diagram.beforeAccents??diagram.accents;
  if(diagram.final&&frame>=diagram.finalCue&&diagram.finalAccents)return diagram.finalAccents;
  if(frame>=(diagram.cue??0)&&diagram.afterAccents)return diagram.afterAccents;
  return diagram.accents;
}

export function comparisonViewAt(diagram,frame){
  const changed=frame>=(diagram.cue??0);
  const settled=Boolean(diagram.final&&frame>=diagram.finalCue);
  const state=diagram.states?.filter(item=>item.frame<=frame).at(-1);
  // The final spoken outcome wins even when the last intermediate card state
  // remains active. Otherwise a valid finalCue never reaches the screen.
  const rows=settled?diagram.final:state?.rows??
    (diagram.before&&frame<diagram.beforeCue?diagram.before:
      changed&&diagram.after?diagram.after:diagram.labels);
  const accents=settled?comparisonAccents(diagram,frame):state?.accents??comparisonAccents(diagram,frame);
  return {rows,accents,changed,settled};
}

export function controlIsDisabled(diagram,frame){
  const last=Math.max(...(diagram.presses??[]),-Infinity);
  return Boolean(diagram.controlDisabled||frame<(diagram.enableCue??0)||
    diagram.disableAfterLastPress&&Number.isFinite(last)&&frame>=last+7);
}

export function incompleteComparisonLabel(row){
  return !row.replace(/[\s._…?—-]/g,'');
}

export function comparisonFallbackAccent(row,initial,editorial){
  if(row===initial||incompleteComparisonLabel(row))return 'neutral';
  return editorial?'blue':'mint';
}

export function transmissionAt(route,frame){
  // The spoken reply times the arrival, including a lost reply that stops mid-route.
  const hasReply=route.reply!==undefined;
  const leg=hasReply?Math.min(18,(route.reply-route.send)/2):18;
  const start=route.replyStart??(hasReply?route.reply-leg:Infinity);
  const returning=hasReply&&frame>=start;
  const duration=route.replyStart===undefined?leg:returning?route.reply-start:Math.min(18,start-route.send);
  const elapsed=returning?frame-start:frame-route.send;
  const t=Math.min(1,Math.max(0,elapsed/duration));
  return {visible:frame>=route.send,returning,progress:t*t*(3-2*t),lost:!!(route.lost&&returning&&t===1)};
}

export function routeScope(route){
  if(route.scope)return route.scope;
  // Older plans have no scope. Recognize only explicit on-device model names;
  // every other endpoint keeps the existing network presentation.
  return /\b(?:local\s+(?:slm|llm|model|inference)|on[- ]device|on (?:this )?(?:phone|device|pixel|android|iphone))\b/iu.test(route.to)
    ?'device':'network';
}

export function speechMotion(beat,rate){
  const origin=beat.start_frame/rate;
  const duration=(beat.end_frame-beat.start_frame)/rate;
  return (beat.visemes??[]).map(v=>({shape:v.text,start:Math.max(0,v.start-origin),end:Math.min(duration,v.end-origin)}))
    .filter(v=>v.start<v.end&&typeof v.shape==='string'&&v.shape.length<=8);
}

export function directPresenter(input){
  // The plan explicitly assigns Bit. Existing hand-authored plans retain their own cast.
  const result=plan.parse(input);
  for(const scene of result.scenes){
    const d=scene.diagram;
    if(!scene.character){
      const position=d?'left':'center';
      scene.character={id:'bit',position,gesture:d?'PointRight':'Talk',cue:d?.cue??0,guide:!!d};
    }
  }
  return plan.parse(result);
}

export function directBlenderPresenter(input){
  const result=plan.parse(input);
  if(result.mascot!=='blender')return result;
  for(const [index,shot] of result.scenes.entries()){
    if(index===1&&result.scenes[0]?.openingPlate&&shot.diagram&&shot.character?.position==='left')
      shot.character.guide=true;
    if(shot.diagram?.afterFlight&&shot.diagram.cue>0&&shot.character)
      shot.character.guide=true;
    if(shot.diagram&&['PointRight','PointLeft'].includes(shot.character?.gesture)){
      // The portrait diagram is above the tabletop-sized presenter. A lateral
      // point misses it, so use the conversational arm cycle instead.
      shot.character.gesture='Talk';
      shot.character.cue=0;
    }
  }
  return plan.parse(result);
}

export function chooseEnvironment(type,text){
  const words=new Set(text.toLowerCase().match(/[a-z]+/g));
  const preferred=type==='conclusion'?'stage':type==='establishing'?'studio':'lab';
  const scores=Object.entries(environments).map(([id,e])=>[id,e.tags.filter(tag=>words.has(tag)).length+(id===preferred?1:0)]);
  return scores.sort((a,b)=>b[1]-a[1])[0][0];
}

// A pickup changes the local clock of the recorded line. Keep approved art
// whenever the displayed narration is unchanged, and move its cues with the
// corresponding spoken words. A small TTS pause must not reselect a surface.
export function retainPickupScenes(current,previous){
  const prior=plan.parse(previous);
  if(prior.width!==current.width||prior.height!==current.height||prior.scenes.length!==current.scenes.length)return current;
  const scenes=current.scenes.map((scene,i)=>{
    const old=prior.scenes[i];
    const unchanged=old.words.length===scene.words.length&&
      old.words.every((word,j)=>word.text===scene.words[j].text);
    if(!unchanged)return scene;
    const kept=structuredClone(old);
    const move=frame=>{
      if(!Number.isInteger(frame)||frame<=0)return frame;
      if(frame>=old.frames-1)return scene.frames-1;
      if(!old.words.length)return Math.max(0,Math.min(scene.frames-1,Math.round(frame*scene.frames/old.frames)));
      let anchor=0;
      for(let j=1;j<old.words.length;j++){
        if(Math.round(old.words[j].start*30)>frame)break;
        anchor=j;
      }
      const before=Math.round(old.words[anchor].start*30);
      const after=Math.round(scene.words[anchor].start*30);
      return Math.max(0,Math.min(scene.frames-1,after+frame-before));
    };
    for(const key of ['titleCue','finalTitleCue'])if(kept[key]!==undefined)kept[key]=move(kept[key]);
    if(kept.posterClue)kept.posterClue.cue=move(kept.posterClue.cue);
    if(kept.character?.cue!==undefined)kept.character.cue=move(kept.character.cue);
    if(kept.invitation?.cue!==undefined)kept.invitation.cue=move(kept.invitation.cue);
    const d=kept.diagram;
    if(d){
      for(const key of ['beforeCue','labelCue','actionCue','cue','resultCue','finalCue','enableCue','diagonalCue','previewCue','levelCue'])
        if(d[key]!==undefined)d[key]=move(d[key]);
      if(d.presses)d.presses=d.presses.map(move);
      if(d.steps)d.steps.forEach(step=>step.frame=move(step.frame));
      if(d.states)d.states.forEach(state=>state.frame=move(state.frame));
      if(d.setup)d.setup.frame=move(d.setup.frame);
      if(d.route)for(const key of ['send','replyStart','reply'])if(d.route[key]!==undefined)d.route[key]=move(d.route[key]);
      if(d.challenge)for(const key of ['frame','answer'])if(d.challenge[key]!==undefined)d.challenge[key]=move(d.challenge[key]);
    }
    kept.frames=scene.frames;
    kept.words=scene.words;
    delete kept.mouth;
    if(scene.mouth)kept.mouth=scene.mouth;
    delete kept.emphasis;
    if(scene.emphasis)kept.emphasis=scene.emphasis;
    delete kept.captions;
    return kept;
  });
  return plan.parse({...prior,scenes});
}

export function timeInvitation(scene){
  if(!scene.invitation||scene.invitation.cue!==undefined||scene.wordHighlights===false)return;
  const download=scene.words.find(word=>/^download\b/i.test(word.text.trim()));
  if(download)scene.invitation.cue=Math.min(scene.frames-1,Math.round(download.start*30));
}

export function holdClosingInvitation(input){
  const last=input.scenes.at(-1);
  if(!last?.invitation)return input;
  const total=input.scenes.reduce((frames,scene)=>frames+scene.frames,0);
  const needed=Math.max(0,150-last.frames);
  // Keep a frame of margin for the 75-second ceiling.
  const extension=Math.min(needed,Math.max(0,MAX_EPISODE_FRAMES-1-total));
  if(!extension)return input;
  return {...input,scenes:[...input.scenes.slice(0,-1),{...last,frames:last.frames+extension}]};
}

export function attachCaptions(input,cues){
  let offset=0;
  const scenes=input.scenes.map(scene=>{
    const start=offset/30;
    offset+=scene.frames;
    const end=offset/30;
    const local=word=>({text:word.text,start:Math.max(0,word.start-start),end:Math.min(end,word.end)-start,
      ...(word.literal?{literal:true}:{})});
    const captions=cues.flatMap(c=>{
      const words=c.words?.filter(w=>w.start>=start-.001&&w.start<end-.001&&w.end>start)??[];
      if(!words.length)return [];
      const first=Math.max(start,c.start,words[0].start);
      const last=Math.min(end,c.end);
      if(last<=first)return [];
      return [{start:first-start,end:last-start,words:words.map(local)}];
    });
    const {captions:oldCaptions,...clean}=scene;
    return captions.length?{...clean,captions}:clean;
  });
  return plan.parse({...input,scenes});
}

export function shiftCuesForPauses(input,cues){
  let originalEnd=0;
  const events=[];
  for(const scene of input.scenes){
    const added=scene.pauseAfterFrames??0;
    originalEnd+=scene.frames-added;
    if(added)events.push([originalEnd/30,added/30]);
  }
  if(!events.length)return cues;
  const shift=(seconds,end=false)=>seconds+events.reduce((total,[point,added])=>
    total+((end?seconds>point+1e-6:seconds>=point-1e-6)?added:0),0);
  return cues.map(c=>({...c,start:shift(c.start),end:shift(c.end,true),
    words:c.words?.map(w=>({...w,start:shift(w.start),end:shift(w.end,true)}))}));
}

export function directEmphasis(scene,beat,rate){
  // Use the approved spoken cue, even when the caption merges an acronym.
  if(scene.wordHighlights===false||beat.timing_quality==='estimated')return [];
  const origin=beat.start_frame/rate;
  return (beat.emphasis_words??[]).slice(0,3)
    .map(index=>beat.words[index]?.start-origin)
    .filter(time=>Number.isFinite(time)&&time>=0&&time<scene.frames/30);
}

export function fromStoryboard(beats,title){
  const rate=beats[0]?.fps??24;
  const framesAt=frame=>Math.round(frame*30/rate);
  const scenes=beats.map((b,i)=>{
    const start=framesAt(b.start_frame);
    const frames=framesAt(b.end_frame)-start;
    const type=i===0?'establishing':i===beats.length-1?'conclusion':b.scene?.mode==='cards'?'comparison':b.camera_mode==='macro'?'detail':'explanation';
    const environment=chooseEnvironment(type,b.text+' '+b.screen+' '+(b.scene?.after_screen??'')+' '+b.prop);
    const actor=['wide','reverse','presenter'].includes(b.camera_mode);
    const position=({wide:'left',reverse:'right',presenter:'center'})[b.camera_mode];
    const character=actor?{id:'bit',position,gesture:position==='left'?'PointRight':position==='right'?'PointLeft':'Talk'}:undefined;
    const labels=b.scene?.rows??[b.label,b.screen];
    const cue=index=>Number.isInteger(index)&&b.words[index]?Math.min(frames-1,Math.max(0,Math.round(b.words[index].start*30)-start)):undefined;
    // Two simultaneous records stay side by side even if the director chose
    // a single prop. Only explicitly timed steps imply a sequence.
    const records=b.scene?.mode==='cards'||(b.scene?.mode==='single'&&b.scene.rows?.length===2&&!b.scene.steps?.length);
    const diagram=position==='center'?undefined:{type:b.prop==='quad'?(b.scene?.flight==='balanced'?'balance':b.scene?.flight==='lift'?'lift':'rotors'):records?'comparison':'flow',labels};
    // Only the device surface renders an interactive control. Keep that
    // action visible if a director paired a control with another surface.
    const surface=b.scene?.control&&b.scene?.surface&&b.scene.surface!=='device'?'device':b.scene?.surface;
    if(diagram?.type==='comparison'&&['receipt','document','console','timeline','metrics','device','diagnostic','blueprint'].includes(surface)&&
       labels.length===2&&!b.scene?.route&&(!b.scene?.control||surface==='device'))
      diagram.surface=surface;
    if(diagram?.type==='comparison'){
      diagram.after=b.scene.rows_after;
      diagram.layout=!b.scene.control&&labels.length===2&&(i===0||['wide','reverse','macro'].includes(b.camera_mode))?'pair':'stack';
      if(diagram.surface==='device'&&b.camera_mode==='macro')diagram.layout='stack';
      diagram.accents=b.scene.accents;
      diagram.afterAccents=b.scene.accents_after;
      diagram.identifiers=b.scene.identifiers;
      diagram.afterIdentifiers=b.scene.after_identifiers;
      diagram.control=b.scene.control;
      if(b.scene.control&&b.scene.control_disabled===true)diagram.controlDisabled=true;
      if(b.scene.control&&b.scene.disable_after_last_press===true)diagram.disableAfterLastPress=true;
      const route=b.scene.route;
      if(route&&labels.length===2){
        const send=cue(route.send_word);
        const reply=cue(route.reply_word);
        if(send!==undefined&&(!route.lost||reply!==undefined)&&(reply===undefined||reply>send)&&
          [route.from,route.to].every(v=>typeof v==='string'&&v.trim()&&v.length<=16)){
          const replyStart=cue(route.reply_start_word);
          diagram.route={from:route.from,to:route.to,send,reply,lost:route.lost===true,
            ...(route.scope?{scope:route.scope}:{})};
          if(replyStart>send&&replyStart<reply)diagram.route.replyStart=replyStart;
        }
      }
      diagram.icon=diagram.surface?undefined:b.scene.icon;
      diagram.cue=cue(b.scene.change_word);
      diagram.presses=diagram.controlDisabled?[]:(b.scene.pulse_words??[]).map(cue).filter(n=>n!==undefined);
      const sequence=b.scene.state_sequence;
      if(sequence!==undefined){
        if(!Array.isArray(sequence)||sequence.length<2||sequence.length>5)
          throw Error('Timed card sequence needs two to five states');
        const states=sequence.map(item=>({frame:cue(item.word),rows:item.rows,
          ...(item.accents?{accents:item.accents}:{})}));
        if(!states.every((item,j)=>Number.isInteger(item.frame)&&Array.isArray(item.rows)&&item.rows.length===2&&
          item.rows.every(row=>typeof row==='string'&&row.trim())&&(!j||item.frame>states[j-1].frame)))
          throw Error('Timed card sequence needs ascending spoken cues and two readable rows');
        diagram.states=states;
      }
    }
    if(diagram?.type==='flow'&&Array.isArray(b.scene?.steps)){
      const steps=b.scene.steps.map(step=>({label:step?.label,frame:cue(step?.word),
        ...(step?.replace_previous===true?{replacePrevious:true}:{})}));
      if(steps.length>=2&&steps.length<=3&&steps.every((step,i)=>typeof step.label==='string'&&step.label.trim()&&
        step.label.length<=36&&step.frame!==undefined&&(!i||step.frame>steps[i-1].frame))){
        diagram.steps=steps;
        if(b.scene.relation==='contrast'&&steps.length===2&&!b.scene.branch)diagram.relation='contrast';
        // Replacing a pending state is an update, not a forward link. The
        // director may still request connected:true on the source scene;
        // honor it only when the rendered steps form a causal chain.
        if(b.scene.connected===true&&!diagram.relation&&!b.scene.branch&&
          !steps.some(step=>step.replacePrevious))diagram.connected=true;
        const setup=b.scene.setup;
        const setupFrame=cue(setup?.word);
        if(typeof setup?.label==='string'&&setup.label.trim()&&setup.label.length<=36&&
          setupFrame!==undefined&&setupFrame<steps[0].frame)
          diagram.setup={label:setup.label,frame:setupFrame};
        if(b.scene.branch===true&&steps.length===3){
          diagram.branch=true;
          if(b.scene.accents?.length===2)diagram.accents=b.scene.accents;
        }
        diagram.labels=steps.map(step=>step.label);
        // A branching decision renders with its own layout. A process
        // surface here is invisible and fails the plan contract.
        if(!diagram.branch&&['console','document','blueprint'].includes(surface))diagram.surface=surface;
      }
    }
    if(diagram?.type==='rotors'||diagram?.type==='balance'){
      diagram.labels=['Motor direction',b.label,b.scene?.after_label??b.screen];
      diagram.cue=cue(b.scene?.switch_word)??0;
    }
    if(diagram?.type==='lift')Object.assign(diagram,{labels:['Air down','Lift up'],cue:cue(b.scene?.reveal_word)??0});
    if(diagram&&b.prop==='quad'&&flight.safeParse(b.scene?.flight).success){
      diagram.flight=b.scene.flight;
      const wordCue=pattern=>{
        const index=b.words.findIndex(word=>pattern.test(word.text));
        return index<0?undefined:cue(index);
      };
      if(diagram.flight==='assembly')diagram.diagonalCue=diagram.diagonalCue??wordCue(/^revers/i);
      if(diagram.flight==='spin')diagram.previewCue=wordCue(/^revers/i);
      if(['left','right'].includes(b.scene.low_side))diagram.lowSide=b.scene.low_side;
      const change=cue(b.scene.switch_word);
      if(change!==undefined&&flight.safeParse(b.scene.after_flight).success){
        diagram.afterFlight=b.scene.after_flight;
        diagram.cue=change;
      }
      const reference=b.scene.reference;
      if(reference?.kind==='horizon_drift'){
        const compareCue=cue(reference.compare_word);
        const horizonCue=cue(reference.horizon_word);
        const levelCue=cue(reference.level_word);
        if(diagram.flight==='balanced'&&diagram.afterFlight==='flow'&&
          Number.isInteger(compareCue)&&Number.isInteger(horizonCue)&&Number.isInteger(levelCue)&&
          compareCue<horizonCue&&horizonCue<levelCue&&levelCue<diagram.cue&&diagram.cue<frames)
          diagram.reference={kind:'horizon-drift',compareCue,horizonCue,levelCue};
      }
      diagram.labels=[b.label,b.scene.after_label??b.screen];
    }
    const heading=i===0&&title?.trim()&&title.length<=86?title:b.screen;
    return {type,environment,reason:environments[environment].reason,camera:actor?'locked':'push',
      title:heading,afterTitle:b.scene?.after_screen,titleCue:cue(b.scene?.title_word??b.scene?.switch_word??b.scene?.change_word),frames,character,diagram,
      ...(b.scene?.teaching?{diagram:{type:'network',labels:[],teaching:prepareTeaching(b.scene.teaching,cue),control:diagram?.control,presses:diagram?.presses,controlDisabled:diagram?.controlDisabled,enableCue:diagram?.enableCue,disableAfterLastPress:diagram?.disableAfterLastPress}}:{}),
      artifact:b.scene?.artifact,
      invitation:type==='conclusion'&&position==='center'?b.invitation:undefined,
      wordHighlights:b.timing_quality!=='estimated',
      words:b.words.map(w=>({text:w.text,start:Math.max(0,w.start-start/30),end:Math.min(frames/30,w.end-start/30)}))};
  });
  return plan.parse({version:1,fps:30,width:1280,height:720,scenes});
}
