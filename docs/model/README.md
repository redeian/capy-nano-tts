# Browser model files (Capy Nano TTS v0.2, clean license)

- `capy_nano_tts_stream_fp32.onnx` — **3.69 MB** FP32 streaming ONNX, 24 kHz. This is the
  graph the browser demo loads with ONNX Runtime Web (WASM). It has 9 state tensors and was
  exported from the clean v2 checkpoint with Chotu-TTS's streaming exporter.
- `voices/clean_female.bin` — voice 0, 224 × float32 (896 B).
- `voices/clean_male.bin` — voice 1, 224 × float32 (896 B).
- `vocab.json` — 115 phoneme symbols, with MakHamTTS high tone `↑` at Chotu unused slot 7.
- `prompt_ids.json` — nine SME business presets with female/male text variants and
  precomputed phoneme IDs (the browser uses these for preset chips).
- Browser typed text loads the Apache-2.0 FastThaiG2P JS files in
  `../vendor/makham-g2p/` on demand; numbers/phones/addresses are normalized there
  and postcodes are read digit-by-digit.

**License:** Apache-2.0 (`../../LICENSE`, `../../NOTICE.md`). Training text from
MakHamTTS-dataset is CC-BY-4.0 (attribution required). No Wayu, TSync2, OmniVoice or old
Capy v0.1 weights are included. int8-min was tested but quality-degraded; it is not shipped.
