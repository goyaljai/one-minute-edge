import {Worker} from 'node:worker_threads'
import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {createHash} from 'node:crypto'
import {spokenEnglish,restoreDisplay} from './narration/english.mjs'

const root = path.dirname(fileURLToPath(import.meta.url))
const pkg = path.join(root,'node_modules/@met4citizen/headtts')
const model = path.join(root,'models')
const voice = 'am_eric'
const manifest = {provider:'HeadTTS 2.0.0',model:'met4citizen/Kokoro-82M-v1.0-ONNX-HeadTTS',
  revision:'e59760823f255b42c54038c6f274c32bfe9b0fa0',voice,language:'en-us',device:'cpu',dtype:'q8',threads:1,
  license:'MIT (HeadTTS), Apache-2.0 (Kokoro model repository including voices, see model cards and upstream credits)',
  hashes:{'onnx/model_quantized.onnx':'bb43b05c5a5c52833ed82445be2e138b39745345bb626d385877752b6c56f536',
  'voices/am_eric.bin':'e8b5be17edd1e3636901ce7598baafe2dc8dd8ff707a0c23bf9e461add7e2832'}}
for(const [file,hash] of Object.entries(manifest.hashes)){
  if(createHash('sha256').update(fs.readFileSync(path.join(model,file))).digest('hex')!==hash) throw Error('Model checksum mismatch')
}
// The packaged worker exposes a threads setting but does not forward it to ONNX on CPU.
const source = fs.readFileSync(pkg+'/modules/worker-tts.mjs','utf8')
  .replace('} : undefined,','} : {intraOpNumThreads:1,interOpNumThreads:1},')
  .replace('env.logLevel = LogLevel.ERROR;', 'env.logLevel = LogLevel.ERROR; env.allowRemoteModels=false;')
if(!source.includes('intraOpNumThreads:1')) throw Error('Unexpected worker version')
const runtime = path.join(model,'runtime')
fs.cpSync(pkg+'/modules',runtime,{recursive:true})
fs.writeFileSync(runtime+'/worker-tts.mjs',source)
const worker = new Worker(runtime+'/worker-tts.mjs')
const output = path.resolve(process.argv[2])
const beats = JSON.parse(fs.readFileSync(output+'/lines.json'))
const sourceKey = beat => JSON.stringify([spokenEnglish(beat.text),beat.speed||1,manifest.hashes])
let index = 0
function send(){
  while(index<beats.length){
    const source=sourceKey(beats[index])
    const cached=output+'/beat'+index+'.source'
    if(!fs.existsSync(cached)||!fs.existsSync(output+'/beat'+index+'.wav')||
       !fs.existsSync(output+'/beat'+index+'.json')||fs.readFileSync(cached,'utf8')!==source) break
    index++
  }
  if(index===beats.length){
    fs.writeFileSync(output+'/voice.json',JSON.stringify(manifest))
    worker.terminate()
    return
  }
  worker.postMessage({type:'synthesize',id:index,data:{input:spokenEnglish(beats[index].text),voice,language:'en-us',
    speed:beats[index].speed||1,audioEncoding:'wav'}})
}
worker.on('message',({type,data})=>{
  if(type==='ready') send()
  if(type==='error') throw Error('Synthesis failed')
  if(type!=='audio') return
  const {audio,...timing} = data
  restoreDisplay(timing,beats[index].text)
  if(!timing.words.length||!timing.visemes.length||!timing.phonemes.length||audio.byteLength<1000) throw Error('Missing voice data')
  fs.writeFileSync(output+'/beat'+index+'.wav',Buffer.from(audio))
  fs.writeFileSync(output+'/beat'+index+'.json',JSON.stringify(timing))
  fs.writeFileSync(output+'/beat'+index+'.source',sourceKey(beats[index]))
  index++
  send()
})
worker.postMessage({type:'connect',data:{model,device:'cpu',dtype:'q8',threads:1,styleDim:256,frameRate:40,
  audioSampleRate:24000,transformersModule:'@huggingface/transformers',dictionaryPath:pkg+'/dictionaries',
  voicePath:model+'/voices',languages:['en-us'],voices:[voice],deltaStart:0,deltaEnd:0}})
