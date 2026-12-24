# Capy Nano TTS v0.2.3 preview — NVDA character echo

**Status:** preview, not a versioned release. Public demo branch of v0.2.2 plus NVDA character-mode fixes and a short-utterance model.

## What changed
- Complete G2P character mode for screen readers: 44 Thai consonants, Thai vowel marks and standalone vowels, tone/diacritic marks, Thai digits, and single Latin letters.
- New short-utterance training set: **148 prompts × 2 voices = 296 clean MakHamTTS clips** (consonant names, vowel names, digits, Latin letter names, 37 short words). Teacher durations are exact.
- Fine-tuned the predictor from v0.2.2 on 6,524 original clips + 296 short clips (6,820 rows), 1,000 steps, lr 2e-5. Final predictor: `chotu-tts/runs/v023_short_ft`.
- Two ONNX models in the browser:
  - `model/capy_nano_tts_stream_fp32.onnx` — base v0.2.2 weights, for longer text
  - `model/capy_nano_tts_short_fp32.onnx` — short-utterance fine-tune, for trimmed input **≤ 20 characters**
  - total loaded size ≈ **7.38 MB** (within 8 MB)
- Browser G2P also routes a single Latin letter through Thai letter-name G2P (e.g. `B` → `บี`), matching screen-reader character echo.

## Validation so far
- All 44 consonants, vowel marks, Thai digits and Latin letters produce phoneme strings with no raw Thai characters; all phonemes are in the vocab (`scripts/test_capy_g2p.mjs`).
- Short-utterance ASR proxy (148 prompts, voice 0): mean CER **194.2% → 92.3%**, weighted **175.4% → 73.1%**; voice 1 roughly flat (81.1% → 86.5%). ASR on isolated letters is noisy and does not replace human listening.
- Long-sentence code-switch uses the v0.2.2 base model, so the v2 regression seen with the short model alone is not in the routed demo.
- The short model alone regressed on full-length v2 (one full-English prompt repeated); do **not** use it for sentences.
- No human NVDA listening study yet; this is the next validation step.

## Limitations
- English words still below teacher quality; this preview targets character echo and short Thai words.
- `v0.2.3 preview` is not a GitHub release/tag; `v0.2.2` remains the latest release.
