/* Capy Nano TTS web page. The speech engine runs in capy/worker.js. */
document.documentElement.classList.add("js");

const PROMPTS_URL = "prompts.json";
const ENGINE_URL = "capy/worker.js?v=0.3.0";
const SAMPLE_RATE = 24000;
const MAX_CHARS = 2000;
const MAX_CHARS_LABEL = MAX_CHARS.toLocaleString("en-US");
const AUDIO_CACHE_VERSION = "0.3.0";
const VOICE_META = [
  { id: 0, name: "female", label: "หญิง", gender: "female" },
  { id: 1, name: "male", label: "ชาย", gender: "male" }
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
let selectedVoice = 1; // website default: male
let lastGeneratedText = "";
let engine = null;
let engineReady = null;
let job = null;
let generating = false;
let generationRun = 0;
let lastUrl = null;
let lastDownloadName = "capy-nano-tts.wav";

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
  ui.download.lastChild.textContent = testDone() ? " ดาวน์โหลดเสียง WAV" : " ช่วยฟัง 3 นาที แล้วดาวน์โหลด WAV";
  ui.download.title = ready
    ? `ดาวน์โหลด ${lastDownloadName}`
    : "สร้างเสียงก่อนเพื่อดาวน์โหลด";
}

/* Test phase: the WAV opens after the listening test (listen/), which leaves this mark in the same browser. */
function testDone() {
  try { return !!(localStorage.getItem("capy-listen-done") || localStorage.getItem("capy-listen")); }
  catch (err) { return true; }  // no storage: the mark could never arrive, so do not lock anyone out
}
let waitingForTest = false;
function checkTest() {
  if (!waitingForTest || !testDone()) return;
  waitingForTest = false;
  setDownloadReady(!!lastUrl);
  if (lastUrl) setStatus("ขอบคุณที่ช่วยฟังครับ ดาวน์โหลดเสียงของคุณได้แล้ว");
}
window.addEventListener("storage", checkTest);
window.addEventListener("focus", checkTest);
document.addEventListener("visibilitychange", checkTest);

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
      const src = btn.dataset.src ? `${btn.dataset.src}?v=${AUDIO_CACHE_VERSION}` : `audio/voices/voice${btn.dataset.useVoice}_${btn.dataset.useKey}.mp3?v=${AUDIO_CACHE_VERSION}`;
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
  return `เสียง${v.label}`;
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
  setStatus(modelReady() ? "เปลี่ยนเสียงแล้ว — กด “สร้างเสียง” เพื่อฟังเสียงนี้" : "ยังไม่ได้โหลดโมเดล — กด “สร้างเสียง” ได้เลย ครั้งแรกดาวน์โหลดประมาณ 2 MB");
}

function resetMetrics() {
  if (ui.time) ui.time.textContent = "—";
  if (ui.audioSec) ui.audioSec.textContent = "—";
  if (ui.rtf) ui.rtf.textContent = "—×";
}

