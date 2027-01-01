// Inference uses local weights. No user text or generated text is sent to the network.
import { Wllama } from '@wllama/wllama'
import { blobURL } from './blobs.mjs'
let model, wasm
async function start(blob) {
  wasm = await blobURL(PM_BINARY.wasm,'application/wasm')
  model = new Wllama({default:wasm},{suppressNativeLog:true, logger:{log(){}, debug(){}, info(){}, warn(){},error(){}}})
  await model.loadModel([blob], {n_threads:1, n_ctx:1536, n_gpu_layers:0, n_batch:128, n_ubatch:128})
}
async function ask(messages, signal, maxTokens=88) {
  const res = await model.createChatCompletion({messages,temperature:0,seed:7,max_tokens:maxTokens,abortSignal:signal})
  return res.choices[0].message.content.trim()
}
async function stop() {
  const old = model
  model = null
  try {if(old) await old.exit()} finally { if(wasm) URL.revokeObjectURL(wasm); wasm=null }
}
globalThis.PakLanguage={start,ask,stop}
