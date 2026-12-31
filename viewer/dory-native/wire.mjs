import {compareGdn} from '../dory-gdn-fixture.mjs';

const names = ['q', 'k', 'v', 'g', 'beta', 'state', 'packed', 'output', 'nextState', 'selected'];
const words = 10; // F32 type tag, ne[4], nb[4], absolute view offset
const headerBytes = names.length * words * 4;

export function encodeCase({slot, loop, start, tokens, reset, inputs}) {
  if (new Uint8Array(new Uint32Array([1]).buffer)[0] !== 1) throw new RangeError('Fixture requires little-endian F32');
  const header = new Uint32Array([slot, loop, start, tokens, Number(reset)]);
  const parts = [header, inputs.q, inputs.k, inputs.v, inputs.g, inputs.beta];
  const frame = new Uint8Array(parts.reduce((sum, field) => sum + field.byteLength, 0));
  let offset = 0;
  for (const field of parts) {
    frame.set(new Uint8Array(field.buffer, field.byteOffset, field.byteLength), offset);
    offset += field.byteLength;
  }
  return frame;
}

export function completion({slot, loop, start, tokens, reset}) {
  return `CPU GATED_DELTA_NET slot=${slot} loop=${loop} start=${start} tokens=${tokens} reset=${Number(reset)} completed`;
}

// Consume one native record. Check both the full state and ggml's materialized third updates.
export function checkCase({request, expected}, bytes, baseline) {
  const {layout, tokens} = request;
  const rowBytes = layout.output.nb[2];
  const size = headerBytes + expected.byteLength + tokens * rowBytes;
  if (bytes.length < size) throw new RangeError('Truncated native record');
  const view = new DataView(bytes.buffer, bytes.byteOffset, headerBytes);
  for (const [index, name] of names.entries()) {
    const field = layout[name];
    const spec = [0, ...field.ne, ...field.nb, field.offset ?? 0];
    for (const [i, value] of spec.entries()) {
      if (view.getUint32(4 * (index * words + i), true) !== value)
        throw new RangeError('Wrong tensor layout for ' + name + ' at word ' + i);
    }
  }
  const packed = bytes.subarray(headerBytes, headerBytes + expected.byteLength);
  const actual = new Float32Array(packed.buffer, packed.byteOffset, expected.length);
  const result = compareGdn(expected, actual);
  if (result.status !== 'within-tolerance')
    throw new RangeError('GDN comparison failed ' + JSON.stringify(result));
  if (baseline) {
    const reference = new Float32Array(baseline.buffer, baseline.byteOffset + headerBytes, expected.length);
    const comparison = compareGdn(reference, actual);
    if (comparison.status !== 'within-tolerance')
      throw new RangeError('Native baseline mismatch ' + JSON.stringify(comparison));
  }
  for (let t = 0; t < tokens; t++) {
    const src = layout.selected.offset + t * layout.selected.nb[2];
    const dst = headerBytes + packed.length + t * rowBytes;
    if (packed.subarray(src, src + rowBytes).some((byte, i) => byte !== bytes[dst + i]))
      throw new RangeError('Wrong selected update for token ' + t);
  }
  return size;
}
