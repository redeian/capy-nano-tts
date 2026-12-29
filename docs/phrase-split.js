// Rule-based phrase splitter for Thai TTS. splitPhrases(text, {tokenize, syllables}) -> array of phrases.
// Every possible break gets a strength; dynamic programming picks the breaks that give phrases of a speakable length.
export const PHRASE_GAP_SECONDS = 0.15;
const MIN = 5, MAX = 18; // syllables
const set = (s) => new Set(s.split(/\s+/));
const CONJ = set("แต่ และ เพราะ เนื่องจาก เพื่อ เพื่อให้ ดังนั้น จึง ซึ่ง ถ้า หาก เมื่อ แล้ว หรือ ส่วน โดย รวมถึง พร้อม พร้อมทั้ง ทั้งนี้ นอกจากนี้ อย่างไรก็ตาม แม้ แม้ว่า จนกระทั่ง ขณะที่ เพราะว่า แต่ว่า มิฉะนั้น ไม่งั้น");
// may open a phrase even when the writer typed no space
const CONJ_NOSPACE = set("แต่ และ เพราะ เนื่องจาก เพื่อ เพื่อให้ ดังนั้น ซึ่ง รวมถึง พร้อมทั้ง นอกจากนี้ อย่างไรก็ตาม แม้ว่า จนกระทั่ง ขณะที่ เพราะว่า แต่ว่า มิฉะนั้น");
// open a new request; after a number only when the text is long: "รหัส 1234 กรุณา..."
const OPENER = set("กรุณา โปรด อย่า อย่าลืม ห้าม");
const HANGING = set("ที่ ของ ใน เป็น คือ จาก ถึง ให้ กับ แก่ ต่อ ว่า จะ ได้แก่ เช่น การ ความ และ หรือ แต่ เพราะ เพื่อ โดย คุณ นาย นาง นางสาว พี่ น้อง ครู หมอ อาจารย์ ไม่ กำลัง ต้อง ราคา เวลา เบอร์ โทร ห้อง ชั้น เลขที่ ประมาณ ตั้งแต่ วันที่ ข้อ รุ่น เขต แขวง จังหวัด อำเภอ ตำบล ถนน ซอย ในเขต");
const PARTICLE = set("ครับ ค่ะ คะ นะ นะคะ นะครับ จ้ะ จ้า จ๊ะ ล่ะ สิ เลย ด้วย ไหม มั้ย หรือไม่ หรือเปล่า หรือยัง เท่านั้น เป็นต้น แล้ว");
// words that lean on what comes before them
const NOSTART = set("กับ จะ ของ ได้ อยู่ คือ ว่า แก่ ให้ ซึ่งกันและกัน เอง กว่า ที่สุด มาก");
const TITLE = set("คุณ นาย นาง นางสาว พี่ น้อง ครู หมอ อาจารย์");
const NUM = set("ศูนย์ หนึ่ง เอ็ด สอง ยี่ สาม สี่ ห้า หก เจ็ด แปด เก้า สิบ ร้อย พัน หมื่น แสน ล้าน จุด");
const UNIT = set("บาท คน ชิ้น อัน ตัว เล่ม นาที ชั่วโมง วินาที วัน เดือน ปี นาฬิกา องศา โมง ทุ่ม เปอร์เซ็นต์ กิโลเมตร กิโลกรัม เมตร แกรม เครื่อง ห้อง ชั้น ครั้ง ข้อ แก้ว จาน กล่อง น. กก. กม.");
const MONTH = set("มกราคม กุมภาพันธ์ มีนาคม เมษายน พฤษภาคม มิถุนายน กรกฎาคม สิงหาคม กันยายน ตุลาคม พฤศจิกายน ธันวาคม พ.ศ. ค.ศ.");
const ABBR = /(?:^|[^ก-๙.])(?:[ก-ฮ][ะ-์]*[ก-ฮ]{0,3}\.){1,4}$/; // ดร. พ.ศ. น. กทม.
const LAT = /[A-Za-z]/, DIG = /[0-9๐-๙%]/;

export function defaultSyllables(s) { // rough: one per Thai vowel nucleus, digit or Latin vowel group
  return Math.max(1, (s.match(/[0-9๐-๙]|[A-Za-z]+/g) || []).length + Math.round((s.match(/[ก-๙]/g) || []).length / 3.3));
}

