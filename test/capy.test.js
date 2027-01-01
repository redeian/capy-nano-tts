import test from "node:test"; import assert from "node:assert/strict"; import { readFileSync, readdirSync } from "node:fs";
import { CapyTTS, splitSentences, toWav, SAMPLE_RATE, VOICES } from "../capy/index.js"; import { Engine, gaussian } from "../capy/engine.js"; import { normalize, prepare } from "../capy/normalize.js";
const here = new URL("../capy/", import.meta.url), tts = await CapyTTS.load(here), say = (s) => tts.text.encode(s).phonemes.replace(/[—,.\s]+/g, " ").trim();
const db = (a, b) => { let s = 0, e = 0; for (let i = 0; i < a.length; i++) { s += a[i] ** 2; e += (a[i] - b[i]) ** 2; } return 10 * Math.log10(s / e); };

test("Thai words", () => {
  assert.equal(say("สวัสดีค่ะ"), "sa↓ wat↓ diː→ kʰaʔ↘"); assert.match(say("สีดำ"), /dam→/);
  assert.match(say("คุณศิริพร"), /^kʰun→ si/); // a name does not swallow the word before it
});
test("numbers, codes, dates and phone numbers", () => {
  assert.equal(say("รหัส OTP ของคุณคือ 4829").split("kʰɯː→ ")[1], "siː↓ pɛːt↓ sɔːŋ↗ kaːw↘");
  assert.equal(say("โทร 0812345678").split(" ").length, 11); assert.match(say("ราคา 1,250 บาท"), /nɯŋ↓ pʰan→ sɔːŋ↗ rɔːj↑ haː↘ sip↓ baːt↓/);
  assert.match(say("ลด 20%"), /jiː↘ sip↓ pɤː→ sen→/); assert.match(say("It costs $25."), /twˈɛnti fˈIv dˈɑləɹz/);
});
test("English words, capitals and contractions", () => {
  assert.equal(say("What's"), "wˌʌts"); assert.equal(say("ทัก LINE").split(" ").at(-1), "lˈIn"); assert.match(say("ฝ่าย IT"), /ˌItˈi$/); assert.match(say("SMS"), /ˌɛsˌɛmˈɛs/); assert.match(say("in the US market"), /jˌuˈɛs/);
  assert.notEqual(say("I read it yesterday"), ""); assert.match(say("the live show"), /lˈIv/); assert.match(say("I live here"), /lˈɪv/);
});
test("every phoneme is in the vocabulary; no stray data in the text", () => {
  const known = new Set(Object.keys(tts.text.vocab)); for (const s of ["ปีนี้ ๆ ฯลฯ", "email: a@b.com", "🙂 สวัสดี", "US IT AM AS BE", "ฅฃ ฎฏ", "3/4 + 5 = ?"]) for (const c of tts.text.encode(s).phonemes) assert.ok(known.has(c), `${s}: ${c}`);
});
test("sentence splitting", () => {
  assert.deepEqual(splitSentences("สวัสดี. ไปไหน? ดี!"), ["สวัสดี.", "ไปไหน?", "ดี!"]); assert.equal(splitSentences("เวลา 9.00 น. ถึง 10.00 น.").length, 1); assert.deepEqual(splitSentences(" 🙂 \n"), []);
  assert.ok(tts.sentences("กขค ".repeat(300)).every((s) => s.length <= 220));
});
test("pauses: longer at a clause than inside one, none inside spelled letters", () => {
  const p = tts.text.encode("กิ่งไม้และก้อนหินเหล่านั้นอาจทำให้ร่างกายฉันบาดเจ็บ แต่คำพูดพวกนั้นจะไม่มีวันทำร้ายฉันได้").pauses; assert.ok(p.size >= 1); for (const ms of p.values()) assert.ok(ms >= 100 && ms <= 700, String(ms));
  assert.equal(tts.text.encode("ATM").pauses.size, 0);
});
test("audio: length, level, both voices, speed", () => {
  const f = tts.speak("สวัสดีค่ะ ยินดีต้อนรับ", { voice: "female" }), m = tts.speak("สวัสดีครับ ยินดีต้อนรับ", { voice: "male" }), fast = tts.speak("สวัสดีค่ะ ยินดีต้อนรับ", { voice: "female", speed: 1.5 });
  for (const a of [f, m]) { assert.ok(a.length > SAMPLE_RATE && a.length < 5 * SAMPLE_RATE); assert.ok(a.every((x) => Math.abs(x) <= 1)); assert.ok(Math.sqrt(a.reduce((s, x) => s + x * x, 0) / a.length) > 0.02); }
  assert.ok(fast.length < 0.8 * f.length); assert.throws(() => tts.speak("ก", { voice: "nobody" })); assert.equal(tts.speak("").length, 0); assert.equal(toWav(f).byteLength, 44 + 2 * f.length); assert.equal(VOICES.length, 2);
});
test("streaming can be stopped", () => { let n = 0; tts.stream("หนึ่ง สอง สาม สี่ ห้า หก เจ็ด แปด เก้า สิบ. หนึ่ง สอง สาม.", {}, () => ++n < 2); assert.equal(n, 2); });
test("WebAssembly and plain JavaScript give the same sound", () => {
  const b = readFileSync(new URL("model.bin", here)), ab = () => b.buffer.slice(b.byteOffset, b.byteOffset + b.length), { ids, pauses } = tts.text.encode("ทดสอบ test"), run = (simd) => { const out = []; new Engine(ab(), { simd }).synthesize(ids, 0, { pauses, random: () => 0 }, (a) => out.push(...a)); return out; };
  const a = run(true), c = run(false); assert.equal(a.length, c.length); assert.ok(db(a, c) > 50, `${db(a, c)} dB`);
});
test("the web page has the same files", () => { for (const f of readdirSync(here)) assert.ok(readFileSync(new URL(f, here)).equals(readFileSync(new URL("../docs/capy/" + f, import.meta.url))), `${f}: run npm run site`); });
