#!/usr/bin/env node
/**
 * g2p_bridge.mjs — Exact Node.js bridge reusing Capy Nano TTS's browser G2P front end.
 *
 * Reuses (without modifying):
 *   - docs/vendor/makham-g2p/g2p.js
 *   - docs/vendor/makham-g2p/dict.json
 *   - docs/vendor/makham-g2p/tltk-oov.js
 *   - docs/vendor/makham-g2p/tltk-oov-data.json.gz
 *   - model/vocab.json
 *
 * Mirrors docs/app.js normalization, code/password detection, standalone loanword
 * lexicon, and BOS/EOS wrapping verbatim so training IDs match runtime inference.
 *
 * Usage:
 *   node training_v2/g2p_bridge.mjs --verify-presets
 *   node training_v2/g2p_bridge.mjs --input prompts.jsonl --output g2p_prompts.jsonl [--en-g2p misaki|passthrough-warn] [--en-cache en_cache.json]
 *   node training_v2/g2p_bridge.mjs --text "สวัสดีค่ะ ขอบคุณที่ใช้บริการ AI marketing"
 */

import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { fileURLToPath, pathToFileURL } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, "..");

const DEFAULT_DICT_PATH = path.join(REPO_ROOT, "docs/vendor/makham-g2p/dict.json");
const DEFAULT_G2P_PATH = path.join(REPO_ROOT, "docs/vendor/makham-g2p/g2p.js");
const DEFAULT_TLTK_JS_PATH = path.join(REPO_ROOT, "docs/vendor/makham-g2p/tltk-oov.js");
const DEFAULT_TLTK_DATA_PATH = path.join(REPO_ROOT, "docs/vendor/makham-g2p/tltk-oov-data.json.gz");
const DEFAULT_VOCAB_PATH = path.join(REPO_ROOT, "model/vocab.json");
const DEFAULT_PRESETS_PATH = path.join(REPO_ROOT, "docs/model/prompt_ids.json");