export function splitPhrases(input, { tokenize, syllables = defaultSyllables } = {}) {
  const text = input.normalize("NFC").replace(/[\u200B-\u200D\uFEFF]/g, "").replace(/\r/g, "").replace(/[ \t\u00A0]+/g, " ").trim();
  if (!text) return [];
  const toks = []; let p = 0;
  for (const t of tokenize(text)) { toks.push({ t, s: p, e: p + t.length }); p += t.length; }
  const cand = new Map(); // index where the next phrase starts -> strength
  const put = (i, v) => { if (i > 0 && i < text.length) cand.set(i, Math.max(v, cand.get(i) ?? -99)); };
  const blank = (x) => !x.t.trim();
  const prev = (i) => { while (i >= 0 && blank(toks[i])) i--; return toks[i]; };
  const next = (i) => { while (i < toks.length && blank(toks[i])) i++; return toks[i]; };

  for (const m of text.matchAll(/([.!?…;,:，。]+["”')]*)(\s+)|[ \t]*\n+\s*/g)) {
    const end = m.index + m[0].length;
    if (m[0].includes("\n")) { put(end, 12); continue; }
    const before = text.slice(0, m.index + m[1].length);
    if (/^\.$/.test(m[1]) && ABBR.test(before)) continue;
    if (/^[,.:]$/.test(m[1]) && /[0-9]$/.test(text.slice(0, m.index)) && /^[0-9]/.test(text.slice(end))) continue;
    put(end, /[.!?…。]/.test(m[1]) ? 12 : 5);
  }
  const spaces = toks.map((x, i) => i).filter((i) => blank(toks[i]) && i > 0 && i < toks.length - 1);
  // word-spaced input ("สาม สิบ เอ็ด ธันวาคม"): spaces carry no phrasing
  const plain = spaces.filter((i) => [prev(i), next(i)].every((x) => x && /[ก-ฮ]/.test(x.t) && !/^[ๆฯ]/.test(x.t)));
  const wordSpaced = plain.length >= 4 && syllables(text) / (spaces.length + 1) < 3.2;
  // "คุณ สมชาย ใจดี มาถึง": spaces inside a title + first name + surname
  let nameEnd = -1;
  for (const i of spaces) {
    if (TITLE.has(toks[i - 1].t) && !wordSpaced) nameEnd = spaces[Math.min(spaces.indexOf(i) + 2, spaces.length - 1)];
    const a = prev(i), b = next(i); if (!a || !b || toks[i].t.includes("\n")) continue;
    if (/^[ๆฯ)\]”"%.,!?]/.test(b.t) || /[(\[“]$/.test(a.t)) continue;
    if (NUM.has(a.t) && (NUM.has(b.t) || UNIT.has(b.t)) || MONTH.has(b.t) || MONTH.has(a.t)) continue;
    if (PARTICLE.has(b.t) && !CONJ.has(b.t)) continue;
    if (HANGING.has(a.t) || NOSTART.has(b.t) || i <= nameEnd) continue;
    const abbr = ABBR.test(text.slice(0, a.e)), time = /[0-9][.:]?[0-9]*\s*น\.$/.test(text.slice(0, a.e));
    if (abbr && !time) continue;
    let v = CONJ.has(b.t) ? 3.2 : 2;
    const foreign = LAT.test(a.t) || LAT.test(b.t) || DIG.test(a.t) || DIG.test(b.t);
    if (foreign) {
      if (DIG.test(b.t) || UNIT.has(b.t) || (LAT.test(a.t) && LAT.test(b.t))) continue;
      v = CONJ.has(b.t) && b.t !== "แล้ว" ? (DIG.test(a.t) ? -0.5 : 2) : -2.5;
    }
    // "นม ไข่ ขนมปัง และเนย": a very short item on either side means a list, not a clause
    const k = plain.indexOf(i), left = text.slice(k > 0 ? toks[plain[k - 1]].e : 0, a.e), right = text.slice(toks[i].e, k + 1 < plain.length ? toks[plain[k + 1]].s : text.length);
    if (!foreign && (syllables(left) <= 2 || syllables(right) <= 2 || (/^(และ|หรือ)$/.test(b.t) && k > 0 && syllables(left) <= 3))) v = -1;
    if (OPENER.has(b.t)) v = foreign ? -1 : 2.5;
    if (wordSpaced) v = CONJ_NOSPACE.has(b.t) ? 0 : -4;
    put(toks[i].e, v);
  }
  toks.forEach((x, i) => {
    if (!i || blank(toks[i - 1]) || !CONJ_NOSPACE.has(x.t)) return;
    const a = toks[i - 1].t; if (HANGING.has(a) || (x.t === "เพราะ" && /เสียง|ไพเราะ/.test(a)) || LAT.test(a) || DIG.test(a)) return;
    put(x.s, x.t === "และ" || x.t === "เพื่อ" ? -1.5 : -0.5);
  });

  const cut = [0, ...[...cand.keys()].sort((x, y) => x - y), text.length], n = cut.length;
  const len = Array.from({ length: n - 1 }, (_, i) => syllables(text.slice(cut[i], cut[i + 1]).trim() || "ก"));
  const best = new Array(n).fill(-1e9), from = new Array(n).fill(0); best[0] = 0;
  for (let j = 1; j < n; j++) for (let i = j - 1, L = 0; i >= 0; i--) {
    L += len[i];
    const whole = i === 0 && j === n - 1;
    const cost = (L < MIN && !whole ? 1.6 * (MIN - L) : 0) + (L > MAX ? 0.45 * (L - MAX) : 0);
    const s = best[i] - cost + (j < n - 1 ? cand.get(cut[j]) : 0);
    if (s > best[j]) { best[j] = s; from[j] = i; }
  }
  const out = []; for (let j = n - 1; j > 0; j = from[j]) out.unshift(text.slice(cut[from[j]], cut[j]).trim());
  return out.filter((x) => /[ก-๙A-Za-z0-9]/.test(x));
}

// ── joining ──────────────────────────────────────────────────────────────
const HOP = 120; // 5 ms at 24 kHz
function quietSamples(x, fromEnd) { // quiet stretch at one edge, relative to the phrase's own loud level
  const n = Math.floor(x.length / HOP), db = new Float64Array(n);
  for (let k = 0; k < n; k++) {
    let e = 0; const o = fromEnd ? x.length - (k + 1) * HOP : k * HOP;
    for (let i = 0; i < HOP; i++) e += x[o + i] * x[o + i];
    db[k] = 10 * Math.log10(e / HOP + 1e-18);
  }
  if (!n) return 0;
  const loud = Float64Array.from(db).sort()[Math.floor(0.9 * (n - 1))];
  const k = db.findIndex((v) => v > loud - 30);
  return k < 0 ? 0 : k * HOP;
}

/** Incremental joiner: push(phrase, isLast) returns the samples to append, so the audio can be
 *  played while later phrases are still being made. Total quiet time at each break is gapSeconds. */
export function createJoiner(sampleRate = 24000, gapSeconds = PHRASE_GAP_SECONDS) {
  const T = Math.round(gapSeconds * sampleRate); let first = true, prevTail = 0;
  return { push(src, isLast) {
    let a = 0, b = src.length, fadeIn = 0, fadeOut = 0, tail = 0, head = 0, gap = 0;
    if (!first) { const q = quietSamples(src, false); head = Math.min(q, Math.floor(T * 0.3)); a = q - head; fadeIn = Math.max(1, Math.min(head, 240)); gap = Math.max(0, T - prevTail - head); }
    if (!isLast) { const q = quietSamples(src, true); tail = Math.min(q, Math.floor(T * 0.55)); b = src.length - q + tail; fadeOut = Math.max(1, Math.min(tail, 480)); }
    const y = src.slice(a, b), ramp = (i, n) => 0.5 - 0.5 * Math.cos((Math.PI * i) / n);
    for (let i = 0; i < fadeIn && i < y.length; i++) y[i] *= ramp(i, fadeIn);
    for (let i = 0; i < fadeOut && i < y.length; i++) y[y.length - 1 - i] *= ramp(i, fadeOut);
    first = false; prevTail = tail;
    const out = new Float32Array(gap + y.length); out.set(y, gap);
    return out;
  } };
}

export function concatSamples(parts) {
  const merged = new Float32Array(parts.reduce((n, p) => n + p.length, 0)); let o = 0;
  for (const p of parts) { merged.set(p, o); o += p.length; }
  return merged;
}

/** Join separately synthesised phrases in one go. */
export function joinPhrases(parts, sampleRate = 24000, gapSeconds = PHRASE_GAP_SECONDS) {
  const joiner = createJoiner(sampleRate, gapSeconds);
  return concatSamples(parts.map((p, i) => joiner.push(p, i === parts.length - 1)));
}
