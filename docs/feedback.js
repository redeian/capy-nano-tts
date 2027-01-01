/* Visitor feedback on the live demo: tap the words that sound wrong, say what to improve. Nothing is sent until the visitor presses send.
   The typed sentence goes along only when the visitor ticks the box. ?test in the address sends nothing. */
(() => {
  const ENDPOINT = new URLSearchParams(location.search).has("test") ? "" : "https://script.google.com/macros/s/AKfycbxaW1wKRdiWf2WKM1mtRujNY58f1rwV8CB0upaBm8uspo4hvaMF76UlPniWYRwUyuSx/exec";
  const $ = (id) => document.getElementById(id);
  const box = $("feedback"), form = $("fb-form"), wordsBox = $("fb-words"), wordsPart = $("fb-words-part"), note = $("fb-note"), whole = $("fb-whole"), wholePart = $("fb-whole-part"), send = $("fb-send"), status = $("fb-status");
  if (!form) return;
  let sentence = "", voice = "", session = "", sending = false;

  function split(text) {
    if (window.Intl && Intl.Segmenter) return [...new Intl.Segmenter("th", { granularity: "word" }).segment(text)].filter((s) => s.isWordLike).map((s) => s.segment);
    return text.split(/\s+/).filter(Boolean);
  }
  const chip = (text) => { const b = document.createElement("button"); b.type = "button"; b.className = "fb-chip"; b.textContent = text; b.setAttribute("aria-pressed", "false"); return b; };
  const picked = (root) => [...root.querySelectorAll('[aria-pressed="true"]')].map((b) => b.textContent);
  const clearPicked = (root) => root.querySelectorAll('[aria-pressed="true"]').forEach((b) => b.setAttribute("aria-pressed", "false"));
  const changed = () => { session = ""; send.disabled = sending || !(picked(wordsBox).length || note.value.trim()); };

  function show(text, voiceName) {
    if (text === sentence && voiceName === voice) return;
    sentence = text; voice = voiceName;
    wordsBox.replaceChildren(...split(text).map(chip));
    wordsPart.hidden = wholePart.hidden = !wordsBox.children.length;
    whole.checked = false; status.textContent = ""; changed();
  }
  document.addEventListener("capy:sound", (e) => show(e.detail.text, e.detail.voice));

  box.addEventListener("click", (e) => {
    const b = e.target.closest(".fb-chip"); if (!b || sending) return;
    b.setAttribute("aria-pressed", String(b.getAttribute("aria-pressed") !== "true")); status.textContent = ""; changed();
  });
  note.addEventListener("input", () => { status.textContent = ""; changed(); });
  whole.addEventListener("change", changed);

  form.addEventListener("submit", async (e) => {
    e.preventDefault(); if (send.disabled) return;
    session = session || (window.crypto && crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2));   // the same id on a second try, so doubles can be removed
    const record = { version: "feedback-1", session, repeat: 0, model: "0.3.0", voice, words: picked(wordsBox).slice(0, 60), problems: picked($("fb-problems")), note: note.value.trim().slice(0, 500), sentence: whole.checked ? sentence : "", screen: innerWidth < 700 ? "small" : "large",
      trials: Array(9).fill(0) };   // the collector that is deployed now only accepts records with nine trials; version tells them apart
    sending = true; send.disabled = true; status.textContent = "กำลังส่ง…";
    let ok = !ENDPOINT;
    for (let k = 0; k < 3 && !ok; k++) {
      if (k) await new Promise((f) => setTimeout(f, 1500));
      try { const r = await fetch(ENDPOINT, { method: "POST", headers: { "Content-Type": "text/plain" }, body: JSON.stringify(record) }); ok = r.ok && (await r.text()) === "ok"; } catch (err) { /* try again */ }
    }
    sending = false;
    if (!ok) { send.disabled = false; status.textContent = "ส่งไม่สำเร็จ ข้อความของคุณยังอยู่ กดส่งอีกครั้งได้เลย"; return; }
    clearPicked(box); note.value = ""; whole.checked = false; changed();
    status.textContent = ENDPOINT ? "ได้รับแล้ว ขอบคุณที่ช่วยทำให้ Capy พูดดีขึ้นครับ" : "โหมดทดลอง ไม่ได้ส่งข้อมูล";
  });
})();
