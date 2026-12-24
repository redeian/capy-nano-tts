/**
 * Thai G2P (Grapheme-to-Phoneme) Engine in pure JavaScript.
 * Ported from MakHamTTS / FastThaiG2P.
 */

import { normalize } from "./normalizer.js?v=20261223-g2p2";
import { Tokenizer } from "./tokenizer.js?v=20261223-g2p2";

// Single Thai consonants mapped to their spoken Thai letter name (for standalone consonants)
const THAI_LETTER_NAMES = {
  "ก": "กอ", "ข": "ขอ", "ฃ": "ขอ", "ค": "คอ", "ฅ": "คอ", "ฆ": "คอ",
  "ง": "งอ", "จ": "จอ", "ฉ": "ฉอ", "ช": "ชอ", "ซ": "ซอ", "ฌ": "ชอ",
  "ญ": "ยอ", "ฎ": "ดอ", "ฏ": "ตอ", "ฐ": "ถอ", "ฑ": "ทอ", "ฒ": "ทอ",
  "ณ": "นอ", "ด": "ดอ", "ต": "ตอ", "ถ": "ถอ", "ท": "ทอ", "ธ": "ทอ",
  "น": "นอ", "บ": "บอ", "ป": "ปอ", "ผ": "ผอ", "ฝ": "ฝอ", "พ": "พอ",
  "ฟ": "ฟอ", "ภ": "พอ", "ม": "มอ", "ย": "ยอ", "ร": "รอ", "ล": "ลอ",
  "ว": "วอ", "ศ": "สอ", "ษ": "สอ", "ส": "สอ", "ห": "หอ", "ฬ": "ลอ",
  "อ": "ออ", "ฮ": "ฮอ"
};


// Isolated-character mode for screen readers (NVDA character echo).
// These explicit readings replace dictionary gaps and raw Thai glyphs.
const THAI_CHARACTER_PHONEMES = {
  "ก": "kɔː→",
  "ข": "kʰɔː↗",
  "ฃ": "kʰɔː↗",
  "ค": "kʰɔː→",
  "ฅ": "kʰɔː→",
  "ฆ": "kʰɔː→",
  "ง": "ŋɔː→",
  "จ": "ʨɔː→",
  "ฉ": "ʨʰɔː↗",
  "ช": "ʨʰɔː→",
  "ซ": "sɔː→",
  "ฌ": "ʨʰɔː→",
  "ญ": "jɔː→",
  "ฎ": "dɔː→",
  "ฏ": "tɔː→",
  "ฐ": "tʰɔː↗",
  "ฑ": "tʰɔː→",
  "ฒ": "tʰɔː→",
  "ณ": "nɔː→",
  "ด": "dɔː→",
  "ต": "tɔː→",
  "ถ": "tʰɔː↗",
  "ท": "tʰɔː→",
  "ธ": "tʰɔː→",
  "น": "nɔː→",
  "บ": "bɔː→",
  "ป": "pɔː→",
  "ผ": "pʰɔː↗",
  "ฝ": "fɔː↗",
  "พ": "pʰɔː→",
  "ฟ": "fɔː→",
  "ภ": "pʰɔː→",
  "ม": "mɔː→",
  "ย": "jɔː→",
  "ร": "rɔː→",
  "ล": "lɔː→",
  "ว": "wɔː→",
  "ศ": "sɔː↗",
  "ษ": "sɔː↗",
  "ส": "sɔː↗",
  "ห": "hɔː↗",
  "ฬ": "lɔː→",
  "อ": "ʔɔː→",
  "ฮ": "hɔː→",
  "ะ": "ʔaʔ↓",
  "า": "ʔaː→",
  "ิ": "ʔi↓",
  "ี": "ʔiː→",
  "ึ": "ʔɯʔ↓",
  "ื": "ʔɯː→",
  "ุ": "ʔuʔ↓",
  "ู": "ʔuː→",
  "เ": "ʔeː→",
  "แ": "ʔɛː→",
  "โ": "ʔoː→",
  "ใ": "ʔaj→",
  "ไ": "ʔaj→",
  "ั": "maj↑.han↗.ʔaː→.kaːt↓",
  "็": "maj↑.taj↓.kʰuː↑",
  "่": "maj↑.ʔeːk↓",
  "้": "maj↑.tʰoː→",
  "๊": "maj↑.triː→",
  "๋": "maj↑.ʨat↓.ta↓.waː→",
  "์": "maj↑.tʰan→.tʰa↑.kʰaːt↓",
  "ํ": "nik↑.kʰa↑.hit↓",
  "๎": "jaː→.mak↑.kaːn→",
  "ฺ": "pʰin→.tʰuʔ↑",
  "ๅ": "laːk↑.kʰaːŋ↘",
  "ๆ": "maj↑.ja↑.mok↓",
  "ฦ": "lɯː→",
  "ฤ": "rɯ↑",
  "ฤๅ": "rɯː→",
  "๐": "suːn↗",
  "๑": "nɯŋ↓",
  "๒": "sɔːŋ↗",
  "๓": "saːm↗",
  "๔": "siː↓",
  "๕": "haː↘",
  "๖": "hok↓",
  "๗": "ʨet↓",
  "๘": "pɛːt↓",
  "๙": "kaːw↘"
};

