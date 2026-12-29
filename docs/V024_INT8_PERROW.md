# Capy Nano TTS v0.2.4 — 0.99 MB per-row INT8 release (2026-12-26)

> **Historical release.** The current default is v0.2.5 (B3 female HF -8 dB vocoder
> fine-tune + INT8_MIN, 992,441 bytes): see
> [`V025_B3_HF.md`](V025_B3_HF.md). This file documents v0.2.4 only.

**The v0.2.4 default model was the 0.99 MB ONNX INT8 per-row model** exported from the
E13 MaFai warm-start step49000 checkpoint. The previous v0.2.3 3.69 MB FP32 ONNX
remains archived in the v0.2.3 release.

## TL;DR

- **Model:** `capy_nano_tts_stream_int8_min_perrow.onnx` — **993,217 bytes (0.99 MB)**,
  SHA-256 `036ad6137935a5f79fd70d9ae2528b9cee018eb988cb660415a041a65e3e15e9`.
- **Why:** the project owner listened to 3.69 MB and 0.99 MB speech and reported little
  audible difference; a 0.99 MB download is simpler and much smaller. No formal human MOS
  has been collected; ASR proxies are mixed on the other held-out sets (see below).
- **Runtime setting is part of the model quality:** use **`chunk_init=36`**, then
  `chunk_step=8`, with 8 phoneme lookahead. Using the old browser default `chunk_init=8`
  with this file gives much worse ASR (v2-22 mean CER 18.56% vs **15.90%** at 36).
- **Complete offline package** includes the model, both voices, vocab, prompt IDs,
  FastThaiG2P, misaki-js 0.2.0, ONNX Runtime Web 1.20.1 (+ WASM), the full browser demo,
  `serve.py`, `runtime.json`, licenses and this guide.

## ASR proxy results (Pruksa-Stream, voice 0)

| set | v0.2.4 0.99 MB per-row INT8 (chunk_init 36) | E13 FP32 3.69 MB (init 8) | v0.2.3 public 3.69 MB FP32 (Pruksa re-eval) |
|---|---:|---:|---:|
| v2-22 (22) | **15.90%** mean / 16.49 weighted / 46.38% EN WER | 16.56 / 17.23 / 50.72 | 21.19 / 21.06 / 55.07 |
| hard-24 | 14.20% / 57.41% EN WER | 14.02 / 53.70 | 14.85 |
| code-switch-12 | 14.91% / 54.84% | 14.31 / 41.94 | 17.11 |
| Thai-10 | 8.81% | 7.95 | 8.29 |
| English-words-30 | 59.87% / 76.19% | 50.98 / 61.91 | 54.08 |

- The 0.99 MB model is **not strictly better** than the E13 3.69 MB FP32 reference:
  v2-22 mean/weighted improves, but hard/code-switch/Thai-10/English-words-30 mixed;
  isolated English words are noticeably worse in this ASR proxy.
- The public v0.2.3 comparison is a previous model generation (MakHam teacher lineage,
  3.69 MB FP32 + duration-head adapter), re-evaluated with the same Pruksa protocol; it is
  **not** just a quantization comparison. v0.2.4 improves v2-22/hard/code-switch but is
  slightly worse on Thai-10 and English-words-30.
- **No human MOS**; ASR proxy is not naturalness. User listening feedback was informal
  ("ไม่ค่อยต่างมาก") and is not a controlled MOS study.

## Runtime settings that affect quality

| setting | value |
|---|---|
| `chunk_init` | **36** |
| `chunk_step` | **8** |
| phoneme lookahead | **8** ids |
| ONNX Runtime Web | **1.20.1** (local `vendor/onnxruntime-web/`) |
| threads (browser) | 1 (single-thread WASM) |
| sample rate | 24 kHz mono |
| state tensors | `enc_kv`, `dec_kv`, `enc_pos`, `dec_pos`, `stem_buf`, `conv_buf`, `phase_state`, `ola_tail`, `noise_pos` |
| voice vector | 224 float32 per voice (`voices/clean_female.bin`, `clean_male.bin`) |

The values are also in [`runtime.json`](runtime.json). Do not change `chunk_init` to 8.
The browser (`app.js`) applies these settings automatically.

## Quick start (offline package)

