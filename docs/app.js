/* Capy Nano TTS — live ONNX Runtime Web demo + page interactions. */
document.documentElement.classList.add("js");

const MODEL_URL = "model/capy_nano_tts_stream_int8_min_perrow.onnx";
const PROMPTS_URL = "model/prompt_ids.json";
const VOCAB_URL = "model/vocab.json";
const ORT_URL = "vendor/onnxruntime-web/ort.min.js";
const ORT_WASM = new URL("vendor/onnxruntime-web/", document.baseURI).href;
const MISAKI_JS_URL = new URL("vendor/misaki-js/src/index.js", document.baseURI).href;
const MISAKI_DATA_URL = new URL("vendor/misaki-js/data/", document.baseURI).href;
const MAX_CHARS = 2000;
const MAX_CHARS_LABEL = MAX_CHARS.toLocaleString("en-US");
const AUDIO_CACHE_VERSION = "20261229-v025-int8";
const VOICE_META = [
  { id: 0, name: "clean_female", label: "หญิงใส", gender: "female" },
  { id: 1, name: "clean_male", label: "ชายหนุ่มใส", gender: "male" }
];

const STATE_SPECS = [
  ["enc_kv", [4, 2, 1, 4, 60, 24], "float32"],
  ["dec_kv", [4, 2, 1, 4, 122, 40], "float32"],
  ["enc_pos", [1], "int64"],
  ["dec_pos", [1], "int64"],
  ["stem_buf", [1, 88, 3], "float32"],
  ["conv_buf", [1, 120, 90], "float32"],
  ["phase_state", [1], "float32"],
  ["ola_tail", [1, 212], "float32"],
  ["noise_pos", [1], "int64"]
];

const ui = {
  input: document.getElementById("live-input"),
  charCount: document.getElementById("live-char-count"),
  generate: document.getElementById("live-generate"),
  status: document.getElementById("live-status"),
  audio: document.getElementById("live-audio"),
  voiceCaption: document.getElementById("live-voice-caption"),
  voiceChips: Array.from(document.querySelectorAll("[data-live-voice]")),
  wavePlay: document.getElementById("wave-play-btn"),
  download: document.getElementById("live-download"),
  waveBars: document.getElementById("wave-bars"),
  waveCurrent: document.getElementById("wave-current"),
  waveDuration: document.getElementById("wave-duration"),
  text: document.getElementById("live-text"),
  time: document.getElementById("live-time"),
  audioSec: document.getElementById("live-audio-sec"),
  rtf: document.getElementById("live-rtf"),
  chips: Array.from(document.querySelectorAll("[data-live-prompt]"))
};

let prompts = {};
let promptLoadPromise = null;
let selectedPrompt = "queue";
let selectedVoice = 1; // website default: clean_male (ชายหนุ่มใส); switchable to clean_female
let lastGeneratedText = "";
let ortLib = null;
let session = null;
let voiceData = null;
let loadingPromise = null;
let generating = false;
let generationRun = 0;
let lastUrl = null;
let lastDownloadName = "capy-nano-tts.wav";
let vocab = null;
let vocabPromise = null;
let cleanG2P = null;
let cleanG2PPromise = null;
let oovFallbackPromise = null;
let phraseSplitter = null;
let phraseSplitterPromise = null;
let englishG2P = null;
let englishG2PPromise = null;

const WAVE_PLAY_ICON = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M8 5l12 7-12 7z" fill="currentColor"/></svg>';
const WAVE_PAUSE_ICON = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><rect x="7" y="5" width="4" height="14" fill="currentColor"/><rect x="14" y="5" width="4" height="14" fill="currentColor"/></svg>';
let audioCtx = null;
let analyser = null;
let freqData = null;
let sourceNode = null;
let waveRaf = null;
const waveBars = [];

function initWaveBars() {
  if (!ui.waveBars) return;
  for (let i = 0; i < 48; i++) {
    const bar = document.createElement("span");
    bar.style.height = `${18 + ((i * 13 + 7) % 42)}%`;
    ui.waveBars.appendChild(bar);
    waveBars.push(bar);
  }
}

function idleWave() {
  waveBars.forEach((bar, i) => { bar.style.height = `${18 + ((i * 13 + 7) % 42)}%`; });
}

function setPlayIcon(playing) {
  if (!ui.wavePlay) return;
  ui.wavePlay.innerHTML = playing ? WAVE_PAUSE_ICON : WAVE_PLAY_ICON;
  ui.wavePlay.setAttribute("aria-label", playing ? "หยุดเสียง" : "เล่นเสียง");
}

function setWaveReady(ready) {
  if (ui.wavePlay) ui.wavePlay.disabled = !ready;
}

function setDownloadReady(ready) {
  if (!ui.download) return;
  ui.download.disabled = !ready;
  ui.download.title = ready
    ? `ดาวน์โหลด ${lastDownloadName}`
    : "สร้างเสียงก่อนเพื่อดาวน์โหลด";
}

function stopWaveAnim() {
  if (waveRaf !== null) { cancelAnimationFrame(waveRaf); waveRaf = null; }
  idleWave();
}

function setupAudioGraph() {
  if (audioCtx) return true;
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC || !ui.audio) return false;
  try {
    audioCtx = new AC();
    sourceNode = audioCtx.createMediaElementSource(ui.audio);
    analyser = audioCtx.createAnalyser();
    analyser.fftSize = 128;
    analyser.smoothingTimeConstant = 0.78;
    freqData = new Uint8Array(analyser.frequencyBinCount);
    sourceNode.connect(analyser);
    analyser.connect(audioCtx.destination);
    return true;
  } catch (err) {
    return false;
  }
}