// TLTK/FastThaiG2P rule-based OOV fallback returns Wiktionary IPA.  The
// predictor was trained on the Kokoro phoneme convention, so map tones and
// affricates exactly as FastThaiG2P's ipa_to_kokoro helper does.
function ipaToKokoro(ipa) {
  let p = String(ipa).replace(/\//g, "").trim();
  p = p.replace(/t͡ɕʰ/g, "ʨʰ").replace(/t͡ɕ/g, "ʨ");
  p = p.replace(/˩˩˦/g, "↗").replace(/˥˩/g, "↘").replace(/˦˥/g, "↑")
    .replace(/˨˩/g, "↓").replace(/˧/g, "→");
  return p.replace(/[̯̚͡]/g, "").replace(/g/g, "ɡ");
}


export class G2P {
  constructor(dict, oovFallback = null) {
    this.dict = dict || {};
    this.tokenizer = new Tokenizer(this.dict);
    this.oovFallback = oovFallback;
  }

  setDictionary(dict) {
    this.dict = dict;
    this.tokenizer = new Tokenizer(this.dict);
  }

  setOovFallback(fallback) {
    this.oovFallback = fallback;
  }

  // A name such as ปัณฑารีย์ is not an IPA-dictionary word.  The JS
  // dictionary tokenizer then splits it into short dictionary pieces and
  // isolated characters.  This predicate detects that case so the whole
  // text can be re-parsed with the TLTK pseudo-syllable OOV path.
  needsOovFallback(text) {
    // English spans are handled by misaki-js, not this Thai dictionary.  Ignore
    // Latin runs here so English letter-name tokens do not trigger a Thai
    // whole-sentence fallback.
    const thaiOnly = normalize(String(text).replace(/[A-Za-z0-9]+/g, " "));
    const tokens = this.tokenizer.tokenize(thaiOnly)
      .map((t) => t.trim()).filter(Boolean);
    if (!tokens.some((t) => t.length > 1 && /[\u0E00-\u0E7F]/.test(t))) return false;
    return tokens.some((t) => !this.dict[t] && /[\u0E00-\u0E7F]/.test(t));
  }

  // The whole input is one short Thai word that is not in the IPA dictionary.
  // This catches names such as โจ and เต้ whose pieces happen to be dictionary
  // tokens, but whose concatenation is not a word.  Only standalone input is
  // eligible; sentence chunks must not use this path.
  isStandaloneName(text) {
    const n = normalize(text).trim();
    if (!n || n.length < 2 || n.length > 20) return false;
    if (!/^[\u0E00-\u0E7F]+$/.test(n)) return false;
    return !this.dict[n];
  }

  convertStandaloneName(text) {
    if (this.oovFallback && this.isStandaloneName(text)) {
      try {
        const ipa = this.oovFallback.convert(normalize(text).trim());
        if (ipa) return ipaToKokoro(ipa);
      } catch (err) {
        // Fall through to the normal dictionary path.
      }
    }
    return this.convert(text);
  }

  /**
   * Convert Thai text into Kokoro phoneme representation.
   */
  convert(text) {
    if (!text || !text.trim()) return "";

    const normalized = normalize(text);
    // TLTK's OOV converter accepts one word at a time; it returns null when a
    // sentence contains whitespace.  Resolve each whitespace-delimited Thai
    // segment (e.g. "เต้หล่อมาก" + "มิ้นท์สวยมาก") before dictionary tokenizing.
    if (this.oovFallback && /\s/.test(normalized)) {
      const parts = normalized.split(/\s+/).filter(Boolean);
      if (parts.length > 1) {
        const resolved = [];
        for (const part of parts) {
          let done = false;
          if (this.needsOovFallback(part) || this.isStandaloneName(part)) {
            try {
              const ipa = this.oovFallback.convert(part);
              if (ipa) {
                const mapped = ipaToKokoro(ipa);
                if (mapped) { resolved.push(mapped); done = true; }
              }
            } catch (err) {
              // Use the dictionary path for this part.
            }
          }
          if (!done) resolved.push(this.convert(part));
        }
        return resolved.join(" ").replace(/\s+/g, " ").trim();
      }
    }
    const tokens = this.tokenizer.tokenize(normalized);
    const phonemeParts = [];

    // Proper names are OOV names, not strings of letter names.  TLTK's
    // syllable parser handles a whole name/sentence correctly, so use its
    // IPA path before applying the legacy sub-word/character fallback.
    if (this.oovFallback && this.needsOovFallback(normalized)) {
      try {
        const ipa = this.oovFallback.convert(normalized);
        if (ipa) {
          const mapped = ipaToKokoro(ipa);
          if (mapped) return mapped;
        }
      } catch (err) {
        // Fall back to the dictionary tokenizer below.
      }
    }

    for (let i = 0; i < tokens.length; i++) {
      const token = tokens[i].trim();
      if (!token) continue;
      if (token.length === 1 && THAI_CHARACTER_PHONEMES[token]) {
        phonemeParts.push(THAI_CHARACTER_PHONEMES[token]);
        continue;
      }

      // 1. Exact match in Kokoro phoneme dictionary
      if (this.dict[token]) {
        phonemeParts.push(this.dict[token]);
        continue;
      }

      // 2. Standalone Thai consonant name
      if (THAI_LETTER_NAMES[token] && this.dict[THAI_LETTER_NAMES[token]]) {
        phonemeParts.push(this.dict[THAI_LETTER_NAMES[token]]);
        continue;
      }

      if (this.oovFallback && token.length > 1 && /[\u0E00-\u0E7F]/.test(token)) {
        try {
          const ipa = this.oovFallback.convert(token);
          if (ipa) {
            const mapped = ipaToKokoro(ipa);
            if (mapped) {
              phonemeParts.push(mapped);
              continue;
            }
          }
        } catch (err) {
          // Fall back to the legacy sub-word path below.
        }
      }

      // 3. Sub-word fallback for compound words not directly in dict
      let subIdx = 0;
      let matchedAny = false;
      const subParts = [];
      while (subIdx < token.length) {
        let subMatch = null;
        for (let l = token.length - subIdx; l >= 1; l--) {
          const sub = token.substring(subIdx, subIdx + l);
          if (this.dict[sub]) {
            subMatch = sub;
            break;
          }
        }
        if (subMatch) {
          subParts.push(this.dict[subMatch]);
          subIdx += subMatch.length;
          matchedAny = true;
        } else {
          // If a single Thai character has a letter name
          const singleChar = token[subIdx];
          if (THAI_LETTER_NAMES[singleChar] && this.dict[THAI_LETTER_NAMES[singleChar]]) {
            subParts.push(this.dict[THAI_LETTER_NAMES[singleChar]]);
            matchedAny = true;
          } else {
            // Keep punctuation/Latin symbol as is if applicable
            subParts.push(singleChar);
          }
          subIdx++;
        }
      }

      if (matchedAny) {
        phonemeParts.push(subParts.join(" "));
      } else {
        // Fallback: pass token as is (punctuation/symbols)
        phonemeParts.push(token);
      }
    }

    return phonemeParts.join(" ").replace(/\s+/g, " ").trim();
  }
}
