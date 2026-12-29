# NOTICE

**Capy Nano TTS v0.2.5** — Copyright 2026 Chatchai Wangwiwattana / Mark Digital Academy.
Released under the **Apache License 2.0** (see `LICENSE`).

This release builds on and uses the following third-party work:

- **Chotu‑TTS v0.3** — KingNish — Apache‑2.0 — base model / training code.
  https://github.com/KingNish24/chotu-tts · https://huggingface.co/KingNish/Chotu-TTS-v0.3
- **MakHamTTS** — PyThaiNLP / Wannaphong Phatthiyaphaibun — Apache‑2.0 — teacher model and
  browser G2P/normalizer code. https://huggingface.co/pythainlp/MakHamTTS ·
  https://github.com/wannaphong/MakHamTTS
- **MakHamTTS-dataset** — PyThaiNLP — **CC‑BY‑4.0** — training text source (attribution
  required). https://huggingface.co/datasets/pythainlp/MakHamTTS-dataset
- **MaFaiTTS-v1** — PyThaiNLP — Apache‑2.0 — E13 teacher model (296 clips weighted 5×
  for the warm-start step49000 checkpoint shipped in v0.2.4/v0.2.5).
  https://huggingface.co/pythainlp/MaFaiTTS-v1
- **MaFaiTTS-v1-dataset** — PyThaiNLP — **CC‑BY‑SA‑4.0** — E13 training audio source
  (attribution + share-alike obligations apply). https://huggingface.co/datasets/pythainlp/MaFaiTTS-v1-dataset
- **Kokoro‑82M** — hexgrad — Apache‑2.0 — MakHamTTS base architecture.
  https://huggingface.co/hexgrad/Kokoro-82M
- **FastThaiG2P** — AWS Labs — Apache‑2.0 — Thai G2P/normalization.
  https://github.com/awslabs/FastThaiG2P
- **misaki-js 0.2.0** — Crealika — Apache‑2.0 — English G2P used on demand by the
  browser front-end for code-switch text. A JavaScript port of misaki (Apache‑2.0,
  hexgrad). https://github.com/CrealikaCom/misaki-js · https://github.com/hexgrad/misaki
  (misaki-js 0.2.0 US data and source are bundled locally in `docs/vendor/misaki-js/` for v0.2.4/v0.2.5).
- **ONNX Runtime Web** — Microsoft — MIT — https://onnxruntime.ai/ (v0.2.4/v0.2.5 bundle ONNX Runtime Web 1.20.1 JS + WASM locally in `docs/vendor/onnxruntime-web/`).
- **Google Fonts** — Bricolage Grotesque, IBM Plex Sans Thai, JetBrains Mono — SIL OFL 1.1 — loaded via Google Fonts (not bundled).
- **SpeechMOS / UTMOS22‑strong** and **Whisper** are used only for evaluation proxies, not
  included in the shipped model.

See `THIRD_PARTY_LICENSES/README.md`, `THIRD_PARTY_LICENSES/CC-BY-4.0.txt` and `THIRD_PARTY_LICENSES/CC-BY-SA-4.0.txt` for the third-party audit. v0.2.4/v0.2.5 use E13 MaFaiTTS-v1 data/weights; MaFai weights are Apache-2.0 but its dataset is CC-BY-SA-4.0. E13 warm-start used 296 MaFai clips ×5 plus 6,524 base replay rows; the shipped v0.2.4/v0.2.5 is not a from-base MaFai-only model. The `docs/vendor/makham-g2p/` browser files (`g2p.js`, `normalizer.js`, `tokenizer.js`,
`dict.json`) are from the MakHamTTS repository (Apache‑2.0), used for the browser typed-text
front end. No Wayu, TSync2, OmniVoice or previous Wayu-distilled Capy Nano model weights are
part of v0.2. The code-switch experiment adds 1,694 own-authored teacher clips generated
with the same MakHamTTS Kokoro-82M teacher plus misaki-js English phonemes; no additional
third-party speech or text corpus is used.

**v0.2.5 update:** the selected B3 is a **vocoder-only fine-tune** of the v0.2.4 / E13
step49000 model. The predictor was frozen; female training-target WAVs used a -8 dB
high shelf above ~4 kHz and male targets were unchanged. No new text corpus, no new
model/dependency, and no Vocos/Mini-Vocos, adversarial Mini-Vocos or distillation is in
the shipped path. The v0.2.5 browser default voice is `clean_male` (ชายหนุ่มใส); the
female voice remains selectable. E13 MaFaiTTS-v1-dataset CC-BY-SA-4.0
attribution/share-alike obligations and MakHamTTS-dataset CC-BY-4.0 attribution still
apply. Pruksa is used only as an ASR evaluation proxy; no Pruksa training data or
weights are added.
