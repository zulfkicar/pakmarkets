// Build a standalone local-file version too. No CDN, dynamic package install or remote worker.
import { build } from 'esbuild'
import { gzipSync } from 'node:zlib'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
process.chdir(fileURLToPath(new URL('.', import.meta.url)))
mkdirSync('build', { recursive:true })
const zip = path => gzipSync(readFileSync(path), { level:9, mtime:0 }).toString('base64')
const duck = 'node_modules/@duckdb/duckdb-wasm/dist/duckdb-'
const wasm = 'node_modules/@wllama/wllama/esm/wasm/wllama.wasm'
const target = ['chrome110','safari16.4','firefox115']
for (const [entry, parts] of Object.entries({
  query:{ wasm:zip(duck+'eh.wasm'), worker:zip(duck+'browser-eh.worker.js'), parquet:zip('build/parquet.duckdb_extension.wasm') },
  language:{ wasm:zip(wasm) },
  app:null
})) {
  if (process.argv[2] && entry !== process.argv[2]) continue
  await build({ absWorkingDir:process.cwd(), entryPoints:['./'+entry+'.mjs'], bundle:true, outfile:'build/'+entry+'.js',
    minify:true, target, legalComments:'inline', platform:'browser', format:'iife',
    ...(parts ? { define:{ PM_BINARY:JSON.stringify(parts) } } : {}) })
}
