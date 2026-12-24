# Capy Nano TTS v0.2.3 — proper-name/nickname G2P

**v0.2.3 = v0.2.3 model weights + front-end name G2P fix.** No model retraining.

## Problem

The JS G2P used dictionary/trie tokenization and a character-name fallback. Proper
names not in the IPA dictionary were split into letter-name pieces (or raw Thai
marks). Example before fix: `ปัณฑารีย์`, `ชญานิศ`, `พีร์พัฒน์`, `มิ้นท์`, `เต้`,
`โจ` were read incorrectly. A name + words string with whitespace failed because
TLTK OOV conversion accepts one word at a time.

## Fix

- Add browser-native TLTK pseudo-syllable OOV parser
  `docs/vendor/makham-g2p/tltk-oov.js` plus lazy data
  `tltk-oov-data.json.gz` (2.7 MB gzip) under BSD-3-Clause attribution.
- Load OOV data only when a name-like Thai OOV token is detected.
- Use whole-word fallback for standalone Thai names (length 2–20) including
  names made only of known tokens (`โจ`, `เต้`, `มิ้นท์`).
- For whitespace-separated text (`เต้หล่อมาก มิ้นท์สวยมาก`), resolve each Thai
  segment independently through TLTK OOV fallback; normal segments use the
  dictionary.
- No model weight change; one 3.69 MB ONNX still serves all inputs.

## Validation

- 30-name set: raw-glyph/invalid outputs **9 → 0**.
- 39-nickname set: standalone raw-glyph outputs **3 → 0**.
- Exact feedback example:

```text
เต้หล่อมาก              → teː↘.lɔː↓.maːk↘
เต้หล่อมาก มิ้นท์สวยมาก → teː↘.lɔː↓.maːk↘ min↑.suaj↗.maːk↘
```

- Browser: name inputs lazy-load TLTK; normal text does not request it.
- No human MOS; audio should still be validated in NVDA.
