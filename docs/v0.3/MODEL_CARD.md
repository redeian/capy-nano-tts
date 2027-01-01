# Model card: Capy Nano TTS v0.3

## Model details

- **Task:** Thai and English text-to-speech, including sentences that mix both
- **Developer:** Asst. Prof. Chatchai Wangwiwattana, Ph.D. (ผศ. ดร.ชัชชัย หวังวิวัฒนา), University of the Thai Chamber of Commerce and Mark Digital Academy
- **Version and date:** 0.3.0; first published 30 December 2026, release package 1 January 2027
- **Size:** 646,997 parameters; 724,360 bytes in int8 (one scale per matrix row)
- **Output:** 24 kHz mono, two voices (`female`, `male`)
- **License:** Apache-2.0

## Architecture

| Stage | Description | Size |
|---|---|---|
| Text front end | normaliser, dictionaries, letter-to-sound network, pause planner | rules and 1.2 MB of data |
| Acoustic predictor | causal attention over phonemes and then 12.5 ms frames, with layers reused in four loops; predicts durations and acoustic features | 257,353 parameters |
| Vocoder | convolutional network that shapes a continuous-pitch pulse wave and noise with 1024-sample filters | 389,644 parameters |

Both networks stream: attention windows are bounded, so memory does not grow with text length and sound starts before the sentence is finished.

## Intended use

Announcements, queue calls, notifications, kiosks, assistive reading, and offline or privacy-sensitive applications.

**Out of scope:** impersonating a person, fraud, disinformation, or presenting the output as a human recording. Tell listeners that the voice is synthetic. Do not rely on it alone for emergency or medical information.

## Training data

All training audio is synthetic. It was generated with [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) (Apache-2.0) in two voices designed from written descriptions; no recording of a real person was used as a reference. The set has 10,720 clips; the main part is 9,956 clips (8.9 hours).

| Source of the texts | Sentences prepared | License |
|---|---|---|
| Written or templated for this project | about 5,000 | Apache-2.0 |
| [GSM8K](https://github.com/openai/grade-school-math) (English) | 2,200 | MIT |
| [MakHamTTS-dataset](https://huggingface.co/datasets/pythainlp/MakHamTTS-dataset) (Thai) | 1,801 | CC-BY-4.0 |
| [ThaiNER 2.2](https://doi.org/10.5281/zenodo.10795907) (Thai) | 1,573 | CC-BY-3.0 |

## Training

The model was trained for 40,000 steps at batch size 16 on one Tesla T4 GPU, with feature, duration, multi-resolution spectral and adversarial losses. It was initialised from earlier Capy Nano models, which descend from [Chotu-TTS v0.3](https://github.com/KingNish24/chotu-tts); the vocoder's synthesis stage is new. Phoneme timings came from an aligner trained for this project. Training code is not part of this release.

## Evaluation

**Protocol.** 217 sentences (46 Thai, 95 mixed, 76 English), none of which is a training sentence of v0.3 (twelve short English items, seven single words and five longer phrases, occur inside training sentences; without them the English WER is 3.01%), each spoken by both voices through each version's own published text front end. The audio is transcribed by a speech recogniser and compared with the input: character error rate (CER) with Pruksa-Stream for Thai and mixed text, word error rate (WER) with Whisper large-v3-turbo for English. Intervals are 95% paired bootstrap intervals over sentences.

| | v0.2.2 | v0.3 | Difference |
|---|---|---|---|
| Thai, CER | 4.2% | **2.7%** | −1.5 points [−2.8, −0.4] |
| Mixed Thai and English, CER | 19.5% | **11.9%** | −7.6 points [−10.3, −5.3] |
| English, WER | 22.9% | **3.1%** | −19.8 points [−26.3, −13.7] |

**Speed and size.** Ten sentences, three runs each, one thread, Chromium 156 on an Apple M4.

| | v0.2.2 | v0.3 |
|---|---|---|
| Speed (median) | 91× real time | 89× real time |
| First audio (median, model loaded) | 8.2 ms | 5.2 ms |
| Model file | 3.69 MB | 0.72 MB |
| Full download for Thai and English (gzip) | 12.4 MB | 1.9 MB |

The v0.2.2 timings exclude its text processing; the v0.3 timings include it.

**Limits of this evaluation.** Recogniser error is a proxy for intelligibility, not for naturalness, and includes the recogniser's own mistakes and spelling choices, mostly in mixed text. No formal listening test has been run. Part of the gain comes from the front end, which was developed with some of these sentence types in view. Phones and low-power boards have not been measured.

## Limitations

- Rare names, abbreviations and unusual spellings can be misread. On words held out of its dictionaries, the letter-to-sound network reads about 80% of Thai and 67% of English words exactly.
- Speaking style is neutral; there is no control of emotion and no voice cloning.
- Pause placement follows the teacher's habits and is one of several natural choices.
- English follows American pronunciation.

## Citation

```bibtex
@software{wangwiwattana_capy_nano_tts_2026,
  author  = {Wangwiwattana, Chatchai},
  title   = {Capy Nano TTS: a small Thai and English text-to-speech model},
  year    = {2026},
  version = {0.3.0},
  url     = {https://github.com/redeian/capy-nano-tts},
  license = {Apache-2.0}
}
```