1. Download `capy-nano-tts-v0.2.4-0.99MB.zip` from the
   [v0.2.4 GitHub release](https://github.com/redeian/capy-nano-tts/releases/tag/v0.2.4)
   and unzip it.
2. From the unzipped folder run:

   ```bash
   python3 serve.py
   ```

   Then open **http://127.0.0.1:8000/** in Chrome/Edge/Firefox/Safari.
   `serve.py` uses only the Python standard library (Python 3.8+) and serves the bundled
   ONNX Runtime Web, FastThaiG2P and misaki-js locally — no CDN or network is required
   after opening the page.
3. Type Thai/English text (≤200 chars) or choose a preset, then click
   **สร้างเสียงจากข้อความของฉัน**. The 0.99 MB model, voices, vocab, G2P and runtime are
   loaded from the package.

If `python3` is unavailable, any static HTTP server pointed at the folder works
(e.g. `npx http-server .`). Opening `index.html` directly via `file://` is not supported
because ES module imports and WASM need HTTP.

## Package contents

```
index.html, app.js, styles.css    offline browser demo (local vendors)
serve.py                         stdlib static server (HTTP/1.1, threaded)
runtime.json                     exact runtime settings + checksums
model/
  capy_nano_tts_stream_int8_min_perrow.onnx  0.99 MB model
  voices/clean_female.bin, clean_male.bin
  vocab.json, prompt_ids.json, README.md
vendor/
  onnxruntime-web/               ORT Web 1.20.1 JS + WASM (local)
  makham-g2p/                    FastThaiG2P JS Thai G2P (Apache-2.0)
  misaki-js/                     misaki-js 0.2.0 English G2P + US data (Apache-2.0)
audio/                           regenerated preset MP3s from the 0.99 MB model
assets/                          page images
LICENSE, NOTICE.md, THIRD_PARTY_LICENSES/
README.md, V024_INT8_PERROW.md   guides
```

## Low-level use

The graph contract is the same streaming interface as v0.2.3: pass
`phoneme_chunk` (int64, includes 0 BOS/EOS), `voice_vec` (1×224 float32),
`commit_len`, and the 9 state tensors. See `runtime.json` and
`tools/build_web_preset_audio.py` for a working Python example, and `docs/app.js`
(`generateSelected`) for the browser implementation. If you bring your own runtime,
pin ONNX Runtime 1.20.1 and respect `chunk_init=36`.

## Provenance / licences

- Base: Chotu-TTS v0.3 (Apache-2.0, KingNish); v0.2.3 lineage (MakHamTTS Kokoro-82M
  teacher, FastThaiG2P, misaki-js).
- E13 rows: audio was generated by the **MaFaiTTS-v1** teacher model (PyThaiNLP,
  **Apache-2.0**; model card: Apache-2.0, free for commercial use). We used **model
  outputs only** and did **not** use `pythainlp/MaFaiTTS-v1-dataset` directly (its
  CC-BY-SA-4.0 terms apply to that upstream dataset, not to our use of the model's
  outputs). The E13 warm-start step49000 checkpoint used 296 MaFai clips weighted
  5× + 6,524 base replay rows; it is **not** a from-base MaFai-only model.
- The only training-text dataset with attribution terms is MakHamTTS-dataset
  (CC-BY-4.0, credited in NOTICE.md). All model bases/teachers in this lineage
  (Chotu-TTS v0.3, MakHamTTS, MaFaiTTS-v1) declare Apache-2.0. This is a provenance
  assessment, not legal advice.
- ONNX Runtime Web (MIT), FastThaiG2P (Apache-2.0), misaki-js 0.2.0 (Apache-2.0) and the
  MakHamTTS G2P vendor are bundled; see `NOTICE.md` and `vendor/` licenses.
- **No human MOS / not a controlled listening test.** `v0.2.3` remains the prior 3.69 MB
  FP32 release and includes the NVDA duration-head adapter; short/character echo was not
  re-evaluated for this v0.2.4 0.99 MB model.

## Rebuild / evaluation

- ONNX variant manifest: `export_onnx/e13_mafai_step49000/variants_manifest.json`
- E13 ONNX eval: `experiments/e13_teacher_rebuild_20261225/onnx_variants_summary.json`
- Preset MP3 regeneration: `tools/build_web_preset_audio.py`
- Model card: [`MODEL_CARD.md`](MODEL_CARD.md), [`model/model_card.json`](model/model_card.json)
