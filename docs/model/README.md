# Browser model files (Capy Nano TTS v0.2.4, 0.99 MB per-row INT8)

**v0.2.4 uses one `capy_nano_tts_stream_int8_min_perrow.onnx` — 993,217 bytes (0.99 MB) — for all inputs.**
It is the E13 MaFai warm-start step49000 model, exported to a stateful streaming ONNX
(24 kHz, 2 voices, 9 state tensors) and quantized per-row (noise/creak also per-row INT8).
See [`../V024_INT8_PERROW.md`](../V024_INT8_PERROW.md) and [`../runtime.json`](../runtime.json).

- `capy_nano_tts_stream_int8_min_perrow.onnx` — **0.99 MB**. SHA-256
  `036ad6137935a5f79fd70d9ae2528b9cee018eb988cb660415a041a65e3e15e9`.
  **Runtime setting matters:** browser demo uses **`chunk_init=36`**, then +8 per step
  (8-phoneme lookahead). The old `chunk_init=8` gives much worse ASR on this build.
- `voices/clean_female.bin` — voice 0, 224 × float32 (896 B).
- `voices/clean_male.bin` — voice 1, 224 × float32 (896 B).
- `vocab.json` — 115 phoneme symbols, with MakHamTTS high tone `↑` at Chotu unused slot 7.
- `prompt_ids.json` — nine SME business presets with female/male text variants and
  precomputed phoneme IDs (the browser uses these for preset chips).
- Browser typed text loads the Apache-2.0 FastThaiG2P JS files in
  `../vendor/makham-g2p/` and English via **misaki-js 0.2.0** in `../vendor/misaki-js/`
  (both bundled locally; no CDN needed). ONNX Runtime Web 1.20.1 is also bundled in
  `../vendor/onnxruntime-web/`.

**License:** code/weights Apache-2.0 (`../../LICENSE`, `../../NOTICE.md`); E13 rows used
MaFaiTTS-v1 weights (Apache-2.0) with `pythainlp/MaFaiTTS-v1-dataset` (CC-BY-SA-4.0).
The previous v0.2.3 3.69 MB FP32 model is archived in the v0.2.3 release.
