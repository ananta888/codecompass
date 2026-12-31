// Reuse ROOT's pinned inputs. Never replace the operator port or a previous build.
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {copyFileSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {tiny} from './tiny.mjs';

const stage = resolve(import.meta.dirname, '../../../build/dory-stage');
const dir = resolve(stage, 'full-cpu');
const pin = 'c7a2009584dce855eb7dece379010e89f1ceb521';
const tar = resolve(stage, 'llama.cpp.tar.gz');
const dawn = resolve(stage, 'emdawn.zip');
const digest = data => createHash('sha256').update(data).digest('hex');
if (digest(readFileSync(tar)) !== '29e2cb8129150a2fe2f25b2ca88434694994e7cf36000632b4cb757af8abbf87' ||
    digest(readFileSync(dawn)) !== '8dcae86c630d76b6794b271c6572becba36f4237d132bee121a56638c3d76575' ||
    digest(tiny) !== '739ded305da23de74aec08f3469045df1603bbbd52691fc28092058dee9b074c')
  throw new Error('Dory source or fixture mismatch');
mkdirSync(dir);
process.chdir(dir);
mkdirSync('llama.cpp');
execFileSync('tar', ['-xzf', tar, '--strip-components=1', '--no-same-owner', '-C', 'llama.cpp',
  ...['CMakeLists.txt','LICENSE','cmake','ggml','src','include','vendor'].map(f => 'llama.cpp-' + pin + '/' + f)]);
execFileSync('unzip', ['-q', dawn]);
copyFileSync(resolve(stage, 'dawn-LICENSE'), 'dawn-LICENSE');
for (const name of ['bridge.cpp', 'reference.cpp', 'CMakeLists.txt'])
  copyFileSync(resolve(import.meta.dirname, name), name);
writeFileSync('tiny.gguf', tiny);
function edit(file, anchor, change) {
  const src = readFileSync(file, 'utf8');
  if (!src.includes(anchor)) throw new Error('Unknown source ' + file);
  writeFileSync(file, src.replace(anchor, change));
}
// Give the observation callback a virtual layer identifier without changing graph math.
const op = 'auto result = build_delta_net(q, k, v, g, b, state);';
edit('llama.cpp/src/models/dory2.cpp', op, op +
  '\n    ggml_format_name(result.first->view_src, "dory-gdn-%d", il);');
// Partition large CPU weight buffers at tensor boundaries, below signed wasm32 allocation sizes.
const max = '/* .get_max_size        = */ NULL, // defaults to SIZE_MAX';
edit('llama.cpp/ggml/src/ggml-backend.cpp', max,
  '/* .get_max_size        = */ [](ggml_backend_buffer_type_t) -> size_t { return 512u << 20; },');
console.log(dir, digest(tiny));
