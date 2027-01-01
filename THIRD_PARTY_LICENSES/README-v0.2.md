# Third-party licenses and provenance (Capy Nano TTS v0.2)

The Capy Nano TTS v0.2 release itself (code, site, docs, PyTorch weights, ONNX) is
**Apache-2.0** (`../LICENSE`). Third-party components remain under their own licenses:

| Component | Use | License | Distribution |
|---|---|---|---|
| Chotu-TTS v0.3 (KingNish) | student base | Apache-2.0 | not bundled separately; weights are a fine-tune |
| MakHamTTS Kokoro-82M (PyThaiNLP) | teacher + browser G2P source | Apache-2.0 | G2P JS vendored; teacher weights not shipped |
| MakHamTTS-dataset (PyThaiNLP) | training text (1,077 filtered prompts) | **CC-BY-4.0** (attribution required) | dataset not redistributed; attribution in ../NOTICE-v0.2.md |
| Kokoro-82M (hexgrad) | architecture base of MakHamTTS | Apache-2.0 | not bundled separately |
| MaFaiTTS-v1 (PyThaiNLP) | E13 teacher model; used to synthesize 296 clips x5 | Apache-2.0 (model card: free for commercial use) | model outputs only; model weights not shipped; MaFaiTTS-v1-dataset was not used directly |
| FastThaiG2P (AWS Labs) | Thai G2P/normalization | Apache-2.0 | JS port vendored under docs/vendor/makham-g2p/ |
| misaki-js 0.2.0 (Crealika; port of hexgrad/misaki) | English G2P for code-switch text | Apache-2.0 | loaded from jsDelivr on demand (not bundled) |
| ONNX Runtime Web 1.20.1 | browser inference runtime | MIT | loaded from jsDelivr (not bundled) |
| Google Fonts: Bricolage Grotesque, IBM Plex Sans Thai, JetBrains Mono | site typography | SIL OFL 1.1 | loaded from fonts.googleapis.com (not bundled) |
| Whisper large-v3-turbo (MLX) / SpeechMOS UTMOS22 | evaluation proxies only | per their own terms | not shipped |
| Mark Digital Academy logo/brand | site branding | owner-provided; with permission | site assets |

The CC-BY-4.0 legal text is in `CC-BY-4.0.txt`; Apache-2.0 is in `../LICENSE` and the vendored
copy at `../docs/vendor/makham-g2p/LICENSE`. The dataset attribution is in `../NOTICE-v0.2.md`.

**v0.2.4/v0.2.5 license note:** E13 audio was generated with the Apache-2.0 **MaFaiTTS-v1 model**; the `pythainlp/MaFaiTTS-v1-dataset` (CC-BY-SA-4.0) was **not used directly**. The only training-text dataset attribution is MakHamTTS-dataset (CC-BY-4.0). Model bases/teachers (Chotu-TTS v0.3, MakHamTTS, MaFaiTTS-v1) are Apache-2.0. This is a provenance assessment, not legal advice.

## Can everything literally become Apache-2.0?

- **Our own release** (code, site, docs, weights, ONNX): yes — currently Apache-2.0.
- **Third-party licenses cannot be relicensed by this project.** In particular:
  - MakHamTTS-dataset is **CC-BY-4.0**, not Apache. It permits commercial use with attribution.
    The dataset text is not in the repo; model weights are ours under Apache-2.0, with
    attribution in NOTICE-v0.2.md. For a strictly **Apache-only training-data provenance**,
    retrain without this dataset (only our own or Apache/CC0 text), which needs more data.
  - ONNX Runtime Web is MIT, OFL fonts are used via Google Fonts, and Whisper/UTMOS are
    evaluation-only. These are permissive/commercial-friendly, but not Apache-2.0.
- For a strictly all-Apache distribution: retain our Apache license, keep the license/notice
  texts for third-party components, or replace the non-Apache inputs (dataset, fonts/runtime)
  where feasible. Removing third-party copyright notices or relabeling their files as Apache
  is not permitted.
