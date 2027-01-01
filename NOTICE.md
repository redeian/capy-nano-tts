# NOTICE

Capy Nano TTS v0.3 — Copyright 2026 Chatchai Wangwiwattana / Mark Digital Academy.
Released under the Apache License 2.0 (see [LICENSE](LICENSE)). The components below keep their own licenses.
For the v0.2 files kept in the source repository, see [NOTICE-v0.2.md](https://github.com/redeian/capy-nano-tts/blob/main/NOTICE-v0.2.md).

## Included in the package, in modified form

| Component | Used for | License |
|---|---|---|
| [MakHamTTS](https://github.com/wannaphong/MakHamTTS) (PyThaiNLP, Wannaphong Phatthiyaphaibun) and [FastThaiG2P](https://github.com/awslabs/FastThaiG2P) (AWS Labs) | Thai dictionary, normalisation rules, word segmentation | Apache-2.0 |
| [misaki](https://github.com/hexgrad/misaki) (hexgrad) and [misaki-js](https://github.com/CrealikaCom/misaki-js) (Crealika) | English dictionary, reading rules, part-of-speech weights | Apache-2.0 |

Changes: dictionaries corrected, extended and repacked; rules rewritten; tagger pruned. A letter-to-sound network, trained on these dictionaries, is new.

## Models the weights derive from

| Model | Role | License |
|---|---|---|
| [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) (OpenBMB) | generated the training speech | Apache-2.0 |
| [Chotu-TTS v0.3](https://github.com/KingNish24/chotu-tts) (KingNish) | original initial weights and training code | Apache-2.0 |
| [MakHamTTS](https://huggingface.co/pythainlp/MakHamTTS), [MaFaiTTS-v1](https://huggingface.co/pythainlp/MaFaiTTS-v1) (PyThaiNLP), [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) (hexgrad) | generated speech for the earlier versions this model was initialised from | Apache-2.0 |

None of these models is redistributed here.

## Training texts

The texts are not redistributed.

- **MakHamTTS-dataset**, PyThaiNLP, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). https://huggingface.co/datasets/pythainlp/MakHamTTS-dataset. Selected and normalised.
- **Thai NER 2.2**, Wannaphong Phatthiyaphaibun (2024), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). https://doi.org/10.5281/zenodo.10795907. Text only, cut into phrases.
- **GSM8K**, OpenAI, MIT License, Copyright (c) 2021 OpenAI. https://github.com/openai/grade-school-math. Single sentences from the questions.

## Used elsewhere

The demo page loads Bricolage Grotesque, IBM Plex Sans Thai and JetBrains Mono from Google Fonts (SIL OFL 1.1). Pruksa-Stream and Whisper large-v3-turbo were used for evaluation only.

This project is independent and is not endorsed by the authors listed above.
