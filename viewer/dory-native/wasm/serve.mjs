// Optional local delivery of four static files for the scheduled browser test.
import {createServer} from 'node:http';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';

const site = resolve(import.meta.dirname, '../../../build/dory-stage/wasm-cpu/site');
const assets = new Map([
  ['/', 'index.html', 'text/html'], ['/probe.js', 'probe.js', 'text/javascript'],
  ['/native.bin', 'native.bin', 'application/octet-stream'], ['/wllama.wasm', 'wllama.wasm', 'application/wasm'],
].map(([path, file, type]) => [path, {type, bytes: readFileSync(resolve(site, file))}]));
const host = '127.0.0.1';
const port = 17431;
createServer((req, res) => {
  const asset = assets.get(req.url);
  if (req.method !== 'GET' || req.headers.host !== host + ':' + port || !asset) {
    res.writeHead(404).end();
    return;
  }
  res.writeHead(200, {
    'Content-Type': asset.type, 'Content-Length': asset.bytes.length, 'Cache-Control': 'no-store',
    'Cross-Origin-Opener-Policy': 'same-origin', 'Cross-Origin-Embedder-Policy': 'require-corp',
    'Cross-Origin-Resource-Policy': 'same-origin', 'Referrer-Policy': 'no-referrer',
    'X-Content-Type-Options': 'nosniff',
    'Content-Security-Policy': "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
  });
  res.end(asset.bytes);
}).listen(port, host, () => console.log('http://' + host + ':' + port + '/'));
