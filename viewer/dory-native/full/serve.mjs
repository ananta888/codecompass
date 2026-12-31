// Fixed local test assets only. No user model or inference endpoint.
import {createServer} from 'node:http';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';

const variant = process.argv[2];
if (!['cpu','webgpu'].includes(variant)) throw new Error('Specify cpu or webgpu');
const dir = resolve(import.meta.dirname, '../../../build/dory-stage/full-cpu/site-' + variant);
const files = new Map(['index.html','page.js','worker.js','tiny.gguf','dory.mjs','dory.wasm']
  .map(name => [name === 'index.html' ? '/' : '/' + name, readFileSync(resolve(dir,name))]));
createServer((req,res) => {
  const data = files.get(req.url);
  if (!data || req.method !== 'GET' || req.headers.host !== '127.0.0.1:17432') return res.writeHead(404).end();
  res.writeHead(200, {
    'Content-Type':req.url === '/' ? 'text/html' : req.url.endsWith('wasm') ? 'application/wasm' :
      req.url.endsWith('js') ? 'text/javascript' : 'application/octet-stream',
    'Content-Length':data.length, 'Cache-Control':'no-store', 'Referrer-Policy':'no-referrer',
    'Cross-Origin-Opener-Policy':'same-origin', 'Cross-Origin-Embedder-Policy':'require-corp',
    'Cross-Origin-Resource-Policy':'same-origin', 'X-Content-Type-Options':'nosniff',
    'Content-Security-Policy':"default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
  });
  res.end(data);
}).listen(17432,'127.0.0.1',() => console.log('http://127.0.0.1:17432/'));
