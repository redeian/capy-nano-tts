# Browser model files (Capy Nano TTS v0.2.3 preview, clean license)

v0.2.3 preview adds `capy_nano_tts_short_fp32.onnx` (3.69 MB short-utterance fine-tune) used for trimmed input ≤20 characters; longer inputs use the v0.2.2 base `capy_nano_tts_stream_fp32.onnx`. Total loaded ONNX ≈7.38 MB. See `../../V023_NVDA_PREVIEW.md`.

- `capy_nano_tts_stream_fp32.onnx` — **3.69 MB** FP32 streaming ONNX, 24 kHz. This is the
  graph the browser demo loads with ONNX Runtime Web (WASM). It has 9 state tensors and was
  exported from the clean v0.2.2 code-switch preview checkpoint
  (`thai_clean_v4_cs/s3_voc2`) with Chotu-TTS's streaming exporter.
- `voices/clean_female.bin` — voice 0, 224 × float32 (896 B).
- `voices/clean_male.bin` — voice 1, 224 × float32 (896 B).
- `vocab.json` — 115 phoneme symbols, with MakHamTTS high tone `↑` at Chotu unused slot 7.
- `prompt_ids.json` — nine SME business presets with female/male text variants and
  precomputed phoneme IDs (the browser uses these for preset chips).
- Browser typed text loads the Apache-2.0 FastThaiG2P JS files in
  `../vendor/makham-g2p/` on demand; numbers/phones/addresses are normalized there
  and postcodes are read digit-by-digit. English words use **misaki-js 0.2.0**
  (Apache-2.0, loaded from jsDelivr on demand) with the same phoneme alphabet as
  the code-switch training data. Passwords/codes are read character-by-character.

**License:** Apache-2.0 (`../../LICENSE`, `../../NOTICE.md`). Training text from
MakHamTTS-dataset is CC-BY-4.0 (attribution required); the code-switch prompt set is
own-authored and misaki-js is Apache-2.0. No Wayu, TSync2, OmniVoice or old Capy v0.1
weights/data are included. int8-min is not shipped. See `../../CODESWITCH.md` for metrics
and limitations.