/* Mirrored verbatim from docs/app.js */
const ENGLISH_SPAN_RE = /[A-Za-z]+(?:[ '\-][A-Za-z]+)*/g;
const CODE_TRIGGER_RE = /(?:\b(?:password|pass\s*code|passcode|verification\s*code|activation\s*code|security\s*code|product\s*code|coupon\s*code|promo\s*code|access\s*code|OTP|PIN|code)\b|รหัสผ่าน|รหัส(?:\s*(?:OTP|PIN|ยืนยัน|ตรวจสอบ|เปิดใช้งาน|สินค้า|ส่วนลด))?)\s*(?:คือ|เป็น|:|：|=|is)?\s*["“'‘]?([A-Za-z0-9][A-Za-z0-9@._\-!#$%&*+]{1,31})/giu;
const CODE_STOPWORDS = new Set([
  "please", "is", "are", "was", "not", "wrong", "incorrect", "expired",
  "reset", "change", "forgot", "required", "correct", "your", "the"
]);
const ENGLISH_THAI_LEXICON = {
  "iphone": "ไอโฟน",
  "workout": "เวิร์กเอาต์",
  "canva": "แคนวา",
  "like": "ไลก์"
};

function normalizeForSpeech(text) {
  let s = String(text).normalize("NFC").replace(/[\u200B-\u200D\uFEFF]/g, "");
  // Thai postcodes must be spoken digit-by-digit: 1 0 3 3 0, not as one big integer.
  if (/(รหัสไปรษณีย์|ที่อยู่|ส่งของมาที่|จัดส่ง)/.test(s)) {
    s = s.replace(/(?<!\d)(\d{5})(?!\d)/g, (m) => [...m].join(" "));
  }
  return s.replace(/\s+/g, " ").trim();
}

function collectCodeSpans(text) {
  const spans = [];
  const re = new RegExp(CODE_TRIGGER_RE.source, CODE_TRIGGER_RE.flags);
  for (const m of text.matchAll(re)) {
    const value = m[1];
    if (CODE_STOPWORDS.has(value.toLowerCase())) continue;
    const trigger = m[0].slice(0, m[0].length - value.length).trim().toLowerCase();
    const triggerCore = trigger.replace(/[:：=]/g, " ").replace(/\bis\b/g, " ").trim();
    if (triggerCore === "code" && !/[0-9A-Z@._\-!#$%&*+]/.test(value)) continue;
    spans.push({
      start: m.index + m[0].length - value.length,
      end: m.index + m[0].length,
      value
    });
  }
  return spans.sort((a, b) => a.start - b.start);
}

function parseArgs(argv) {
  const args = {
    input: null,
    output: null,
    text: null,
    vocab: DEFAULT_VOCAB_PATH,
    presets: DEFAULT_PRESETS_PATH,
    enG2p: "passthrough-warn",
    enCache: null,
    verifyPresets: false,
    quiet: false
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--input") args.input = argv[++i];
    else if (a === "--output") args.output = argv[++i];
    else if (a === "--text") args.text = argv[++i];
    else if (a === "--vocab") args.vocab = argv[++i];
    else if (a === "--presets") args.presets = argv[++i];
    else if (a === "--en-g2p") args.enG2p = argv[++i];
    else if (a === "--en-cache") args.enCache = argv[++i];
    else if (a === "--verify-presets") args.verifyPresets = true;
    else if (a === "--quiet") args.quiet = true;
    else if (a === "-h" || a === "--help") {
      console.error(`Usage:
  node training_v2/g2p_bridge.mjs --verify-presets
  node training_v2/g2p_bridge.mjs --input in.jsonl --output out.jsonl [--en-g2p misaki|passthrough-warn] [--en-cache cache.json]
  node training_v2/g2p_bridge.mjs --text "..."`);
      process.exit(0);
    } else {
      throw new Error(`Unknown argument: ${a}`);
    }
  }
  return args;
}

async function createThaiG2P() {
  const g2pMod = await import(pathToFileURL(DEFAULT_G2P_PATH).href);
  const dict = JSON.parse(fs.readFileSync(DEFAULT_DICT_PATH, "utf8"));
  const g2p = new g2pMod.G2P(dict);
  let tltkLoaded = false;

  async function ensureOovFallback(text) {
    if (tltkLoaded || g2p.oovFallback) return;
    if (!(g2p.needsOovFallback(text) || g2p.isStandaloneName(text))) return;
    const tltkMod = await import(pathToFileURL(DEFAULT_TLTK_JS_PATH).href);
    const gz = fs.readFileSync(DEFAULT_TLTK_DATA_PATH);
    const jsonBuf = zlib.gunzipSync(gz);
    const data = JSON.parse(jsonBuf.toString("utf8"));
    g2p.setOovFallback(tltkMod.createTltkOovFallback(data));
    tltkLoaded = true;
  }

  return { g2p, ensureOovFallback };
}

async function createEnglishResolver({ enG2pMode, enCachePath, quiet }) {
  const cache = new Map();
  if (enCachePath) {
    if (!fs.existsSync(enCachePath)) {
      throw new Error(`--en-cache file not found: ${enCachePath}`);
    }
    const raw = JSON.parse(fs.readFileSync(enCachePath, "utf8"));
    for (const [k, v] of Object.entries(raw)) {
      cache.set(String(k).trim().toLowerCase().replace(/\s+/g, " "), String(v));
    }
  }

  let misakiFn = null;
  let misakiTried = false;
  let misakiLoadError = null;
  const warned = new Set();

  function formatError(err) {
    if (!err) return "unknown error";
    const msg = err.message || String(err);
    const causeMsg = err.cause?.message;
    return causeMsg ? `${msg} (${causeMsg})` : msg;
  }

  async function importMisakiModule() {
    const override = process.env.CAPY_MISAKI_MODULE?.trim();
    if (override) {
      const isUrl = override.startsWith("file://") || override.startsWith("http://") || override.startsWith("https://");
      const looksLikePath = override.startsWith("/") || override.startsWith("./") || override.startsWith("../") || /\.[mc]?js$/i.test(override);
      const spec = isUrl ? override : (looksLikePath ? pathToFileURL(path.resolve(override)).href : override);
      const mod = await import(spec);
      return { mod, modUrl: isUrl ? spec : (looksLikePath ? spec : null) };
    }

    try {
      const mod = await import("misaki-js");
      let modUrl = null;
      try {
        modUrl = import.meta.resolve("misaki-js");
      } catch {
        modUrl = null;
      }
      return { mod, modUrl };
    } catch (err) {
      if (err?.code !== "ERR_MODULE_NOT_FOUND") throw err;
      const candidates = [
        path.join(REPO_ROOT, "node_modules", "misaki-js", "src", "node.js"),
        path.join(process.cwd(), "node_modules", "misaki-js", "src", "node.js"),
      ];
      for (const cand of candidates) {
        if (fs.existsSync(cand)) {
          const url = pathToFileURL(cand).href;
          const mod = await import(url);
          return { mod, modUrl: url };
        }
      }
      throw err;
    }
  }

  async function loadMisakiIfRequested() {
    if (misakiTried) return misakiFn;
    misakiTried = true;
    if (enG2pMode !== "misaki") return null;
    try {
      const { mod, modUrl } = await importMisakiModule();
      if (typeof mod.fromDir === "function") {
        // Node.js entry point (misaki-js/src/node.js): reads dictionary files from disk via node:fs/promises.
        const loadAccent = mod.fromDir();
        misakiFn = await loadAccent("us");
      } else if (typeof mod.createEnglishG2P === "function") {
        let dataDir = null;
        if (modUrl && modUrl.startsWith("file://")) {
          const pkgDir = path.dirname(fileURLToPath(modUrl));
          const candidateDataDir = path.resolve(pkgDir, "..", "data");
          if (fs.existsSync(candidateDataDir)) dataDir = candidateDataDir;
        }
        if (dataDir) {
          const loadAccent = mod.createEnglishG2P({
            json: async (name) => JSON.parse(await fs.promises.readFile(path.join(dataDir, name), "utf8")),
            binary: async (name) => {
              const b = await fs.promises.readFile(path.join(dataDir, name));
              return b.buffer.slice(b.byteOffset, b.byteOffset + b.length);
            },
          });
          misakiFn = await loadAccent("us");
        } else if (typeof mod.fromUrl === "function") {
          const loadAccent = mod.fromUrl("https://cdn.jsdelivr.net/npm/misaki-js@0.2.0/data/");
          misakiFn = await loadAccent("us");
        } else {
          throw new Error("misaki-js data directory not found and fromUrl not exported");
        }
      } else if (typeof mod.fromUrl === "function") {
        // Never pass a file:// URL to fetch(); use HTTPS CDN fallback only when no disk loader exists.
        const loadAccent = mod.fromUrl("https://cdn.jsdelivr.net/npm/misaki-js@0.2.0/data/");
        misakiFn = await loadAccent("us");
      } else if (typeof mod.default === "function") {
        misakiFn = mod.default;
      } else {
        throw new Error("misaki-js module did not export fromDir, createEnglishG2P, fromUrl, or default");
      }
      misakiLoadError = null;
    } catch (err) {
      misakiLoadError = err;
      if (!quiet) {
        console.error(`[warn] misaki-js unavailable (${formatError(err)}); install misaki-js or pass --en-cache.`);
      }
      misakiFn = null;
    }
    return misakiFn;
  }

  return async function resolveEnglish(span) {
    const key = span.trim().toLowerCase().replace(/\s+/g, " ");
    if (cache.has(key)) {
      return { phonemes: cache.get(key), source: "cache" };
    }
    const fn = await loadMisakiIfRequested();
    if (fn) {
      const ph = String(fn(span) || "").trim();
      if (ph) return { phonemes: ph, source: "misaki" };
    }
    if (enG2pMode === "misaki" && !fn) {
      const reason = misakiLoadError ? ` (cause: ${formatError(misakiLoadError)})` : "";
      throw new Error(`English span "${span}" encountered, --en-g2p misaki requested, and misaki-js/cache unavailable${reason}.`);
    }
    if (!quiet && !warned.has(key)) {
      warned.add(key);
      console.error(`[warn] No English G2P entry for "${span}"; passing raw text through (install misaki-js or supply --en-cache).`);
    }
    // Check word-by-word cache fallback before returning raw span
    const words = span.trim().split(/\s+/);
    if (words.length > 1 && words.every((w) => cache.has(w.toLowerCase()))) {
      return { phonemes: words.map((w) => cache.get(w.toLowerCase())).join(" "), source: "cache_words" };
    }
    return { phonemes: span, source: "passthrough" };
  };
}

function phonemesToIds(phonemes, vocab) {
  const ids = [0];
  for (const ch of phonemes) {
    if (Object.prototype.hasOwnProperty.call(vocab, ch)) {
      ids.push(vocab[ch]);
    }
  }
  ids.push(0);
  return ids;
}

async function convertPlainTextWithSegments(text, g2p, resolveEnglish) {
  const segments = [];
  const parts = [];
  let last = 0;
  const re = new RegExp(ENGLISH_SPAN_RE.source, ENGLISH_SPAN_RE.flags);
  const wholeKey = text.trim().toLowerCase().replace(/\s+/g, " ");
  const standaloneLoanword = Object.prototype.hasOwnProperty.call(ENGLISH_THAI_LEXICON, wholeKey);
  const singleLatinLetter = /^[A-Za-z]$/.test(text.trim());

  for (const m of text.matchAll(re)) {
    const before = text.slice(last, m.index);
    if (before.trim()) {
      const ph = g2p.convert(before).trim();
      if (ph) {
        parts.push(ph);
        segments.push({ kind: "th", text: before.trim(), phonemes: ph });
      }
    }
    const spanText = m[0];
    let spoken = "";
    let kind = "en";
    let enSource = "thai_lexicon";
    if (singleLatinLetter) {
      spoken = g2p.convert(text.trim()).trim();
      kind = "code";
      enSource = "single_letter";
    } else if (standaloneLoanword) {
      spoken = g2p.convert(ENGLISH_THAI_LEXICON[wholeKey]).trim();
      kind = "th";
      enSource = "standalone_loanword";
    } else {
      const res = await resolveEnglish(spanText);
      spoken = res.phonemes.trim();
      enSource = res.source;
    }
    if (spoken) {
      parts.push(spoken);
      segments.push({ kind, text: spanText, phonemes: spoken, source: enSource });
    }
    last = m.index + m[0].length;
  }

  const after = text.slice(last);
  if (after.trim()) {
    const ph = g2p.convert(after).trim();
    if (ph) {
      parts.push(ph);
      segments.push({ kind: "th", text: after.trim(), phonemes: ph });
    }
  }

  return {
    phonemes: parts.join(" ").replace(/\s+/g, " ").trim(),
    segments
  };
}

async function convertText(text, thaiCtx, resolveEnglish, vocab) {
  const { g2p, ensureOovFallback } = thaiCtx;
  const speechText = normalizeForSpeech(text);
  await ensureOovFallback(speechText);

  if (g2p.isStandaloneName(speechText)) {
    const ph = g2p.convertStandaloneName(speechText).replace(/\s+/g, " ").trim();
    const ids = phonemesToIds(ph, vocab);
    if (ids.length > 2) {
      return {
        text,
        speech_text: speechText,
        phonemes: ph,
        ids,
        segments: [{ kind: "th", text: speechText, phonemes: ph, source: "tltk_standalone_name" }],
        oov_fallback_used: Boolean(g2p.oovFallback)
      };
    }
  }

  const allParts = [];
  const allSegments = [];
  let last = 0;

  for (const span of collectCodeSpans(speechText)) {
    if (span.start > last) {
      const plain = await convertPlainTextWithSegments(speechText.slice(last, span.start), g2p, resolveEnglish);
      if (plain.phonemes) allParts.push(plain.phonemes);
      allSegments.push(...plain.segments);
    }
    const spoken = Array.from(span.value).filter((ch) => /[A-Za-z0-9]/.test(ch)).join(" ");
    if (spoken) {
      const ph = g2p.convert(spoken).trim();
      if (ph) {
        allParts.push(ph);
        allSegments.push({ kind: "code", text: span.value, phonemes: ph, source: "code_spelling" });
      }
    }
    last = span.end;
  }

  if (last < speechText.length) {
    const plain = await convertPlainTextWithSegments(speechText.slice(last), g2p, resolveEnglish);
    if (plain.phonemes) allParts.push(plain.phonemes);
    allSegments.push(...plain.segments);
  }

  const phonemes = allParts.join(" ").replace(/\s+/g, " ").trim();
  const ids = phonemesToIds(phonemes, vocab);
  const droppedChars = [...new Set([...phonemes].filter((ch) => !Object.prototype.hasOwnProperty.call(vocab, ch)))];
  return {
    text,
    speech_text: speechText,
    phonemes,
    ids,
    segments: allSegments,
    dropped_chars: droppedChars
  };
}

function arraysEqual(a, b) {
  if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
}

// Documented differences between precomputed Python FastThaiG2P strings in
// docs/model/prompt_ids.json and live browser JS docs/vendor/makham-g2p/g2p.js.
// Keeping g2p_bridge.mjs identical to live browser JS guarantees training IDs
// match runtime typed text verbatim.
const KNOWN_PYTHON_VS_JS_PRESET_DIFFS = {
  "kiosk:female": { from: "!→", to: "!" },
  "kiosk:male": { from: "!→", to: "!" },
  "device:female": { from: "jiː↘ sip↓.haː↘", to: "jiː↘.sip↓ haː↘" },
  "device:male": { from: "jiː↘ sip↓.haː↘", to: "jiː↘.sip↓ haː↘" }
};

async function verifyPresets(presetsPath, thaiCtx, resolveEnglish, vocab) {
  const presets = JSON.parse(fs.readFileSync(presetsPath, "utf8"));
  let exactPassed = 0;
  let knownDiffs = 0;
  let total = 0;
  const failures = [];
  const knownDiffDetails = [];

  for (const row of presets) {
    for (const [gender, tKey, pKey, iKey] of [
      ["female", "text_f", "phonemes_f", "ids_f"],
      ["male", "text_m", "phonemes_m", "ids_m"]
    ]) {
      total++;
      const res = await convertText(row[tKey], thaiCtx, resolveEnglish, vocab);
      const phOk = res.phonemes === row[pKey];
      const idOk = arraysEqual(res.ids, row[iKey]);
      if (phOk && idOk) {
        exactPassed++;
        continue;
      }
      const diffKey = `${row.key}:${gender}`;
      const rule = KNOWN_PYTHON_VS_JS_PRESET_DIFFS[diffKey];
      if (rule) {
        const normalizedExpectedPh = row[pKey].replace(rule.from, rule.to);
        const normalizedExpectedIds = phonemesToIds(normalizedExpectedPh, vocab);
        if (res.phonemes === normalizedExpectedPh && arraysEqual(res.ids, normalizedExpectedIds)) {
          knownDiffs++;
          knownDiffDetails.push({ key: diffKey, preset_py: rule.from, live_js: rule.to });
          continue;
        }
      }
      failures.push({
        key: row.key,
        gender,
        text: row[tKey],
        expected_phonemes: row[pKey],
        got_phonemes: res.phonemes,
        ids_match: idOk,
        expected_ids_len: row[iKey].length,
        got_ids_len: res.ids.length
      });
    }
  }

  // Verify TLTK pseudo-syllable OOV name fallback matches V023_NAME_G2P.md
  const oovText = "เต้หล่อมาก มิ้นท์สวยมาก";
  const oovExpected = "teː↘.lɔː↓.maːk↘ min↑.suaj↗.maːk↘";
  const oovRes = await convertText(oovText, thaiCtx, resolveEnglish, vocab);
  const oovOk = oovRes.phonemes === oovExpected && oovRes.ids.length > 2;
  if (!oovOk) {
    failures.push({
      key: "tltk_oov_name",
      text: oovText,
      expected_phonemes: oovExpected,
      got_phonemes: oovRes.phonemes
    });
  }

  if (failures.length > 0 || exactPassed !== 14 || knownDiffs !== 4 || total !== 18) {
    console.error(`[FAIL] Preset verification: exact=${exactPassed}/${total}, known_js_diffs=${knownDiffs}, oov_ok=${oovOk}`);
    console.error(JSON.stringify(failures, null, 2));
    process.exit(1);
  }
  console.log(JSON.stringify({
    status: "ok",
    verified_presets: presets.length,
    exact_matches: exactPassed,
    known_python_vs_js_diffs: knownDiffs,
    checks_total: total,
    unexpected_mismatches: 0,
    tltk_oov_name_ok: oovOk,
    known_diff_details: knownDiffDetails
  }));
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const vocab = JSON.parse(fs.readFileSync(args.vocab, "utf8"));
  const thaiCtx = await createThaiG2P();
  const resolveEnglish = await createEnglishResolver({
    enG2pMode: args.enG2p,
    enCachePath: args.enCache,
    quiet: args.quiet
  });

  if (args.verifyPresets) {
    await verifyPresets(args.presets, thaiCtx, resolveEnglish, vocab);
    return;
  }

  if (args.text !== null) {
    const res = await convertText(args.text, thaiCtx, resolveEnglish, vocab);
    console.log(JSON.stringify(res, null, 2));
    return;
  }

  if (!args.input) {
    throw new Error("Provide one of --verify-presets, --text, or --input <jsonl>.");
  }

  const lines = fs.readFileSync(args.input, "utf8").split(/\r?\n/).filter((l) => l.trim());
  const outLines = [];
  for (const line of lines) {
    const row = JSON.parse(line);
    const out = { ...row };
    // Convert primary text field, plus text_f / text_m if present.
    const primary = await convertText(row.text, thaiCtx, resolveEnglish, vocab);
    out.speech_text = primary.speech_text;
    out.phonemes = primary.phonemes;
    out.ids = primary.ids;
    out.segments = primary.segments;
    if (primary.dropped_chars && primary.dropped_chars.length) {
      out.dropped_chars = primary.dropped_chars;
    }
    if (row.text_f && row.text_f !== row.text) {
      const f = await convertText(row.text_f, thaiCtx, resolveEnglish, vocab);
      out.phonemes_f = f.phonemes;
      out.ids_f = f.ids;
      out.segments_f = f.segments;
    } else if (row.text_f) {
      out.phonemes_f = primary.phonemes;
      out.ids_f = primary.ids;
      out.segments_f = primary.segments;
    }
    if (row.text_m && row.text_m !== row.text) {
      const m = await convertText(row.text_m, thaiCtx, resolveEnglish, vocab);
      out.phonemes_m = m.phonemes;
      out.ids_m = m.ids;
      out.segments_m = m.segments;
    } else if (row.text_m) {
      out.phonemes_m = primary.phonemes;
      out.ids_m = primary.ids;
      out.segments_m = primary.segments;
    }
    outLines.push(JSON.stringify(out));
  }

  if (args.output) {
    fs.mkdirSync(path.dirname(path.resolve(args.output)), { recursive: true });
    fs.writeFileSync(args.output, outLines.join("\n") + (outLines.length ? "\n" : ""), "utf8");
    if (!args.quiet) {
      console.error(`[ok] g2p_bridge wrote ${outLines.length} rows -> ${args.output}`);
    }
  } else {
    process.stdout.write(outLines.join("\n") + (outLines.length ? "\n" : ""));
  }
}

main().catch((err) => {
  console.error(`[error] ${err.stack || err.message}`);
  process.exit(1);
});
