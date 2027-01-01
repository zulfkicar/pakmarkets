// DuckDB runs in a dedicated browser worker. Callers pass only SQL from the local planner.
import * as duck from '@duckdb/duckdb-wasm'
import {binary} from './blobs.mjs'
let db, conn, worker, opening
const handles = new Map(), urls = []
async function connect() {
  const src = await binary(PM_BINARY.worker, "text/javascript")
  const wasm = await binary(PM_BINARY.wasm, "application/wasm")
  const parquet = await binary(PM_BINARY.parquet, "application/wasm")
  // A file: page and its worker can have different opaque origins. Pass the
  // binaries as Blobs and create their temporary URLs in the consuming worker.
  const init = `{
    let extension, engine
    self.addEventListener("message", event => {
      if (!event.data?.pakBoot) return
      event.stopImmediatePropagation()
      engine = URL.createObjectURL(event.data.wasm)
      extension = URL.createObjectURL(event.data.parquet)
    },true)
    const resolve = url => {
      const key = String(url?.url || url).split('?')[0]
      if(key.endsWith('/v1.4.3/wasm_eh/parquet.duckdb_extension.wasm')) return extension
      if(key === "https://pakmarkets.invalid/runtime.wasm") return engine
      return url
    }
    const open = XMLHttpRequest.prototype.open, get = self.fetch.bind(self)
    XMLHttpRequest.prototype.open = function(method, url, ...args) {
      return open.call(this,method,resolve(url),...args)
    }
    self.fetch=(path,opts)=>get(resolve(path),opts)
  };\n`
  const local = URL.createObjectURL(new Blob([init,src], {type:"text/javascript"}))
  urls.push(local)
  worker = new Worker(local)
  worker.postMessage({pakBoot:true,wasm,parquet})
  db = new duck.AsyncDuckDB(new duck.VoidLogger(), worker)
  await db.instantiate('https://pakmarkets.invalid/runtime.wasm')
  await db.open({maximumThreads:1, allowUnsignedExtensions:false,
    filesystem:{forceFullHTTPReads:false, allowFullHTTPReads:true}})
  conn = await db.connect()
  await conn.query("SET threads=1; SET memory_limit='384MB'; SET preserve_insertion_order=false; LOAD parquet; SET autoinstall_known_extensions=false; SET autoload_known_extensions=false")
}
function stop() {
  if(worker) worker.terminate()
  for(const url of urls.splice(0)) URL.revokeObjectURL(url)
  opening = db = conn = worker = null
  handles.clear()
}
async function query(table, sql, file) {
  if(!/^[a-z][a-z0-9_]*$/.test(table.table) || !/^SELECT /i.test(sql) || /;|--|\/\*/.test(sql)) throw Error("Invalid query")
  await (opening ||= connect())
  const name = table.table + ".parquet"
  if (!handles.has(name) || handles.get(name)!==file) {
    if (handles.has(name)) await db.dropFile(name)
    if(file) await db.registerFileHandle(name,file,duck.DuckDBDataProtocol.BROWSER_FILEREADER,true)
    else {
      const url = new URL('../'+table.path, location.href)
      if (!/^https?:$/.test(url.protocol) || url.origin !== location.origin) throw Error("Select a Parquet file first")
      // Some hosts return 200 to HEAD with Range, but honor ranges on GET.
      // Validate an actual byte range before enabling DuckDB's GET probe.
      const probe = await fetch(url, {headers:{Range:'bytes=0-0'},credentials:'omit'})
      if (probe.status!==206 || probe.headers.get('Content-Range')!=='bytes 0-0/'+table.bytes ||
          probe.headers.get('Content-Length')!=='1') {
        await probe.body?.cancel()
        throw Error('This host does not support partial reads. Choose the matching local file.')
      }
      if((await probe.arrayBuffer()).byteLength!==1)throw Error('Missing probe byte')
      await db.registerFileURL(name,url.href,duck.DuckDBDataProtocol.HTTP,false)
    }
    handles.set(name,file)
  }
  const answer = await conn.query(sql)
  const fields = answer.schema.fields.map(x=>x.name)
  return {fields, rows:answer.toArray().map(r=>fields.map(f=>typeof r[f]==='bigint'? String(r[f]) : r[f]))}
}
globalThis.PakQuery = { query, stop }