function clearOutput(cancelRun = true) {
  if (cancelRun) { generationRun++; job?.cancel(); }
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
  return engineReady === true;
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

/* ── Speech engine in a worker ──────────────────────────────────────── */
function loadEngine() {
  if (engine) return;
  engine = new Worker(ENGINE_URL, { type: "module" });
  engine.onmessage = ({ data }) => {
    if (data.ready) { engineReady = true; if (!generating) setStatus("โมเดลพร้อมแล้ว กด “สร้างเสียง” ได้เลย"); }
    else if (job && data.id === job.id) data.samples ? job.push(data.samples) : data.error ? job.fail(new Error(data.error)) : job.finish(data);
    else if (data.error && !data.id) engineFailed(new Error(data.error));
  };
  engine.onerror = (event) => { event.preventDefault?.(); engineFailed(new Error(event.message || "เบราว์เซอร์นี้เปิดตัวสร้างเสียงไม่ได้")); };
}

function engineFailed(err) {
  engine?.terminate();
  engine = null;
  engineReady = null;
  if (job) job.fail(err); else setStatus(`โหลดโมเดลไม่สำเร็จ: ${err.message}`);
}

// Pieces arrive while the rest is still being made.
function synthesize(id, text, voice, onPiece) {
  return new Promise((resolve, reject) => {
    const end = (f) => (value) => { job = null; f(value); };
    job = { id, push: onPiece, finish: end(resolve), fail: end(reject), cancel: () => { engine?.postMessage({ cancel: true }); end(resolve)(null); } };
    loadEngine();
    engine.postMessage({ id, text, voice });
  });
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

/* ── Play while generating ──────────────────────────────────────────── */
// Finished pieces are queued on the Web Audio clock. The <audio> element takes over for
// replay once the whole WAV exists. Pausing suspends the clock, so nothing is skipped.
const stream = { active: false, done: false, paused: false, nodes: [], segments: [], pending: [], waiting: 0, nextAt: 0, seconds: 0, timer: null };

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
  Object.assign(stream, { active: true, done: false, paused: false, nodes: [], segments: [], pending: [], waiting: 0, nextAt: 0, seconds: 0 });
  audioCtx.resume().catch(() => {});
  setWaveReady(true);
  setPlayIcon(true);
  startWave();
  stream.timer = window.setInterval(() => {
    if (ui.waveCurrent) ui.waveCurrent.textContent = formatTime(streamPosition());
    // The browser may block sound until the next click: show "play" instead of pretending.
    setPlayIcon(audioCtx.state === "running" && !stream.paused);
    if (stream.nextAt - audioCtx.currentTime < 0.5) streamFlush();  // slow device: do not hold sound back
    if (stream.done && audioCtx.currentTime >= stream.nextAt) streamStop();
  }, 150);
  return true;
}

// The engine sends about 80 pieces per second of speech. One audio node per piece overloads the
// browser on long texts, so pieces are joined: small ones while the queue is short, then 2 seconds each.
function streamPush(samples) {
  if (!stream.active || !samples.length) return;
  stream.pending.push(samples);
  stream.waiting += samples.length / 24000;
  const ahead = stream.nextAt - audioCtx.currentTime;
  if (stream.waiting >= (ahead < 1 ? 0.1 : 2)) streamFlush();
}

function streamFlush() {
  if (!stream.active || !stream.pending.length) return;
  const buffer = audioCtx.createBuffer(1, stream.pending.reduce((n, a) => n + a.length, 0), 24000);
  let filled = 0;
  for (const a of stream.pending) { buffer.copyToChannel(a, 0, filled); filled += a.length; }
  stream.pending = [];
  stream.waiting = 0;
  const node = audioCtx.createBufferSource();
  node.buffer = buffer;
  node.connect(analyser);
  const at = Math.max(stream.nextAt, audioCtx.currentTime + 0.06);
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
  job?.cancel();
  while (generating) await new Promise((resolve) => setTimeout(resolve, 10));
  if (cancelled()) return;
  generating = true;
  ui.generate.disabled = true;
  const originalLabel = ui.generate.innerHTML;
  ui.generate.textContent = "กำลังสร้างเสียง…";
  try {
    if (!modelReady()) setStatus("กำลังโหลดโมเดล (ครั้งแรกครั้งเดียว)…");
    if (ui.text) ui.text.textContent = rawText;
    clearOutput(false);  // the previous result is replaced from here on
    lastGeneratedText = ui.input.value;
    const parts = [];
    let startMs = 0;
    const t0 = performance.now();
    const streaming = streamStart();
    const result = await synthesize(run, rawText, VOICE_META[selectedVoice].name, (samples) => {
      if (cancelled()) return;
      parts.push(samples);
      if (streaming) streamPush(samples);
      if (!startMs) { startMs = performance.now() - t0; setStatus("เริ่มเล่นแล้ว กำลังสร้างส่วนที่เหลือ"); }
    });
    if (cancelled() || !result) return;
    if (!parts.length) throw new Error("ไม่พบข้อความที่อ่านออกเสียงได้");
    streamFlush();
    stream.done = true;
    const merged = new Float32Array(parts.reduce((n, a) => n + a.length, 0));
    let at = 0;
    for (const a of parts) { merged.set(a, at); at += a.length; }
    lastUrl = URL.createObjectURL(encodeWav(merged, SAMPLE_RATE));
    lastDownloadName = `capy-nano-tts-${voiceMeta(selectedVoice).name}.wav`;
    setDownloadReady(true);
    ui.audio.src = lastUrl;
    setWaveReady(true);
    ui.audio.load();
    if (!streaming) ui.audio.play().catch(() => {});
    const audioSec = merged.length / SAMPLE_RATE;
    const rtf = audioSec / (result.ms / 1000);
    ui.time.textContent = result.ms.toFixed(0);
    ui.audioSec.textContent = audioSec.toFixed(2);
    ui.rtf.textContent = `${rtf.toFixed(0)}×`;
    setStatus(`${testDone() ? "สร้างครบแล้ว ดาวน์โหลดได้" : "สร้างครบแล้ว ช่วยทำแบบทดสอบฟัง 3 นาที แล้วดาวน์โหลดได้เลย"} — เสียงยาว ${audioSec.toFixed(2)} วินาที ใช้เวลาสร้าง ${result.ms.toFixed(0)} ms (เร็วกว่าเวลาจริง ${rtf.toFixed(0)} เท่า)`);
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
  ui.input.addEventListener("focus", loadEngine, { once: true });  // start loading before the first click
}

initWaveBars();
setPlayIcon(false);
setWaveReady(false);
setDownloadReady(false);
initUseCaseAudio();

try {  // back from the test after the browser dropped this page
  const draft = JSON.parse(sessionStorage.getItem("capy-draft"));
  sessionStorage.removeItem("capy-draft");
  if (draft && ui.input) {
    selectVoice(draft.voice);
    ui.input.value = draft.text;
    handleInput();
    setStatus("ข้อความของคุณยังอยู่ กด “สร้างเสียง” อีกครั้งเพื่อดาวน์โหลด");
  }
} catch (err) { /* nothing saved */ }

if (ui.download) {
  ui.download.addEventListener("click", () => {
    if (!lastUrl) return;
    if (!testDone()) {
      waitingForTest = true;
      ui.audio.pause();
      if (stream.active) { streamStop(); setPlayIcon(false); stopWaveAnim(); }
      // a phone may drop this page while the test is open: keep the text
      try { sessionStorage.setItem("capy-draft", JSON.stringify({ text: ui.input.value, voice: selectedVoice })); } catch (err) { /* private mode */ }
      const tab = window.open("listen/?from=download", "capy-listen");
      setStatus(tab ? "แบบทดสอบเปิดในแท็บใหม่ ทำเสร็จแล้วกลับมาหน้านี้ ปุ่มดาวน์โหลดจะเปิดให้เอง อย่าเพิ่งปิดหน้านี้นะครับ"
        : "เบราว์เซอร์ไม่ให้เปิดแท็บใหม่ กรุณาอนุญาตป๊อปอัปแล้วกดอีกครั้ง");
      return;
    }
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
  // A visitor whose browser still holds an older version: reload once when the new files are in place
  if (navigator.serviceWorker.controller) navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (!engine) location.reload();  // the engine starts when someone uses the page: never interrupt that
  }, { once: true });
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js", { scope: "./" }).catch((err) => {
      console.warn("Service worker registration failed:", err);
    });
  });
}