function drawWave() {
  if (!analyser || !waveBars.length) return;
  analyser.getByteFrequencyData(freqData);
  const n = waveBars.length;
  for (let i = 0; i < n; i++) {
    const idx = Math.min(freqData.length - 1, Math.floor((i / n) * freqData.length));
    const v = freqData[idx] / 255;
    waveBars[i].style.height = `${Math.max(10, Math.min(100, 10 + v * 90))}%`;
  }
  waveRaf = requestAnimationFrame(drawWave);
}

function startWave() {
  if (!setupAudioGraph()) return;
  if (audioCtx.state === "suspended") audioCtx.resume();
  if (waveRaf === null) drawWave();
}

function formatTime(seconds) {
  if (!Number.isFinite(seconds)) return "0:00";
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function resetWaveUI() {
  stopWaveAnim();
  setPlayIcon(false);
  setWaveReady(false);
  if (ui.waveCurrent) ui.waveCurrent.textContent = "0:00";
  if (ui.waveDuration) ui.waveDuration.textContent = "0:00";
}

let useAudio = null;
let activeUseButton = null;

function setActiveUseButton(btn) {
  if (activeUseButton) {
    activeUseButton.classList.remove("is-playing");
    activeUseButton.setAttribute("aria-pressed", "false");
    const oldIcon = activeUseButton.querySelector(".use-listen-icon");
    if (oldIcon) oldIcon.textContent = "▶";
  }
  activeUseButton = btn;
  if (activeUseButton) {
    activeUseButton.classList.add("is-playing");
    activeUseButton.setAttribute("aria-pressed", "true");
    const newIcon = activeUseButton.querySelector(".use-listen-icon");
    if (newIcon) newIcon.textContent = "■";
  }
}

function initUseCaseAudio() {
  const buttons = Array.from(document.querySelectorAll(".use-listen"));
  if (!buttons.length) return;
  useAudio = new Audio();
  useAudio.preload = "none";
  useAudio.addEventListener("ended", () => setActiveUseButton(null));
  useAudio.addEventListener("play", () => { if (ui.audio) ui.audio.pause(); streamPause(); });
  buttons.forEach((btn) => {
    btn.addEventListener("click", async () => {
      const src = `audio/voices/voice${btn.dataset.useVoice}_${btn.dataset.useKey}.mp3?v=${AUDIO_CACHE_VERSION}`;
      if (activeUseButton === btn && useAudio && !useAudio.paused) {
        useAudio.pause();
        setActiveUseButton(null);
        return;
      }
      try {
        if (useAudio) useAudio.pause();
        setActiveUseButton(null);
        useAudio.src = src;
        useAudio.currentTime = 0;
        await useAudio.play();
        setActiveUseButton(btn);
      } catch (err) {
        setStatus(`เล่นเสียงตัวอย่างไม่สำเร็จ: ${err.message}`);
      }
    });
  });
}

function setStatus(message) {
  if (ui.status) ui.status.textContent = message;
}

function updateCharCount() {
  if (!ui.input || !ui.charCount) return;
  const n = Array.from(ui.input.value).length;
  ui.charCount.textContent = `${n.toLocaleString("en-US")} / ${MAX_CHARS_LABEL}`;
  ui.charCount.style.color = n >= MAX_CHARS ? "var(--orange)" : "";
}

function updatePromptChips() {
  ui.chips.forEach((btn) => {
    const on = btn.dataset.livePrompt === selectedPrompt;
    btn.classList.toggle("is-active", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
}

function voiceMeta(id) {
  return VOICE_META.find((v) => v.id === id) || VOICE_META[0];
}

function voiceLabel(id) {
  const v = voiceMeta(id);
  return `เสียง ${v.id} · ${v.name} — ${v.label}`;
}

function updateVoiceChips() {
  ui.voiceChips.forEach((btn) => {
    const on = Number(btn.dataset.liveVoice) === selectedVoice;
    btn.classList.toggle("is-active", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
  if (ui.voiceCaption) ui.voiceCaption.textContent = voiceLabel(selectedVoice);
}

function promptText(key, voiceId = selectedVoice) {
  const row = prompts[key];
  if (!row) return "";
  return voiceMeta(voiceId).gender === "male" ? row.text_m : row.text_f;
}

function promptIds(key, voiceId = selectedVoice) {
  const row = prompts[key];
  if (!row) return null;
  return voiceMeta(voiceId).gender === "male" ? row.ids_m : row.ids_f;
}

function presetForText(text) {
  return Object.keys(prompts).find((key) => prompts[key].text_f === text || prompts[key].text_m === text) || null;
}

function selectVoice(id) {
  const next = voiceMeta(id);
  if (!next || next.id === selectedVoice) return;
  const currentText = ui.input ? ui.input.value : "";
  const key = presetForText(currentText);
  selectedVoice = next.id;
  updateVoiceChips();
  if (key) {
    selectedPrompt = key;
    const text = promptText(key);
    if (ui.input) ui.input.value = text;
    if (ui.text) ui.text.textContent = text;
    updatePromptChips();
    updateCharCount();
  } else {
    selectedPrompt = null;
    updatePromptChips();
  }
  clearOutput();
  setStatus(modelReady() ? "เปลี่ยนเสียงแล้ว — กด “สร้างเสียง” เพื่อฟังเสียงนี้" : "ยังไม่ได้โหลดโมเดล — กด “สร้างเสียง” ได้เลย ครั้งแรกใช้ประมาณ 0.99 MB");
}

function resetMetrics() {
  if (ui.time) ui.time.textContent = "—";
  if (ui.audioSec) ui.audioSec.textContent = "—";
  if (ui.rtf) ui.rtf.textContent = "—×";
}

function clearOutput(cancelRun = true) {
  if (cancelRun) generationRun++;
  streamStop();
  if (ui.audio) {
    ui.audio.pause();
    ui.audio.removeAttribute("src");
    ui.audio.load();
  }
  if (lastUrl) {
    URL.revokeObjectURL(lastUrl);
    lastUrl = null;
  }
  setDownloadReady(false);
  resetMetrics();
  resetWaveUI();
  lastGeneratedText = "";
}

function selectPreset(key) {
  if (!prompts[key]) {
    setStatus("ยังโหลดตัวอย่างไม่เสร็จ — ลองใหม่อีกครั้ง");
    return;
  }
  selectedPrompt = key;
  const text = promptText(key);
  if (ui.input) ui.input.value = text;
  if (ui.text) ui.text.textContent = text;
  updatePromptChips();
  updateCharCount();
  clearOutput();
  setStatus(modelReady() ? "เลือกตัวอย่างแล้ว — กำลังสร้างเสียง…" : "ยังไม่ได้โหลดโมเดล — กำลังโหลดและสร้างเสียง…");
  // Clicking a preset should generate and play immediately.
  window.setTimeout(generateSelected, 0);
}

function handleInput() {
  if (!ui.input) return;
  let value = ui.input.value;
  if (Array.from(value).length > MAX_CHARS) value = Array.from(value).slice(0, MAX_CHARS).join("");
  if (value !== ui.input.value) ui.input.value = value;
  selectedPrompt = presetForText(value);
  updatePromptChips();
  updateCharCount();
  if (ui.text) ui.text.textContent = value;
  if (lastGeneratedText && value !== lastGeneratedText) clearOutput();
  if (modelReady()) setStatus("ข้อความพร้อม — กด “สร้างเสียง”");
}

function modelReady() {
  return Boolean(session && voiceData && ortLib);
}

async function loadPromptData() {
  // Prompt data changes with the UI; never let a stale browser cache hide new presets.
  const res = await fetch(PROMPTS_URL, { cache: "no-store" });
  if (!res.ok) throw new Error(`รายการตัวอย่าง HTTP ${res.status}`);
  const rows = await res.json();
  if (!Array.isArray(rows)) throw new Error("รูปแบบรายการตัวอย่างไม่ถูกต้อง");
  prompts = Object.fromEntries(rows.map((r) => [r.key, r]));
  const firstKey = prompts[selectedPrompt] ? selectedPrompt : Object.keys(prompts)[0];
  if (ui.input && !ui.input.value) ui.input.value = firstKey ? promptText(firstKey) : "";
  if (ui.text && ui.input && !ui.text.textContent.trim()) ui.text.textContent = ui.input.value;
  updateCharCount();
  updatePromptChips();
  updateVoiceChips();
}

function refreshPromptData() {
  if (!promptLoadPromise) {
    promptLoadPromise = loadPromptData().finally(() => { promptLoadPromise = null; });
  }
  return promptLoadPromise;
}

function ensurePromptData() {
  if (Object.keys(prompts).length) return Promise.resolve();
  return refreshPromptData();
}

function loadOrt() {
  if (window.ort) return Promise.resolve(window.ort);
  if (window.__capyOrtPromise) return window.__capyOrtPromise;
  window.__capyOrtPromise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = ORT_URL;
    script.crossOrigin = "anonymous";
    script.onload = () => window.ort ? resolve(window.ort) : reject(new Error("ไม่พบ ONNX Runtime หลังโหลด"));
    script.onerror = () => reject(new Error("โหลด ONNX Runtime ไม่สำเร็จ"));
    document.head.appendChild(script);
  });
  return window.__capyOrtPromise;
}

function ensureLoaded() {
  if (modelReady()) return Promise.resolve();
  if (loadingPromise) return loadingPromise;
  loadingPromise = (async () => {
    setStatus("กำลังโหลด ONNX Runtime (WebAssembly)…");
    ortLib = await loadOrt();
    ortLib.env.wasm.wasmPaths = ORT_WASM;
    ortLib.env.wasm.numThreads = 1;
    ortLib.env.logLevel = "error";
    setStatus("กำลังโหลดโมเดล INT8_MIN 0.99 MB และเสียง…");
    const [sess, ...voiceBufs] = await Promise.all([
      ortLib.InferenceSession.create(MODEL_URL, { executionProviders: ["wasm"], graphOptimizationLevel: "all" }),
      ...VOICE_META.map((v) => fetch(`model/voices/${v.name}.bin`).then((r) => {
        if (!r.ok) throw new Error(`ไฟล์เสียง HTTP ${r.status}`);
        return r.arrayBuffer();
      }))
    ]);
    session = sess;
    voiceData = voiceBufs.map((buf) => new Float32Array(buf));
    setStatus("โมเดลพร้อมบนเครื่องนี้ — กด “สร้างเสียง”");
  })().catch((err) => {
    loadingPromise = null;
    setStatus(`เดโมโหลดไม่สำเร็จ: ${err.message} — ลองฟังตัวอย่างหรือรีเฟรชหน้า`);
    throw err;
  });
  return loadingPromise;
}

/* ── Text front end: clean FastThaiG2P in the browser ──────────────── */
// OTPs, PINs and other numeric codes are read digit by digit (482913 -> 4 8 2 9 1 3),
// also when words stand between "code" and the number: "รหัส OTP ของคุณคือ 482913".
// Numbers followed by a unit (บาท, นาที, หลัก, ...) are quantities and stay whole.
const CODE_WORD = "(?:รหัส(?!ไปรษณีย์)|โค้ด|(?<![A-Za-z])(?:OTP|PIN|passcode|password|code)(?![A-Za-z]))";
const CODE_DIGITS = "(?<![\\d.,])(\\d{3,12}|\\d{2,4}(?:[ -]\\d{2,4}){1,3})(?![\\d,]|\\.\\d|[ -]\\d)(?!\\s*(?:บาท|นาที|วินาที|ชั่วโมง|วัน|เดือน|ปี|ครั้ง|คน|ชิ้น|รายการ|หลัก|ตัว|แต้ม|คะแนน|เปอร์เซ็นต์|%|ดอลลาร์|minutes?|seconds?|hours?|days?|digits?|baht))";
const CODE_NUMBER_RES = [
  // "code ... is 482913"
  new RegExp(`(${CODE_WORD}(?:[^\\d\\n]|\\d\\s*(?:หลัก|ตัว|digits?)){0,40}?(?:คือ|เป็น|ได้แก่|[:：=]|\\bis)\\s*["“'‘]?)${CODE_DIGITS}`, "giu"),
  // "code 482913", "code OTP ที่ได้รับ 482913", "code 6 หลัก 482913"
  new RegExp(`(${CODE_WORD}(?:\\s*(?:OTP|PIN|ผ่าน|ยืนยัน|ตรวจสอบ|เปิดใช้งาน|สินค้า|ส่วนลด|ของ(?:คุณ|ท่าน|ลูกค้า)|ที่(?:คุณ|ท่าน)?ได้รับ|นี้|\\d\\s*(?:หลัก|ตัว)))*\\s*["“'‘]?)${CODE_DIGITS}`, "giu"),
];
// "482913 คือรหัส OTP ของคุณ", "ใช้ 482913 เป็นรหัสยืนยัน", "482913 is your OTP"
const NUMBER_THEN_CODE_RE = new RegExp(`${CODE_DIGITS}(?=\\s*(?:คือ|เป็น|is(?:\\s+your)?)\\s*(?:[A-Za-z]+\\s+)?${CODE_WORD})`, "giu");

function spellNumericCodes(text) {
  const spell = (n) => [...n.replace(/\D/g, "")].join(" ");
  let s = text;
  for (const re of CODE_NUMBER_RES) s = s.replace(re, (m, before, n) => before + spell(n));
  return s.replace(NUMBER_THEN_CODE_RE, (m, n) => spell(n));
}

function normalizeForSpeech(text) {
  let s = text.normalize("NFC").replace(/[\u200B-\u200D\uFEFF]/g, "");
  // Phone numbers written with spaces are common in Thai input. Convert the
  // digit groups to the hyphenated form understood by the MakHam normalizer,
  // but only in an explicit phone context (never for prices or order numbers).
  s = s.replace(
    /((?:โทร(?:ศัพท์)?|เบอร์|ติดต่อ|call|tel)\s*[:.]?\s*)(0\d{1,2})[\s-]?(\d{3})[\s-]?(\d{4})(?!\d)/gi,
    (m, prefix, a, b, c) => prefix + a + "-" + b + "-" + c
  );
  // Thai postcodes must be spoken digit-by-digit: 1 0 3 3 0, not as one big integer.
  if (/(รหัสไปรษณีย์|ที่อยู่|ส่งของมาที่|จัดส่ง|จังหวัด|อำเภอ|เขต|แขวง|ตำบล|กรุงเทพ|นคร|เชียง|ภูเก็ต|ขอนแก่น|ชลบุรี|ระยอง|สงขลา)/.test(s)) {
    s = s.replace(/(?<!\d)(\d{5})(?!\d)/g, (m) => [...m].join(" "));
  }
  s = spellNumericCodes(s);
  // Spoken Thai time is commonly written as 14.30 น. Convert the dot form to
  // the colon form only when a time marker follows, so prices/decimals stay
  // decimals (14.30 บาท must remain "14 point 30").
  s = s.replace(/\b([01]?\d|2[0-3])\.([0-5]\d)(?=\s*(?:น\.|นาฬิกา))/g, (m, h, mi) => h + ":" + mi);
  return s.replace(/\s+/g, " ").trim();
}

function ensureVocab() {
  if (vocab) return Promise.resolve(vocab);
  if (!vocabPromise) {
    vocabPromise = fetch(VOCAB_URL, { cache: "force-cache" })
      .then((r) => { if (!r.ok) throw new Error(`vocab HTTP ${r.status}`); return r.json(); })
      .then((v) => { vocab = v; return v; });
  }
  return vocabPromise;
}

function ensureG2P() {
  if (cleanG2P) return Promise.resolve(cleanG2P);
  if (!cleanG2PPromise) {
    cleanG2PPromise = (async () => {
      setStatus("กำลังโหลดตัวอ่านข้อความไทย (FastThaiG2P, ครั้งเดียว)…");
      const g2pUrl = new URL("vendor/makham-g2p/g2p.js?v=20261224-g2p8", document.baseURI).href;
      const dictUrl = new URL("vendor/makham-g2p/dict.json", document.baseURI).href;
      const [mod, dict] = await Promise.all([
        import(g2pUrl),
        fetch(dictUrl, { cache: "force-cache" }).then((r) => {
          if (!r.ok) throw new Error(`G2P dictionary HTTP ${r.status}`);
          return r.json();
        })
      ]);
      cleanG2P = new mod.G2P(dict);
      return cleanG2P;
    })().catch((err) => { cleanG2PPromise = null; throw err; });
  }
  return cleanG2PPromise;
}

// Proper names/nicknames are not dictionary words.  Load the TLTK
// pseudo-syllable OOV parser only when the dictionary tokenizer sees a
// name-like OOV token (lazy, after the normal dictionary path is ready).
function ensureOovFallback(text) {
  if (!cleanG2P || cleanG2P.oovFallback ||
      !(cleanG2P.needsOovFallback(text) || cleanG2P.isStandaloneName(text))) {
    return Promise.resolve();
  }
  if (!oovFallbackPromise) {
    oovFallbackPromise = (async () => {
      const modUrl = new URL("vendor/makham-g2p/tltk-oov.js?v=20261224-name1", document.baseURI).href;
      const dataUrl = new URL("vendor/makham-g2p/tltk-oov-data.json.gz", document.baseURI).href;
      const [mod, response] = await Promise.all([
        import(modUrl),
        fetch(dataUrl, { cache: "force-cache" })
      ]);
      if (!response.ok) throw new Error(`TLTK OOV data HTTP ${response.status}`);
      const compressed = await response.arrayBuffer();
      const stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream("gzip"));
      const data = JSON.parse(await new Response(stream).text());
      cleanG2P.setOovFallback(mod.createTltkOovFallback(data));
    })().catch((err) => { oovFallbackPromise = null; throw err; });
  }
  return oovFallbackPromise;
}

function ensureEnglishG2P() {
  if (englishG2P) return Promise.resolve(englishG2P);
  if (!englishG2PPromise) {
    englishG2PPromise = (async () => {
      setStatus("กำลังโหลดตัวอ่านภาษาอังกฤษ (misaki-js, ครั้งเดียว)…");
      const mod = await import(MISAKI_JS_URL);
      const loadAccent = mod.fromUrl(MISAKI_DATA_URL);
      englishG2P = await loadAccent("us");
      return englishG2P;
    })().catch((err) => { englishG2PPromise = null; throw err; });
  }
  return englishG2PPromise;
}

/* English words use misaki-js (the same G2P the clean teacher used for the
 * code-switch training data). Only codes/passwords are spelled out. */
const ENGLISH_SPAN_RE = /[A-Za-z]+(?:[ '\-][A-Za-z]+)*/g;
const CODE_TRIGGER_RE = /(?:\b(?:password|pass\s*code|passcode|verification\s*code|activation\s*code|security\s*code|product\s*code|coupon\s*code|promo\s*code|access\s*code|OTP|PIN|code)\b|รหัสผ่าน|รหัส(?:\s*(?:OTP|PIN|ยืนยัน|ตรวจสอบ|เปิดใช้งาน|สินค้า|ส่วนลด))?(?:\s*ของ(?:คุณ|ท่าน|ลูกค้า)(?=\s*(?:คือ|เป็น|[:：=])))?)\s*(?:คือ|เป็น|:|：|=|is)?\s*["“'‘]?([A-Za-z0-9][A-Za-z0-9@._\-!#$%&*+]{1,31})/giu;
const CODE_STOPWORDS = new Set([
  "please", "is", "are", "was", "not", "wrong", "incorrect", "expired",
  "reset", "change", "forgot", "required", "correct", "your", "the"
]);
/* Verified in the hybrid pronunciation probe: these English words are clearer
 * to the small Thai-first model when read through a Thai transliteration than
 * through English G2P. All other English words keep misaki-js. */
const ENGLISH_THAI_LEXICON = {
  "iphone": "ไอโฟน",
  "workout": "เวิร์กเอาต์",
  "canva": "แคนวา",
  "like": "ไลก์"
};

function collectCodeSpans(text) {
  const spans = [];
  const re = new RegExp(CODE_TRIGGER_RE.source, CODE_TRIGGER_RE.flags);
  for (const m of text.matchAll(re)) {
    const value = m[1];
    if (CODE_STOPWORDS.has(value.toLowerCase())) continue;
    const trigger = m[0].slice(0, m[0].length - value.length).trim().toLowerCase();
    const triggerCore = trigger.replace(/[:：=]/g, " ").replace(/\bis\b/g, " ").trim();
    // Bare "code" should only spell an actual code-like token such as
    // "code 482913" or "code AbC-123", not an ordinary lowercase word.
    if (triggerCore === "code" && !/[0-9A-Z@._\-!#$%&*+]/.test(value)) continue;
    spans.push({
      start: m.index + m[0].length - value.length,
      end: m.index + m[0].length,
      value
    });
  }
  return spans.sort((a, b) => a.start - b.start);
}

function phonemesForPlainText(text, g2p, englishG2P) {
  let out = "";
  let last = 0;
  const re = new RegExp(ENGLISH_SPAN_RE.source, ENGLISH_SPAN_RE.flags);
  // Use the Thai-transliteration lexicon only when the whole input is one
  // measured standalone word. In full sentences English G2P tested better.
  const wholeKey = text.trim().toLowerCase().replace(/\s+/g, " ");
  const standaloneLoanword = Object.prototype.hasOwnProperty.call(ENGLISH_THAI_LEXICON, wholeKey);
  const singleLatinLetter = /^[A-Za-z]$/.test(text.trim());
  for (const m of text.matchAll(re)) {
    const before = text.slice(last, m.index);
    if (before.trim()) out += " " + g2p.convert(before);
    const spoken = singleLatinLetter
      ? g2p.convert(text.trim())
      : standaloneLoanword
        ? g2p.convert(ENGLISH_THAI_LEXICON[wholeKey])
        : englishG2P(m[0]);
    if (spoken.trim()) out += " " + spoken;
    last = m.index + m[0].length;
  }
  const after = text.slice(last);
  if (after.trim()) out += " " + g2p.convert(after);
  return out.replace(/\s+/g, " ").trim();
}

async function idsForTypedText(text, allowNames = true) {
  const preset = presetForText(text);
  if (preset && promptText(preset, selectedVoice) === text) return promptIds(preset, selectedVoice);
  await ensureVocab();
  await ensureG2P();
  const speechText = normalizeForSpeech(text);
  if (/[A-Za-z]/.test(speechText)) await ensureEnglishG2P();
  if (!allowNames) return idsFromDictionary(speechText);
  await ensureOovFallback(speechText);
  if (cleanG2P.isStandaloneName(speechText)) {
    const ph = cleanG2P.convertStandaloneName(speechText);
    const ids = [0];
    for (const ch of ph) if (Object.prototype.hasOwnProperty.call(vocab, ch)) ids.push(vocab[ch]);
    ids.push(0);
    if (ids.length > 2) return ids;
  }
  return idsForSpeechText(speechText);
}

// Dictionary reading only, even when an earlier text has loaded the name parser.
function idsFromDictionary(speechText) {
  const fallback = cleanG2P.oovFallback;
  cleanG2P.setOovFallback(null);
  try { return idsForSpeechText(speechText); } finally { cleanG2P.setOovFallback(fallback); }
}

function idsForSpeechText(speechText) {
  let phonemes = "";
  let last = 0;
  for (const span of collectCodeSpans(speechText)) {
    if (span.start > last) {
      phonemes += " " + phonemesForPlainText(speechText.slice(last, span.start), cleanG2P, englishG2P);
    }
    const spoken = Array.from(span.value).filter((ch) => /[A-Za-z0-9]/.test(ch)).join(" ");
    if (spoken) phonemes += " " + cleanG2P.convert(spoken);
    last = span.end;
  }
  if (last < speechText.length) {
    phonemes += " " + phonemesForPlainText(speechText.slice(last), cleanG2P, englishG2P);
  }
  phonemes = phonemes.replace(/\s+/g, " ").trim();
  const ids = [0];
  for (const ch of phonemes) if (Object.prototype.hasOwnProperty.call(vocab, ch)) ids.push(vocab[ch]);
  ids.push(0);
  if (ids.length <= 2) throw new Error("ไม่พบข้อความที่อ่านออกเสียงได้ — ลองพิมพ์ข้อความไทยหรืออังกฤษ");
  return ids;
}

// Phrase breaks are rules, not model weights: long text is split into phrases,
// each phrase is synthesised on its own, and the parts are joined with a short gap.
function ensurePhraseSplitter() {
  if (phraseSplitter) return Promise.resolve(phraseSplitter);
  if (!phraseSplitterPromise) {
    phraseSplitterPromise = (async () => {
      const g2p = await ensureG2P();
      const mod = await import(new URL("phrase-split.js?v=20261229-2", document.baseURI).href);
      const syllables = (s) => Math.max(1, (g2p.convert(s).match(/[↑↓→↗↘]/g) || []).length + (s.match(/[A-Za-z]{3,}/g) || []).length);
      phraseSplitter = {
        split: (text) => mod.splitPhrases(text, { tokenize: (s) => g2p.tokenizer.tokenize(s), syllables }),
        createJoiner: mod.createJoiner,
        concatSamples: mod.concatSamples
      };
      return phraseSplitter;
    })().catch((err) => { phraseSplitterPromise = null; throw err; });
  }
  return phraseSplitterPromise;
}

async function phraseIdsForTypedText(text) {
  const splitter = await ensurePhraseSplitter();
  // Normalise first: phone numbers and postcodes are recognised from the words around them.
  // A line break always starts a new phrase.
  const phrases = text.split(/\n+/).filter((line) => line.trim()).flatMap((line) => splitter.split(normalizeForSpeech(line)));
  if (phrases.length < 2) return [await idsForTypedText(text)];
  // A short phrase without spaces looks like a proper name to the G2P. Decide from the
  // whole text, so that a phrase is read the same way as before it was split.
  const out = [];
  if (cleanG2P.needsOovFallback(phrases.join(" "))) {
    await ensureOovFallback(phrases.join(" "));
    for (const phrase of phrases) out.push(await idsForTypedText(phrase));
    return out;
  }
  for (const phrase of phrases) out.push(await idsForTypedText(phrase, false));
  return out;
}

/* ── ONNX stateful streaming + WAV output ───────────────────────────── */
function initStates() {
  const out = {};
  for (const [name, dims, type] of STATE_SPECS) {
    const n = dims.reduce((a, b) => a * b, 1);
    const data = type === "int64" ? new BigInt64Array(n) : new Float32Array(n);
    out[name] = new ortLib.Tensor(type, data, dims);
  }
  return out;
}

function encodeWav(samples, sampleRate = 24000) {
  const bytesPerSample = 2;
  const dataBytes = samples.length * bytesPerSample;
  const buffer = new ArrayBuffer(44 + dataBytes);
  const view = new DataView(buffer);
  const writeString = (offset, text) => {
    for (let i = 0; i < text.length; i++) view.setUint8(offset + i, text.charCodeAt(i));
  };
  writeString(0, "RIFF");
  view.setUint32(4, 36 + dataBytes, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * bytesPerSample, true);
  view.setUint16(32, bytesPerSample, true);
  view.setUint16(34, 16, true);
  writeString(36, "data");
  view.setUint32(40, dataBytes, true);
  let offset = 44;
  for (let i = 0; i < samples.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }
  return new Blob([buffer], { type: "audio/wav" });
}

async function synthesizeIds(ids, voiceVec) {
  const states = initStates();
  let pos = 0;
  let chunk = 36;
  const chunks = [];
  let totalSamples = 0;
  while (pos < ids.length) {
    const commit = Math.min(chunk, ids.length - pos);
    const windowIds = ids.slice(pos, Math.min(ids.length, pos + commit + 8));
    const feeds = {
      phoneme_chunk: new ortLib.Tensor("int64", BigInt64Array.from(windowIds, (x) => BigInt(x)), [1, windowIds.length]),
      voice_vec: voiceVec,
      commit_len: new ortLib.Tensor("int64", BigInt64Array.from([BigInt(commit)]), [1])
    };
    for (const name of Object.keys(states)) feeds[name] = states[name];
    const out = await session.run(feeds);
    const audioTensor = out.audio_chunk;
    if (!audioTensor) throw new Error("ONNX ไม่ได้คืน audio_chunk");
    const samples = new Float32Array(audioTensor.data);
    chunks.push(samples);
    totalSamples += samples.length;
    for (const [name] of STATE_SPECS) {
      const next = out[`new_${name}`];
      if (next) states[name] = next;
    }
    pos += commit;
    chunk += 8;
  }
  const merged = new Float32Array(totalSamples);
  let offset = 0;
  for (const part of chunks) { merged.set(part, offset); offset += part.length; }
  return merged;
}

/* ── Play while generating ──────────────────────────────────────────── */
// Finished phrases are queued on the Web Audio clock. The <audio> element takes over for
// replay once the whole WAV exists. Pausing suspends the clock, so nothing is skipped.
const stream = { active: false, done: false, paused: false, nodes: [], segments: [], nextAt: 0, seconds: 0, timer: null };

function streamPosition() {
  const now = audioCtx.currentTime;
  let pos = 0;
  for (const seg of stream.segments) if (seg.at <= now) pos = seg.offset + Math.min(seg.length, now - seg.at);
  return pos;
}

function streamStart() {
  streamStop();
  if (!setupAudioGraph()) return false;
  if (ui.audio) ui.audio.pause();
  if (useAudio) useAudio.pause();
  setActiveUseButton(null);
  Object.assign(stream, { active: true, done: false, paused: false, nodes: [], segments: [], nextAt: 0, seconds: 0 });
  audioCtx.resume().catch(() => {});
  setWaveReady(true);
  setPlayIcon(true);
  startWave();
  stream.timer = window.setInterval(() => {
    if (ui.waveCurrent) ui.waveCurrent.textContent = formatTime(streamPosition());
    // The browser may block sound until the next click: show "play" instead of pretending.
    setPlayIcon(audioCtx.state === "running" && !stream.paused);
    if (stream.done && audioCtx.currentTime >= stream.nextAt) streamStop();
  }, 150);
  return true;
}

function streamPush(samples) {
  if (!stream.active || !samples.length) return;
  const buffer = audioCtx.createBuffer(1, samples.length, 24000);
  buffer.copyToChannel(samples, 0);
  const node = audioCtx.createBufferSource();
  node.buffer = buffer;
  node.connect(analyser);
  const at = Math.max(stream.nextAt, audioCtx.currentTime + 0.03);
  node.start(at);
  stream.nodes.push(node);
  stream.segments.push({ at, offset: stream.seconds, length: buffer.duration });
  stream.nextAt = at + buffer.duration;
  stream.seconds += buffer.duration;
  if (ui.waveDuration) ui.waveDuration.textContent = formatTime(stream.seconds);
}

function streamStop() {
  if (!stream.active) return;
  stream.active = false;
  window.clearInterval(stream.timer);
  for (const node of stream.nodes) { try { node.stop(); } catch (err) { /* already ended */ } node.disconnect(); }
  stream.nodes = [];
  setPlayIcon(false);
  stopWaveAnim();
  if (ui.waveCurrent) ui.waveCurrent.textContent = "0:00";
}

function streamPause() {
  if (!stream.active || stream.paused) return;
  stream.paused = true;
  audioCtx.suspend();
  setPlayIcon(false);
  stopWaveAnim();
}

function streamToggle() {
  if (!stream.paused && audioCtx.state === "running") { streamPause(); return; }
  stream.paused = false;
  if (useAudio) useAudio.pause();
  setActiveUseButton(null);
  audioCtx.resume().catch(() => {});
  setPlayIcon(true);
  startWave();
}

async function generateSelected() {
  if (!ui.input) return;
  const rawText = ui.input.value.trim();
  if (!rawText) {
    setStatus(`พิมพ์ข้อความไทยก่อน (ไม่เกิน ${MAX_CHARS_LABEL} ตัวอักษร) หรือเลือกตัวอย่าง`);
    return;
  }
  if (Array.from(rawText).length > MAX_CHARS) {
    setStatus(`กรุณาย่อข้อความให้ไม่เกิน ${MAX_CHARS_LABEL} ตัวอักษร`);
    return;
  }
  // Must happen inside the click, before any await, or browsers keep the sound blocked.
  if (setupAudioGraph() && audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
  const run = ++generationRun;  // a newer run, or clearOutput(), cancels this one
  const cancelled = () => run !== generationRun;
  while (generating) await new Promise((resolve) => setTimeout(resolve, 10));
  if (cancelled()) return;
  generating = true;
  ui.generate.disabled = true;
  const originalLabel = ui.generate.innerHTML;
  ui.generate.textContent = "กำลังสร้างเสียงในแท็บนี้…";
  try {
    setStatus("กำลังโหลดโมเดล (ถ้ายังไม่ได้โหลด)…");
    await ensureLoaded();
    if (cancelled()) return;
    setStatus("กำลังเตรียมข้อความบนเครื่องนี้…");
    if (ui.text) ui.text.textContent = rawText;
    const t0 = performance.now();
    let phraseIds;
    try {
      phraseIds = await phraseIdsForTypedText(rawText);
    } catch (err) {
      if (!cancelled()) setStatus(`เตรียมข้อความไม่สำเร็จ: ${err.message}`);
      return;
    }
    if (cancelled()) return;
    clearOutput(false);  // the previous result is replaced from here on
    lastGeneratedText = ui.input.value;
    const total = phraseIds.length;
    const voiceVec = new ortLib.Tensor("float32", voiceData[selectedVoice], [1, 224]);
    const { createJoiner, concatSamples } = await ensurePhraseSplitter();
    if (cancelled()) return;
    const joiner = createJoiner(24000);
    const parts = [];
    let wallMs = 0;
    let startMs = null;
    const streaming = streamStart();
    for (let i = 0; i < total; i++) {
      const t = performance.now();
      const samples = joiner.push(await synthesizeIds(phraseIds[i], voiceVec), i === total - 1);
      wallMs += performance.now() - t;
      if (cancelled()) return;
      parts.push(samples);
      if (streaming) streamPush(samples);
      if (startMs === null) {
        startMs = performance.now() - t0;
        if (total > 1) setStatus("เล่นวรรคแรกแล้ว — กำลังสร้างส่วนที่เหลือต่อ ปุ่มดาวน์โหลดจะเปิดเมื่อครบ");
      }
      if (total > 1) {
        ui.generate.textContent = `กำลังสร้าง ${i + 1}/${total} วรรค…`;
        await new Promise((resolve) => setTimeout(resolve, 0));  // keep the page responsive
        if (cancelled()) return;
      }
    }
    stream.done = true;
    const merged = concatSamples(parts);
    lastUrl = URL.createObjectURL(encodeWav(merged, 24000));
    lastDownloadName = `capy-nano-tts-${voiceMeta(selectedVoice).name}.wav`;
    setDownloadReady(true);
    ui.audio.src = lastUrl;
    setWaveReady(true);
    ui.audio.load();
    if (!streaming) ui.audio.play().catch(() => {});
    const audioSec = merged.length / 24000;
    const rtf = audioSec / (wallMs / 1000);
    ui.time.textContent = wallMs.toFixed(0);
    ui.audioSec.textContent = audioSec.toFixed(2);
    ui.rtf.textContent = `${rtf.toFixed(0)}×`;
    setStatus(`สร้างครบแล้ว ดาวน์โหลดได้ — เสียงยาว ${audioSec.toFixed(2)} วินาที ใช้เวลาสร้าง ${wallMs.toFixed(0)} ms (${rtf.toFixed(0)}× เรียลไทม์, เริ่มเล่นหลัง ${startMs.toFixed(0)} ms)`);
  } catch (err) {
    if (!cancelled()) {
      clearOutput();  // no half-finished audio and no download
      setStatus(`เกิดข้อผิดพลาด: ${err.message}`);
    }
    console.error(err);
  } finally {
    generating = false;
    ui.generate.disabled = false;
    ui.generate.innerHTML = originalLabel;
  }
}

if (ui.generate && ui.input) {
  ui.generate.addEventListener("click", generateSelected);
  ui.input.addEventListener("input", handleInput);
  ui.chips.forEach((btn) => btn.addEventListener("click", async () => {
    const key = btn.dataset.livePrompt;
    if (!prompts[key]) {
      setStatus("กำลังโหลดตัวอย่าง…");
      try {
        // A stale/partial preset map may be present; force a fresh fetch for this key.
        await refreshPromptData();
      } catch (err) {
        setStatus(`โหลดรายการตัวอย่างไม่สำเร็จ: ${err.message}`);
        return;
      }
    }
    selectPreset(key);
  }));
  ui.voiceChips.forEach((btn) => btn.addEventListener("click", () => selectVoice(Number(btn.dataset.liveVoice))));
  updateVoiceChips();
  updateCharCount();
  ensurePromptData().catch((err) => setStatus(`โหลดรายการตัวอย่างไม่สำเร็จ: ${err.message}`));
}

initWaveBars();
setPlayIcon(false);
setWaveReady(false);
setDownloadReady(false);
initUseCaseAudio();

if (ui.download) {
  ui.download.addEventListener("click", () => {
    if (!lastUrl) return;
    const link = document.createElement("a");
    link.href = lastUrl;
    link.download = lastDownloadName;
    link.rel = "noopener";
    document.body.appendChild(link);
    link.click();
    link.remove();
  });
}

if (ui.wavePlay && ui.audio) {
  ui.wavePlay.addEventListener("click", async () => {
    if (stream.active) { streamToggle(); return; }
    if (!ui.audio.src) return;
    if (ui.audio.paused) {
      try { await ui.audio.play(); } catch (err) { setStatus(`เล่นเสียงไม่สำเร็จ: ${err.message}`); }
    } else {
      ui.audio.pause();
    }
  });
  ui.audio.addEventListener("play", () => { if (useAudio) useAudio.pause(); setActiveUseButton(null); setPlayIcon(true); startWave(); });
  ui.audio.addEventListener("pause", () => { if (stream.active) return; setPlayIcon(false); stopWaveAnim(); });
  ui.audio.addEventListener("ended", () => { setPlayIcon(false); stopWaveAnim(); if (ui.waveCurrent) ui.waveCurrent.textContent = "0:00"; });
  ui.audio.addEventListener("loadedmetadata", () => { if (ui.waveDuration) ui.waveDuration.textContent = formatTime(ui.audio.duration); });
  ui.audio.addEventListener("timeupdate", () => { if (ui.waveCurrent && !stream.active) ui.waveCurrent.textContent = formatTime(ui.audio.currentTime); });
}

/* One player at a time. */
document.querySelectorAll("audio").forEach((audio) => {
  audio.addEventListener("play", () => {
    document.querySelectorAll("audio").forEach((other) => { if (other !== audio) other.pause(); });
  });
});

/* Copy-to-clipboard (citation block). */
document.querySelectorAll("[data-copy]").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const el = document.getElementById(btn.dataset.copy);
    if (!el) return;
    const text = el.innerText;
    const old = btn.textContent;
    let ok = false;
    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch (err) {
      const area = document.createElement("textarea");
      area.value = text;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      area.remove();
    }
    btn.textContent = ok ? "Copied" : "Select & copy";
    window.setTimeout(() => { btn.textContent = old; }, 1600);
  });
});

/* Gentle reveal on scroll; content is visible if JS/IO is unavailable. */
const revealEls = document.querySelectorAll(".reveal");
if ("IntersectionObserver" in window && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const io = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("is-visible");
        io.unobserve(entry.target);
      }
    });
  }, { threshold: 0.08, rootMargin: "0px 0px -30px 0px" });
  revealEls.forEach((el) => io.observe(el));
} else {
  revealEls.forEach((el) => el.classList.add("is-visible"));
}

/* Cache static assets for fast repeat visits (first install still downloads once). */
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js", { scope: "./" }).catch((err) => {
      console.warn("Service worker registration failed:", err);
    });
  });
}
