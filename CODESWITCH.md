# Capy Nano TTS v0.2.2 — Thai–English code-switch preview

> **v0.2.2 = v0.2.1 code-switch weights + G2P fixes**: Thai `ๆ` word segmentation (repeat only the last word) and guarded standalone Thai-transliteration lexicon (`iPhone` / `workout` / `Canva` / `Like`). The code-switch weights and held-out metrics below are unchanged from v0.2.1.

Date: 2026-12-23. Clean-license experiment; released as **[v0.2.2](https://github.com/redeian/capy-nano-tts/releases/tag/v0.2.2)** on 2026-12-24.

## Goal

Make Capy Nano TTS pronounce common English words naturally inside Thai sentences
instead of spelling every Latin letter. Keep letter-by-letter spelling only for
passwords/codes, as requested.

## What changed

### 1. Clean code-switch training data

- `data/chotu_codeswitch_v4/prompts.jsonl`: **847 own-authored prompts**
  - 240 hard-word prompts from `data/chotu_codeswitch/train_prompts.jsonl`
  - 560 everyday/SME templates (promotion/order/booking/email/password/menu/etc.)
  - 22 short expressions + 25 short English utterances
- Two teacher voices × 847 prompts = **1,694 clips / 1.71 h**.
- Teacher: clean **MakHamTTS Kokoro-82M Thai** (Apache-2.0), same teacher as v0.2.
- English phonemes: **misaki-js 0.2.0** (Apache-2.0; US accent), injected into the
  same teacher. Thai phonemes: FastThaiG2P. No Wayu/TSync2/OmniVoice/v0.1 data.
- Generator: `scripts/chotu_make_codeswitch_v4_synthetic.py`.
- The clean teacher can speak English when its G2P path is bypassed; its English is
  imperfect in some contexts. That is the main ceiling of this experiment.

### 2. Runtime G2P (`capy-nano-tts/docs/app.js`)

- Thai runs still use FastThaiG2P.
- English runs use **misaki-js 0.2.0** loaded from jsDelivr (same G2P as training).
- Passwords/codes are detected (`password`, `รหัสผ่าน`, `OTP`, `PIN`, `code` with a
  code-like token, etc.), then read character-by-character using the existing Thai
  G2P letter names/digits. Other English words go to misaki.
- Cache-busted to `app.js?v=20261223-9`.

### 3. Model training

Base: clean `thai_clean_v3` stage-2 checkpoint (step 28k) — 4,830 clips / 5.02 h.
Merged code-switch manifest: **6,524 clips / 6.726 h** at 80 Hz.

- Stage 2 (decoder path): 28k → 36k steps, batch 8, crop 128, lr 2e-4.
- Full predictor (all except voice table): 36k → 40k steps, lr 1e-4 cosine reset.
- Vocoder: 2,000 steps from Chotu base vocoder, frozen predictor (v3 recipe).
- Final checkpoint: `chotu-tts/runs/thai_clean_v4_cs/s3_voc2/checkpoints/v03_s3_latest.pt`
- Browser ONNX: `capy-nano-tts/docs/model/capy_nano_tts_stream_fp32.onnx` (3.69 MB FP32).
- Oversampling trial (2× code-switch, 8,218 rows, 4k full-predictor steps) improved the
  isolated-English proxy slightly but regressed the natural code-switch set
  (mean CER 29.5% → 33.2%); it was rejected. Final = `s3_voc2`.
- A further 4k full-predictor pass on the original mix (`s3_pred3`) was also rejected:
  natural v2 mean CER rose from 29.54% to 31.15% while isolated English barely moved
  (22.85% → 22.55%).

## Evaluation (ASR proxies only; no human MOS)

ASR: Whisper large-v3-turbo MLX. For mixed sets: language=th, keep Latin. "Baseline"
= v0.2 clean checkpoint + the new code-switch G2P (so only model weights differ).

### Held-out combined code-switch set (58 prompts: old12 + hard24 + v2_22)

| System | overall CER weighted | Thai-only CER | English WER (proxy) |
|---|---:|---:|---:|
| v0.2 baseline | 30.97% | 34.83% | 85.07% |
| **v0.2.2 code-switch** | **26.69%** | **30.52%** | **74.03%** |

### Natural held-out set (first 20 of v2_22; no code prompts)

| System | mean CER | weighted CER |
|---|---:|---:|
| v0.2 baseline | 41.86% | 41.98% |
| **code-switch** | **30.31%** | **29.29%** |

### Isolated English words (30 prompts, Whisper English ASR)

| System | weighted English CER |
|---|---:|
| v0.2 baseline | 188.72% |
| **code-switch** | **22.85%** |

Examples recognized by English ASR after the update: promotion, free delivery,
customer service, check-in at the front desk, scan the QR code, Machine Learning,
PDF and Excel, Netflix and YouTube, breakfast, login to your account, Microsoft,
update the application, booking, mobile app, LINE. Remaining errors: password,
AI, marketing, email, discount, warranty, receipt/VAT, Bangkok/Chiang Mai, etc.
The teacher itself also fails on some of these; the student is still below teacher
on several matched prompts (matched-6 mean CER: student 30.6% vs teacher 18.5%).

### Thai regression (voice 0, Whisper th; compared with previously published v0.2)

| Set | v0.2 baseline | code-switch |
|---|---:|---:|
| Thai-10 CER | 14.75% | **12.52%** |
| Contact CER | 18.0% | **16.63%** |

(The contact set now uses the new G2P, so its email handling differs from the old
letter-by-letter baseline; treat this as a directional check.)

## Known limitations

- Not "almost all" English words yet. Common business words improved substantially,
  but English in continuous mixed speech remains imperfect and below the teacher.
- Teacher's English is Thai-accented and imperfect in context. A better clean
  bilingual teacher (or human bilingual recordings) would be the next step.
- Full-English utterances are unreliable (one held-out full-English short phrase
  became Thai); this is a Thai-first model, not an English generalist.
- Letter-by-letter code spelling is heuristic and not trained with dedicated
  code-only audio; it uses the existing letter-name capacity.
- No human MOS; ASR with a Thai forced language can write English as Thai loan
  transliterations, so English-WER numbers are proxies only.
- Speed/quality trade-off after code-switch fine-tune has not been re-benchmarked on
  phone hardware; ONNX export smoke test passes (FP32 3.69 MB, same state shapes).

## Reproduce

```bash
python3 scripts/chotu_make_codeswitch_v4_prompts.py
node scripts/codeswitch_english_phonemes.mjs \
  data/chotu_codeswitch_v4/prompts.jsonl eval/eval_prompts_codeswitch.json \
  eval/eval_prompts_codeswitch_hard.json eval/eval_prompts_codeswitch_v2.json \
  eval/eval_prompts_english_words.json
/tmp/makham-venv/bin/python scripts/chotu_make_codeswitch_v4_synthetic.py
PYTHONPATH=chotu-tts/data:chotu-tts chotu-tts/.venv/bin/python \
  scripts/chotu_extract_features_thai.py --manifest data/chotu_codeswitch_v4/manifest.jsonl \
  --out-dir data/chotu_codeswitch_v4/features --vocab capy-nano-tts/model/vocab.json
python3 scripts/chotu_combine_v6_manifest.py --out data/chotu_codeswitch_v4/combined_manifest_with_feats.jsonl \
  --manifests data/chotu_clean_v3/features/manifest_with_feats.jsonl \
  data/chotu_codeswitch_v4/features/manifest_with_feats.jsonl
```

Then run the stage-2, full-predictor and vocoder commands recorded in
`experiments/NOTEBOOK.md` (2026-12-23 code-switch entry). The final ONNX is in
`export_onnx/codeswitch_v4/` and the browser copy is `capy-nano-tts/docs/model/`.
