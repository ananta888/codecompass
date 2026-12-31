// A deterministic GGUF v3 Dory graph with synthetic weights, never a language benchmark.

const u32 = n => { const b = Buffer.alloc(4); b.writeUInt32LE(n); return b; };
const u64 = n => { const b = Buffer.alloc(8); b.writeBigUInt64LE(BigInt(n)); return b; };
const f32 = n => { const b = Buffer.alloc(4); b.writeFloatLE(n); return b; };
const str = s => Buffer.concat([u64(Buffer.byteLength(s)), Buffer.from(s)]);
const align = n => (32 - n % 32) % 32;
const kv = [], info = [], data = [];
function field(key, type, ...values) { kv.push(Buffer.concat([str(key), u32(type), ...values])); }
function array(key, type, list) { field(key, 9, u32(type), u64(list.length), ...list); }

field('general.architecture', 8, str('dory2'));
field('general.name', 8, str('CodeCompass synthetic Dory M*-'));
const config = {
  context_length: 1024, embedding_length: 64, block_count: 3, feed_forward_length: 256,
  'attention.head_count': 2, 'attention.head_count_kv': 1, 'attention.key_length': 32,
  'attention.value_length': 32, input_layer_count: 0, recurrent_layer_count: 2,
  output_layer_count: 1, num_loops: 1, 'loop_conditioning.hidden_size': 8,
  'loop_conditioning.max_loops': 4, loop_adapter_rank: 0, 'ssm.conv_kernel': 4,
  'ssm.inner_size': 64, 'ssm.state_size': 64, 'ssm.time_step_rank': 2,
  'ssm.group_count': 1, 'ssm.householder_count': 3,
};
for (const [k,v] of Object.entries(config)) field('dory2.' + k, 4, u32(v));
// Deliberately different defaults to exercise both loader overrides.
field('dory2.recurrent_kv_cache_mode', 8, str('per_loop'));
field('dory2.layer_pattern', 8, str('M*-'));
field('dory2.loop_input_mixing', 7, Buffer.from([0]));
field('dory2.attention.layer_norm_rms_epsilon', 6, f32(1e-5));
field('tokenizer.ggml.model', 8, str('llama'));
const tokens = ['<unk>', '<s>', '</s>', ...Array.from({length: 256}, (_,i) =>
  '<0x' + i.toString(16).toUpperCase().padStart(2, '0') + '>'), '▁'];
array('tokenizer.ggml.tokens', 8, tokens.map(str));
array('tokenizer.ggml.token_type', 5, tokens.map((_,i) => u32(i === 0 ? 2 : i < 3 ? 3 : i === 259 ? 1 : 6)));
array('tokenizer.ggml.scores', 6, tokens.map(() => f32(0)));
let seed = 42, offset = 0;
const random = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
function tensor(name, ...shape) {
  const count = shape.reduce((a,b) => a*b);
  const quant = name === 'blk.2.ffn_down.weight';
  const buf = Buffer.alloc(quant ? count / 256 * 144 : count * 4);
  if (quant) {
    for (let i = 0; i < buf.length; i += 144) {
      buf.writeUInt16LE(0x2000, i); // F16 scale 1/128, zero minimum
      buf.fill(1, i + 4, i + 16);
      for (let j = 16; j < 144; j++) buf[i + j] = Math.floor(random() * 256);
    }
  } else {
    for (let i = 0; i < count; ++i) buf.writeFloatLE(name.endsWith('norm.weight') ? 1 :
      name.endsWith('ssm_a') ? -0.5 : (random() - 0.5) * 0.2, i * 4);
  }
  info.push(Buffer.concat([str(name), u32(shape.length), ...shape.map(u64), u32(quant ? 12 : 0), u64(offset)]));
  data.push(buf, Buffer.alloc(align(buf.length)));
  offset += buf.length + align(buf.length);
}
function linear(name, x, y) { tensor(name + '.weight', x, y); tensor(name + '.bias', y); }
for (const name of ['token_embd', 'output']) tensor(name + '.weight', 64, tokens.length);
for (const name of ['output_norm', 'loop_entry_norm', 'state_alpha']) tensor(name + '.weight', 64);
linear('loop_cond_up', 16, 8);
linear('loop_cond_down', 8, 8);
for (const name of ['loop_entry_gamma', 'loop_entry_beta', 'loop_exit_gate']) linear(name, 8, 64);
linear('state_update', 64, 64);
for (let i = 0; i < 3; ++i) {
  tensor('blk.' + i + '.attn_norm.weight', 64);
  for (const name of ['gamma','beta','gate']) linear('blk.' + i + '.loop_' + name, 8, 64);
}
for (const [name,n] of Object.entries({attn_q:64, attn_k:192, attn_v:192, attn_gate:64,
  ssm_alpha:2, ssm_beta:6, ssm_out:64})) tensor('blk.0.' + name + '.weight', 64, n);
tensor('blk.0.ssm_a', 2);
tensor('blk.0.ssm_dt.bias', 2);
tensor('blk.0.ssm_conv1d.weight', 4, 448);
tensor('blk.0.ssm_norm.weight', 64);
for (const [name,n] of Object.entries({attn_q:64, attn_k:32, attn_v:32, attn_output:64}))
  tensor('blk.1.' + name + '.weight', 64, n);
tensor('blk.2.ffn_up.weight', 64, 256);
tensor('blk.2.ffn_down.weight', 256, 64);
const header = Buffer.concat([Buffer.from('GGUF'), u32(3), u64(info.length), u64(kv.length), ...kv, ...info]);
export const tiny = Buffer.concat([header, Buffer.alloc(align(header.length)), ...data]);
