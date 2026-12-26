// Experimental Spanish entry point. The current text normalizer deliberately
// rejects ambiguous numeric formats until their spoken form is implemented.
import { assertKokoroPhonemes, readWeights, phonemizeWord } from './protophone-es.js';
import { expandAcronyms, normalizeNumbers, normalizeTerms } from './es-normalize.js';

export function createSpanishG2P(bytes) {
  const model = readWeights(bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes));
  const cache = new Map();
  const wordPhonemes = (word) => {
    const key = word.toLowerCase();
    if (!cache.has(key)) {
      if (cache.size >= 4096) cache.delete(cache.keys().next().value);
      cache.set(key, phonemizeWord(model, key));
    }
    return cache.get(key);
  };
  return function phonemize(text) {
    const normalized = normalizeNumbers(expandAcronyms(normalizeTerms(text.normalize('NFC'))));
    const tokens = normalized.match(/\p{L}+(?:['’]\p{L}+)*|\s+|[^\p{L}\s]+/gu) ?? [];
    let previousWord = '';
    const unstressed = new Set(['a','al','con','de','del','el','en','la','las','lo','los','me','mi','mis','nos',
      'o','para','por','que','se','sin','su','sus','te','tu','tus','un','una','y']);
    const output = tokens.map(token => {
      if (/^\p{L}/u.test(token)) {
        const word = token.toLowerCase();
        let result = word === 'y' ? 'i' : wordPhonemes(token.replace(/’/g, "'"));
        if (previousWord && /[aeiouáéíóúüy]$/u.test(previousWord)) {
          result = result.replace(/^([ˈˌ]?)([bdɡ])/u, (_, mark, sound) => mark + ({ b: 'β', d: 'ð', 'ɡ': 'ɣ' })[sound]);
        }
        if (unstressed.has(word)) result = result.replace(/[ˈˌ]/gu, '');
        previousWord = word;
        return result;
      }
      if (/^\s+$/u.test(token)) return ' ';
      const clean = token.replace(/[¿¡]/gu, '').replace(/«/gu, '“').replace(/»/gu, '”');
      if (/[^;:,.!?—…"()“”\s-]/u.test(clean)) throw new Error(`unsupported symbol: ${token}`);
      if (/[;:,.!?—…]/u.test(clean)) previousWord = '';
      return clean.replace(/-/g, '—');
    }).join('').replace(/\s+/gu, ' ').trim();
    return assertKokoroPhonemes(output);
  };
}

export async function fromUrl(url, { fetch: get = globalThis.fetch } = {}) {
  const response = await get(url);
  if (!response.ok) throw new Error(`Spanish model: HTTP ${response.status}`);
  return createSpanishG2P(await response.arrayBuffer());
}
