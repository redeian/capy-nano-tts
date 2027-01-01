# Changelog

## 0.3.0 — 2026-12-30

Web demo and model files published on 30 December 2026; release package on 1 January 2027.

- New voices, trained on one bilingual teacher, so Thai and English are spoken by the same voice within a sentence.
- New vocoder with continuous pitch; 646,997 parameters in total (v0.2.2: 806,015).
- Pauses are planned from context, with varying lengths.
- New text front end and streaming engine in plain JavaScript and WebAssembly. ONNX Runtime and misaki-js are no longer needed.
- New API (`capy/index.js`) and command-line tool. The ONNX files and phoneme ids of v0.2 are not compatible with v0.3.

## Earlier versions

See the [releases page](https://github.com/redeian/capy-nano-tts/releases) for v0.2 to v0.2.5.
