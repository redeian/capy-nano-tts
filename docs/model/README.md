# Browser model files (Capy Nano TTS v0.2.5, 0.99 MB INT8_MIN)

**v0.2.5 uses one `capy_nano_tts_stream_int8_min_perrow.onnx` — 992,441 bytes (0.992 MB) — for all inputs.**
It is the B3 female HF -8 dB vocoder-only fine-tune of the v0.2.4 / E13 MaFai
warm-start step49000 model, exported to a stateful streaming ONNX (24 kHz, 2 voices,
9 state tensors). The file is the exporter's standard **INT8_MIN** hybrid (11 INT8
tables, 86 FP16 tables). The `_perrow` filename is retained for compatibility with
v0.2.4; it is **not** the v0.2.4 per-row noise/creak quantization recipe.

See [`../V025_B3_HF.md`](../V025_B3_HF.md) and [`../runtime.json`](../runtime.json).

- `capy_nano_tts_stream_int8_min_perrow.onnx` — **0.992 MB**. SHA-256
  `4e7fd0e39d0f02c5d531dd57c99847c2da1a2354691844a0677cc30bf65490e5`.
  **Runtime setting matters:** browser demo uses **`chunk_init=36`**, then +8 per step
  (8-phoneme lookahead). The old `chunk_init=8` gives much worse ASR on this build.
- **Default browser voice:** `clean_male` (ชายหนุ่มใส, voice 1). `clean_female`
  (หญิงใส, voice 0) remains available.
- `voices/clean_female.bin` — voice 0, 224 × float32 (896 B).
- `voices/clean_male.bin` — voice 1, 224 × float32 (896 B).
- `vocab.json` — 115 phoneme symbols, with MakHamTTS high tone `↑` at Chotu unused slot 7.
- `prompt_ids.json` — nine SME business presets with female/male text variants and
  precomputed phoneme IDs (the browser uses these for preset chips).
- Browser typed text loads the Apache-2.0 FastThaiG2P JS files in
  `../vendor/makham-g2p/` and English via **misaki-js 0.2.0** in `../vendor/misaki-js/`
  (both bundled locally; no CDN needed). ONNX Runtime Web 1.20.1 is also bundled in
  `../vendor/onnxruntime-web/`.

**Parameters:** 804,671 in the shipped 2-voice export. The v0.2.4 model card's 806,015
counted eight speaker rows.

**License:** code/weights Apache-2.0 (`../../LICENSE`, `../../NOTICE.md`); E13 rows used
MaFaiTTS-v1 weights (Apache-2.0) with `pythainlp/MaFaiTTS-v1-dataset` (CC-BY-SA-4.0).
MakHamTTS-dataset text is CC-BY-4.0. No Vocos/Mini-Vocos, Xajja, Wayu or Pruksa
training data/weights are in this v0.2.5 path. The previous v0.2.3 3.69 MB FP32 model
remains archived in the v0.2.3 release; v0.2.4 remains archived in the v0.2.4 release.
