# Capy Nano TTS v0.2.3 — NVDA character echo (single duration-head adapter)

**Status:** v0.2.3 release. Based on v0.2.2 code-switch weights, with a parameter-efficient
duration-head fine-tune and full Thai/Latin character-mode G2P.

## Changes
- Complete character mode for screen readers: 44 Thai consonants, Thai vowels and
  vowel marks, tone marks, Thai digits 0–9, and single Latin letters (A–Z / a–z).
- Short-utterance training set: **148 prompts × 2 voices = 296 clean MakHamTTS clips**
  (44 consonant names, 31 vowel names, 10 digits, 26 Latin names, 37 short words),
  exact teacher durations.
- Fine-tune: start from v0.2.2 predictor (`s3_pred`), dataset 6,524 original clips +
  296 short clips = **6,820 rows**; 300 steps, batch 8, crop 128, lr 1e-4 constant;
  **only `dur_head` is trainable** (3,137 params, 0.7% of predictor).
- One ONNX model serves all inputs: `model/capy_nano_tts_stream_fp32.onnx`,
  **3.69 MB FP32**, 806,015 parameters, architecture unchanged. No router/second model.

## Results (ASR proxies; Whisper large-v3-turbo MLX; no human MOS)
- v2 22 code-switch prompts (voice0): mean CER 29.54% → **28.71%**; weighted 28.94% → **28.09%**
- Short/character 148 prompts (voice0): mean 194.2% → **130.5%**; weighted 175.4% → **106.7%**
- Short voice1: 81.1% → 84.6% (slight regression)
- All 58 code-switch prompts: mean 27.28% → **26.27%**; weighted 26.69% → **25.56%**
- Thai-10: 12.52% → 14.41% (slight regression); contact weighted 16.63% → 17.24%;
  isolated English weighted 22.85% → 24.04% (slight regression)
- No human listening/MOS study yet; short ASR on isolated letters is noisy.

## Files
- `docs/model/capy_nano_tts_stream_fp32.onnx` — single v0.2.3 ONNX
- `docs/vendor/makham-g2p/g2p.js` — character-mode phoneme map
- `docs/app.js` — single-model browser inference
- `data/chotu_clean_v4_short/` (lab repo) — short prompts/audio/features
- `chotu-tts/runs/v023_adapter_dur/` (lab repo) — duration-head adapter checkpoint
