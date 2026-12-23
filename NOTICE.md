# NOTICE

**Capy Nano TTS v0.2** — Copyright 2026 Chatchai Wangwiwattana / Mark Digital Academy.
Released under the **Apache License 2.0** (see `LICENSE`).

This release builds on and uses the following third-party work:

- **Chotu‑TTS v0.3** — KingNish — Apache‑2.0 — base model / training code.
  https://github.com/KingNish24/chotu-tts · https://huggingface.co/KingNish/Chotu-TTS-v0.3
- **MakHamTTS** — PyThaiNLP / Wannaphong Phatthiyaphaibun — Apache‑2.0 — teacher model and
  browser G2P/normalizer code. https://huggingface.co/pythainlp/MakHamTTS ·
  https://github.com/wannaphong/MakHamTTS
- **MakHamTTS-dataset** — PyThaiNLP — **CC‑BY‑4.0** — training text source (attribution
  required). https://huggingface.co/datasets/pythainlp/MakHamTTS-dataset
- **Kokoro‑82M** — hexgrad — Apache‑2.0 — MakHamTTS base architecture.
  https://huggingface.co/hexgrad/Kokoro-82M
- **FastThaiG2P** — AWS Labs — Apache‑2.0 — Thai G2P/normalization.
  https://github.com/awslabs/FastThaiG2P
- **misaki-js 0.2.0** — Crealika — Apache‑2.0 — English G2P used on demand by the
  browser front-end for code-switch text. A JavaScript port of misaki (Apache‑2.0,
  hexgrad). https://github.com/CrealikaCom/misaki-js · https://github.com/hexgrad/misaki
  (loaded from jsDelivr, not bundled).
- **ONNX Runtime Web** — Microsoft — MIT — https://onnxruntime.ai/ (loaded via CDN, not bundled).
- **Google Fonts** — Bricolage Grotesque, IBM Plex Sans Thai, JetBrains Mono — SIL OFL 1.1 — loaded via Google Fonts (not bundled).
- **SpeechMOS / UTMOS22‑strong** and **Whisper** are used only for evaluation proxies, not
  included in the shipped model.

See `THIRD_PARTY_LICENSES/README.md` and `THIRD_PARTY_LICENSES/CC-BY-4.0.txt` for the full third-party audit. The `docs/vendor/makham-g2p/` browser files (`g2p.js`, `normalizer.js`, `tokenizer.js`,
`dict.json`) are from the MakHamTTS repository (Apache‑2.0), used for the browser typed-text
front end. No Wayu, TSync2, OmniVoice or previous Wayu-distilled Capy Nano model weights are
part of v0.2. The code-switch experiment adds 1,694 own-authored teacher clips generated
with the same MakHamTTS Kokoro-82M teacher plus misaki-js English phonemes; no additional
third-party speech or text corpus is used.
