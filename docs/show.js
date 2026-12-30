"use strict";
/* Capy Nano TTS: hero, old/new listening stage, error dots and speed race. Shares pages with app-v03.js (global useAudio, ui, streamPause). */
(() => {
  const $ = (q, r = document) => r.querySelector(q), $$ = (q, r = document) => [...r.querySelectorAll(q)];
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  // What the speech recogniser wrote down for each clip: [text, heard correctly]
  const CLIPS = {
    mix: { text: "วันนี้ร้านเรามี happy hour ตั้งแต่บ่ายสามถึงห้าโมงเย็นนะคะ", v022: [["วันนี้ร้านเรามี", 1], ["แหบแล้ว", 0], ["ตั้งแต่บ่ายสามถึงห้าโมงเย็นนะคะ", 1]], v03: [["วันนี้ร้านเรามี ", 1], ["happy hour", 2], [" ตั้งแต่บ่ายสามถึงห้าโมงเย็นนะคะ", 1]] },
    th: { text: "เราควรแยกขยะก่อนทิ้งเพื่อให้นำกลับมาใช้ใหม่ได้ง่ายขึ้น", v022: [["เราควรแยก", 1], ["เคลียร์", 0], ["ก่อนทิ้งเพื่อให้นำกลับมาใช้ใหม่ได้ง่ายขึ้น", 1]], v03: [["เราควรแยก", 1], ["ขยะ", 2], ["ก่อนทิ้งเพื่อให้นำกลับมาใช้ใหม่ได้ง่ายขึ้น", 1]] },
    en: { text: "The boy was there when the sun rose.", v022: [["To bowl with the venison", 0], [" rose", 1]], v03: [["The boy was there when the sun rose.", 2]] },
  };
  const url = (v, k) => `audio/compare/${v}_${k}.mp3?v=0.3.0`;

  /* One player for this file's sounds */
  let ctx, node, analyser, now = null, token = 0; const cache = {};
  const context = () => (ctx ||= new (window.AudioContext || window.webkitAudioContext)());
  const load = (u) => (cache[u] ||= fetch(u).then((r) => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then((b) => context().decodeAudioData(b)).catch((e) => { delete cache[u]; throw e; }));
  function stop() { token++; if (node) { node.onended = null; try { node.stop(); } catch {} node = null; } if (now) { const n = now; now = null; n.done?.(false); } }
  function hushOthers() { if (typeof useAudio !== "undefined" && useAudio) { useAudio.pause(); setActiveUseButton(null); } if (typeof ui !== "undefined" && ui.audio) ui.audio.pause(); if (typeof streamPause === "function") streamPause(); }
  async function play(u, { tick, done }) {
    stop(); hushOthers(); const mine = token; let buffer; await context().resume();
    try { buffer = await load(u); } catch { if (mine === token) done?.(false); return; }
    if (mine !== token) return;
    analyser ||= Object.assign(ctx.createAnalyser(), { fftSize: 256, smoothingTimeConstant: .7 }); node = ctx.createBufferSource(); node.buffer = buffer; node.connect(analyser); analyser.connect(ctx.destination);
    const t0 = ctx.currentTime, me = (now = { done }); node.onended = () => { if (now !== me) return; now = node = null; tick?.(1); done?.(true); }; node.start();
    const loop = () => { if (now !== me) return; tick?.(Math.min(1, (ctx.currentTime - t0) / buffer.duration)); requestAnimationFrame(loop); }; loop();
  }
  document.addEventListener("click", (e) => { if (now && e.target.closest(".use-listen, #live-generate, #wave-play-btn")) stop(); }, true);

  /* Canvas helper: crisp size, returns context in CSS pixels */
  const surface = (c) => { const d = Math.min(2, devicePixelRatio || 1), w = c.clientWidth, h = c.clientHeight; if (c.width !== Math.round(w * d) || c.height !== Math.round(h * d)) { c.width = Math.round(w * d); c.height = Math.round(h * d); } const g = c.getContext("2d"); g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h); return [g, w, h]; };

  /* Hero */
  const heroCanvas = $("#hero-wave"), heroBtn = $("#hero-play"), say = $("#hero-say"), bins = new Uint8Array(128); let heroOn = false, level = 0;
  function heroFrame(t = 0) {
    const [g, w, h] = surface(heroCanvas), cx = w * .47, cy = h * .47, R = Math.min(w, h) * .43; let sum = 0;
    if (heroOn && analyser) { analyser.getByteFrequencyData(bins); for (let i = 2; i < 40; i++) sum += bins[i]; } level += ((sum / 38 / 255) - level) * .3;
    for (let i = 0; i < 96; i++) { const a = i / 96 * Math.PI * 2 - Math.PI / 2, m = i < 48 ? i : 95 - i, v = heroOn ? bins[2 + m] / 255 : .08 + .05 * Math.sin(t / 700 + m * .5), len = 5 + v * R * .42; g.strokeStyle = i % 3 ? "#ff6b35" : "#ffcf40"; g.globalAlpha = .45 + v * .55; g.lineWidth = 3; g.lineCap = "round"; g.beginPath(); g.moveTo(cx + Math.cos(a) * R, cy + Math.sin(a) * R); g.lineTo(cx + Math.cos(a) * (R + len), cy + Math.sin(a) * (R + len)); g.stroke(); }
    heroCanvas.parentElement.style.setProperty("--beat", (1 + level * .06).toFixed(3));
    if (!calm || heroOn) requestAnimationFrame(heroFrame);
  }
  if (heroCanvas) {
    let seen = 0; const label = $(".hero3-label"), icon = $(".hero3-icon"), order = ["mix", "th", "en"];
    const state = (on) => { heroOn = on; heroBtn.setAttribute("aria-pressed", on); icon.textContent = on ? "■" : "▶"; label.textContent = on ? "หยุด" : seen ? "ฟังประโยคต่อไป" : "ฟัง Capy พูด"; };
    heroBtn.addEventListener("click", () => { if (heroOn) return stop(); const k = order[seen % 3]; play(url("v03", k), { done: () => { state(false); if (calm) heroFrame(); } }); seen++; say.textContent = `“${CLIPS[k].text}”`; state(true); if (calm) requestAnimationFrame(heroFrame); });
    requestAnimationFrame(heroFrame);
  }

  /* Old/new stage */
  let tab = "mix", peaks = {}; const at = { v022: 0, v03: 0 };
  const peaksOf = (b) => { const d = b.getChannelData(0), n = 90, s = Math.floor(d.length / n); return Array.from({ length: n }, (_, i) => { let m = 0; for (let j = i * s; j < (i + 1) * s; j += 4) m = Math.max(m, Math.abs(d[j])); return m; }); };
  function wave(v) {
    const c = $(`[data-wave="${v}"]`), [g, w, h] = surface(c), p = peaks[v], css = getComputedStyle(c), n = 90, step = w / n, top = p ? Math.max(...p) : 1;
    for (let i = 0; i < n; i++) { const y = Math.max(3, (p ? p[i] / top : .06) * h); g.fillStyle = i / n < at[v] ? css.getPropertyValue("--on") : css.getPropertyValue("--off"); g.beginPath(); g.roundRect(i * step, (h - y) / 2, Math.max(1.5, step - 2.5), y, 2); g.fill(); }
  }
  function heard(v, part) {
    const seg = CLIPS[tab][v], total = seg.reduce((n, s) => n + s[0].length, 0); let left = Math.ceil(part * total); const q = $(`[data-heard="${v}"]`); q.replaceChildren();
    for (const [text, ok] of seg) { const s = document.createElement(ok === 0 ? "mark" : ok === 2 ? "b" : "span"); s.textContent = text.slice(0, Math.max(0, left)); left -= text.length; q.append(s); if (left <= 0) break; }
    if (!part) q.textContent = "กดเล่นเพื่อดู";
  }
  const button = (v, on) => { const b = $(`[data-ab="${v}"]`); b.firstElementChild.textContent = on ? "■" : "▶"; b.closest(".ab-lane").classList.toggle("is-playing", on); };
  const playLane = (v) => new Promise((end) => { button(v, true); play(url(v, tab), { tick: (p) => { at[v] = p; wave(v); heard(v, p); }, done: (whole) => { button(v, false); if (!whole) { at[v] = 0; wave(v); heard(v, 1); } end(whole); } }); });
  function setTab(k) {
    stop(); tab = k; $$("[data-tab]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.tab === k)); $("#ab-target").textContent = CLIPS[k].text; peaks = {};
    for (const v of ["v022", "v03"]) { at[v] = 0; heard(v, 0); wave(v); }
  }
  const drawPeaks = () => { for (const v of ["v022", "v03"]) { const k = tab; load(url(v, k)).then((b) => { if (k === tab) { peaks[v] = peaksOf(b); wave(v); } }).catch(() => {}); } };
  if ($("#ab")) {
    setTab("mix"); $$("[data-tab]").forEach((b) => b.addEventListener("click", () => { setTab(b.dataset.tab); drawPeaks(); }));
    $$("[data-ab]").forEach((b) => b.addEventListener("click", () => { const on = b.closest(".ab-lane").classList.contains("is-playing"); stop(); if (!on) playLane(b.dataset.ab); }));
    $("#ab-both").addEventListener("click", async () => { stop(); for (const v of ["v022", "v03"]) { at[v] = 0; wave(v); heard(v, 0); } if (await playLane("v022")) { await new Promise((r) => setTimeout(r, 450)); if (!now) playLane("v03"); } });
    new ResizeObserver(() => { wave("v022"); wave("v03"); }).observe($("#ab"));
  }

  /* When scrolled into view, once */
  const once = (el, f, threshold = .35) => { if (!el) return; if (!("IntersectionObserver" in window)) return f(); const io = new IntersectionObserver((e) => { if (e.some((x) => x.isIntersecting)) { io.disconnect(); f(); } }, { threshold }); io.observe(el); };
  once($("#ab"), drawPeaks, .1);

  /* 100 dots per version; the wrong ones are red */
  $$(".dots-card").forEach((card) => {
    for (const [v, name] of [["old", "v0.2.2"], ["new", "v0.3"]]) {
      const wrong = Math.round(+card.dataset[v]), box = document.createElement("div"); box.className = `dots dots-${v}`; box.innerHTML = `<p><span>${name}</span><strong>ผิด ${card.dataset[v]}</strong></p><div role="img" aria-label="${name} ผิด ${card.dataset[v]} จาก 100"></div>`;
      const order = [...Array(100).keys()].map((i) => (i * 37 + 11) % 100).slice(0, wrong); for (let i = 0; i < 100; i++) { const d = document.createElement("i"); if (order.includes(i)) { d.className = "bad"; d.style.transitionDelay = `${order.indexOf(i) * 45}ms`; } box.lastElementChild.append(d); } card.append(box);
    }
  });
  once($("#dots"), () => $("#dots").classList.add("is-on"));

  /* Race: 30 s of speech, shown in real time at each model's measured speed */
  const go = $("#race-go"), lanes = $$(".race-lane"); let racing = 0;
  go?.addEventListener("click", () => {
    const run = ++racing, t0 = performance.now(); go.textContent = "ปล่อยตัวอีกครั้ง"; lanes.forEach((l) => l.classList.remove("is-done"));
    const step = () => { if (run !== racing) return; const t = (performance.now() - t0) / 1000; let busy = false; for (const l of lanes) { const need = 30 / l.dataset.speed, p = Math.min(1, t / need); $("i", l).style.width = `${p * 100}%`; $("output", l).textContent = `${Math.min(t, need).toFixed(p < 1 ? 1 : 2)} วินาที`; if (p === 1) l.classList.add("is-done"); else busy = true; } if (busy) requestAnimationFrame(step); }; step();
  });
})();
