# References and credits — Capy Nano TTS v0.2 (clean license)

Capy Nano TTS v0.2 builds on the permissively licensed work below. Links were checked on
2026-12-23. No Wayu, TSync2, OmniVoice or previous Capy Nano v0.1 weights were used to
train v0.2.

## Base model
- **Chotu-TTS v0.3** — KingNish (2026). GitHub: https://github.com/KingNish24/chotu-tts ·
  Weights: https://huggingface.co/KingNish/Chotu-TTS-v0.3 — **Apache-2.0**.
  v0.2 initialises its predictor and vocoder from this base (not from the previous fine-tune).

## Teacher, data and text source
- **MakHamTTS** — PyThaiNLP / Wannaphong Phatthiyaphaibun (2026).
  https://huggingface.co/pythainlp/MakHamTTS · https://github.com/wannaphong/MakHamTTS —
  **Apache-2.0**. Used as the teacher (Kokoro-82M Thai base with `newvoice_female` and
  `newvoice_male` voicepacks) to generate clean synthetic training audio and per-token
  durations.
- **MakHamTTS-dataset** — PyThaiNLP (2026).
  https://huggingface.co/datasets/pythainlp/MakHamTTS-dataset — **CC-BY-4.0**.
  A filtered subset of its text field (1,077 prompts) is used for training text with
  attribution. Dataset text is not claimed to be Apache-2.0; the CC-BY-4.0 attribution is
  in NOTICE.md.
- **Kokoro-82M** — hexgrad. https://huggingface.co/hexgrad/Kokoro-82M — **Apache-2.0**.
  Architecture underlying MakHamTTS.
- **FastThaiG2P** — AWS Labs. https://github.com/awslabs/FastThaiG2P — **Apache-2.0**.
  Thai G2P and text normalization (numbers, phone, address, email, time, symbols).
- **OmniVoice** — Zhu et al. (2026). arXiv:2604.00688.
  https://github.com/k2-fsa/OmniVoice · https://huggingface.co/k2-fsa/OmniVoice.
  Used **only** for a size/speed comparison in the prior benchmark table (0.78× MPS from
  the prior report); no quality comparison and no v0.2 training use.

## Evaluation tools (evaluation only; not shipped)
- **Whisper large-v3-turbo** — Radford et al. (2023). arXiv:2212.04356. MLX port
  https://huggingface.co/mlx-community/whisper-large-v3-turbo. ASR CER proxy.
- **UTMOS22-strong / SpeechMOS** — https://github.com/tarepan/SpeechMOS. Non-Thai
  naturalness proxy only; no human MOS exists for v0.2.
- Evaluation-only prompts: our held-out contact set; the prior Thai-10 fixed prompt set
  was reused for comparison only (not training, not included in the v0.2 release).

## Release licences
- **Capy Nano TTS v0.2 release (code, site, docs, PyTorch weights, ONNX): Apache-2.0**
  (`LICENSE`, `NOTICE.md`). Third-party components remain under their own licenses.
- Chotu-TTS: Apache-2.0. MakHamTTS / code: Apache-2.0. MakHamTTS-dataset: CC-BY-4.0
  (attribution required). Kokoro-82M: Apache-2.0. FastThaiG2P: Apache-2.0.
  ONNX Runtime Web: MIT. SpeechMOS/UTMOS and Whisper: evaluation only.
- This project is independent and is not endorsed by or affiliated with KingNish,
  PyThaiNLP, Wayu.ai or the OmniVoice authors.

## In-browser text front end (typed Thai text)
- **MakHamTTS / FastThaiG2P JS G2P** — Apache-2.0. Files
  `g2p.js`, `normalizer.js`, `tokenizer.js`, `dict.json` are vendored under
  `docs/vendor/makham-g2p/` from https://github.com/wannaphong/MakHamTTS/tree/main/webdemo
  (which ports FastThaiG2P, https://github.com/awslabs/FastThaiG2P). Loaded locally on
  demand for typed Thai text; the 62k dictionary is ~3.1 MB.
  Postcodes are digit-spaced before G2P (`10330` → `1 0 3 3 0`) so they read digit-by-digit.
  Email is read letter-by-letter; common domain words like `com` are mapped by the
  normalizer.
- **onnxruntime-web 1.20.1** — MIT — loaded from jsDelivr for in-browser WASM inference.
- **ONNX** graph exported from the clean v2 checkpoint with Chotu-TTS's streaming exporter.
  Browser demo uses the FP32 ONNX (3.69 MB). int8-min (0.99 MB) was tested but had worse
  ASR quality and is not shipped.
