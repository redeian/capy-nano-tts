// Experimental, word-level port of Phonemis Protophone (MIT, IgorSwat).

const names = ['embedding','conv3w','conv3b','conv5w','conv5b','conv7w','conv7b','mixerw','mixerb',
  'shift0w','shift0b','shift1w','shift1b','shift2w','shift2b','shift3w','shift3b','ctcw','ctcb'];
export const graphemes = "'abcdefghijklmnopqrstuvwxyzßàáâãäåæçèéêëìíîïðñòóôõöøùúûüýþÿāăąćĉċčďđēĕėęěĝğġģħĩīĭįıĵķĺļľłńņňŋōŏőœŗřśşšţťũūŭůűųŵŷźżžƅƒƚơƭưƿǎǐǒǔǘǝǣǧǫǭǰǵșțȝȟȧȯȳḍḏ";
export const phones = ';:,.!?—…"()“” \u0303ʣʥʦʨᵝꭧAIOQSTWYᵊabcdefhijklmnopqrstuvwxyzɑɐɒæβɔɕçɖðʤəɚɛɜɟɡɥɨɪʝɯɰŋɳɲɴøɸθœɹɾɻʁɽʂʃʈʧʊʋʌɣɤχʎʒʔˈˌːʰʲ↓→↗↘ᵻʑ';
const kokoroVocab = new Set([...phones].filter(c => c !== 'ʑ'));

export function assertKokoroPhonemes(phonemes) {
  for (const phoneme of phonemes) {
    if (!kokoroVocab.has(phoneme)) throw new Error(`unsupported Kokoro phoneme: ${phoneme}`);
  }
  return phonemes;
}

export function readWeights(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let at = 0;
  const int64 = () => { const n = Number(view.getBigInt64(at, true)); at += 8; return n; };
  const result = {};
  for (const name of names) {
    const nd = int64();
    if (nd < 1 || nd > 3) throw new Error(`invalid ${name} dimensions`);
    const shape = Array.from({ length: nd }, int64);
    const count = shape.reduce((a, b) => a * b, 1);
    if (!Number.isSafeInteger(count) || count <= 0 || at + 4 * count > view.byteLength) throw new Error(`invalid ${name} size`);
    const values = new Float32Array(count);
    for (let i = 0; i < count; i++, at += 4) values[i] = view.getFloat32(at, true);
    result[name] = { shape, values };
  }
  if (at !== view.byteLength) throw new Error('trailing model bytes');
  const expected = [[144,16],[3584,16,3],[3584],[2560,16,5],[2560],[1280,16,7],[1280],
    [256,3712],[256],[256,256],[256],[256,256],[256],[256,256],[256],[256,256],[256],[116,256],[116]];
  for (let i = 0; i < names.length; i++) {
    if (result[names[i]].shape.join(',') !== expected[i].join(',')) throw new Error(`unexpected ${names[i]} shape`);
  }
  return result;
}

function dense(x, w, bias, outSize, inSize, relu = false) {
  const out = new Float32Array(outSize);
  for (let o = 0; o < outSize; o++) {
    let v = bias[o], off = o * inSize;
    for (let c = 0; c < inSize; c++) v += w[off + c] * x[c];
    out[o] = relu ? Math.max(0, v) : v;
  }
  return out;
}

export function phonemizeWord(model, word) {
  const chars = [...word.toLowerCase().normalize('NFC')];
  // Match upstream's fixed-size fallback; word chunks can lose contextual stress.
  if (chars.length > 20) {
    let result = '';
    for (let i = 0; i < chars.length; i += 20) result += phonemizeWord(model, chars.slice(i, i + 20).join(''));
    return result;
  }
  const ids = chars.map(c => graphemes.indexOf(c) + 1);
  if (ids.some(id => !id)) throw new Error('unsupported grapheme');
  if (!ids.length) return '';
  const emb = model.embedding.values, S = ids.length, E = 16, F = 64, KF = 3712, L = 256;
  const mixed = [];
  for (let t = 0; t < S; t++) {
    const glu = new Float32Array(KF);
    let offset = 0;
    for (const [k, nk] of [[3,28],[5,20],[7,10]]) {
      const w = model[`conv${k}w`].values, b = model[`conv${k}b`].values;
      const out = new Float32Array(2 * F);
      for (let n = 0; n < nk; n++) {
        for (let o = 0; o < 2 * F; o++) {
          const ch = n * 2 * F + o;
          let v = b[ch];
          for (let c = 0; c < E; c++) for (let j = 0; j < k; j++) {
            const src = t + j - (k >> 1);
            if (src >= 0 && src < S) v += w[(ch * E + c) * k + j] * emb[ids[src] * E + c];
          }
          out[o] = v;
        }
        for (let i = 0; i < F; i++) glu[offset++] = out[i] / (1 + Math.exp(-out[F + i]));
      }
    }
    mixed.push(dense(glu, model.mixerw.values, model.mixerb.values, L, KF, true));
  }
  let rows = Array.from({ length: S * 2 }, (_, t) => {
    const p = Math.max(0, (t + .5) / 2 - .5), a = Math.floor(p), b = Math.min(a + 1, S - 1), f = p - a;
    return Float32Array.from(mixed[a], (x, i) => x * (1 - f) + mixed[b][i] * f);
  });
  for (let layer = 0; layer < 4; layer++) {
    const d = 2 ** layer, prev = rows;
    rows = prev.map((row, t) => {
      const shifted = new Float32Array(L);
      if (t + d < prev.length) shifted.set(prev[t + d].subarray(0,64));
      if (t >= d) shifted.set(prev[t - d].subarray(64,128),64);
      shifted.set(row.subarray(128),128);
      const out = dense(shifted, model[`shift${layer}w`].values, model[`shift${layer}b`].values,L,L,true);
      for (let i = 0; i < L; i++) out[i] += row[i];
      return out;
    });
  }
  let last = -1, result = '';
  for (const row of rows) {
    const logits = dense(row, model.ctcw.values, model.ctcb.values, 116, L);
    let best = 0;
    for (let i = 1; i < logits.length; i++) if (logits[i] > logits[best]) best = i;
    if (best && best !== last) result += [...phones][best - 1];
    last = best;
  }
  return result;
}
