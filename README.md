# Capy Nano TTS

A small Thai and English text-to-speech model that runs on the CPU, in the browser or in Node.js, with no dependencies.

โมเดลเปลี่ยนข้อความเป็นเสียงพูดภาษาไทยและอังกฤษขนาด 0.72 MB ทำงานบน CPU ในเบราว์เซอร์หรือ Node.js ไม่ต้องติดตั้งไลบรารีอื่น ใช้ฟรีทั้งงานส่วนตัวและเชิงพาณิชย์ หากนำไปใช้ในงานวิจัยหรือเผยแพร่ต่อ โปรด[อ้างอิง](#citation)

[**ลองใช้ในเบราว์เซอร์ / Live demo**](https://redeian.github.io/capy-nano-tts/) · [**ดาวน์โหลด / Download v0.3.0**](https://github.com/redeian/capy-nano-tts/releases/tag/v0.3.0) · [Model card](MODEL_CARD.md) · [v0.2.2 vs v0.3](https://redeian.github.io/capy-nano-tts/#compare) · [Releases](https://github.com/redeian/capy-nano-tts/releases)

![Capy Nano TTS v0.3](docs/assets/hero-banner.jpg)

| | v0.3 |
|---|---|
| Parameters | 646,997 |
| Model file | 0.72 MB (int8) |
| Full download, Thai and English | 1.9 MB (model, text front end and engine, gzip) |
| Speed in the browser | 89× real time (Apple M4, one thread) |
| Voices | `female`, `male`, 24 kHz |
| License | Apache-2.0 |

## Quick start

Download and unzip [capy-nano-tts-v0.3.0.zip](https://github.com/redeian/capy-nano-tts/releases/download/v0.3.0/capy-nano-tts-v0.3.0.zip). Then, with Node.js 18 or newer, in the unzipped folder:

```bash
node capy/cli.js "สวัสดีค่ะ ยินดีต้อนรับสู่ Bangkok" hello.wav --voice female
```

JavaScript, in Node.js or in a web page served over HTTP:

```js
import { CapyTTS, toWav } from "./capy/index.js";

const tts = await CapyTTS.load(new URL("./capy/", import.meta.url));
const audio = tts.speak("ประชุม Zoom ตอน 10 โมงนะคะ", { voice: "female", speed: 1 }); // Float32Array, 24 kHz
const wav = toWav(audio);                                                              // ArrayBuffer

tts.stream("ข้อความยาว ๆ", { voice: "male" }, (samples) => play(samples)); // pieces as soon as they are ready
```

In a web page, use `capy/worker.js` to keep the page responsive; [docs/app-v03.js](docs/app-v03.js) shows how.
To run the demo offline: `python3 docs/serve.py`.

## What is in the package

| Part | File | Purpose |
|---|---|---|
| Normaliser | `normalize.js`, `numbers-en.js` | numbers, prices, dates, times, phone numbers, OTP codes |
| Word reading | `thai.js`, `english.js`, `lexicon.js` | dictionaries, plus a small network for names and new words |
| Pause planner | `pauses.js` | where to pause and for how long, from context |
| Engine | `engine.js` | streaming inference in WebAssembly SIMD, with a plain JavaScript fallback |
| Data | `model.bin`, `text.bin.gz` | speech model and text data |

`npm test` runs the tests. After changing `capy/`, `npm run site` copies it to the demo page.

## Limitations

Two fixed voices and no voice cloning. Rare names and unusual spellings can be misread. See the [model card](MODEL_CARD.md) for the evaluation and its limits.

## Citation

If you use Capy Nano TTS in research, a product or a derived model, please cite it:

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

GitHub's "Cite this repository" button gives the same reference from [CITATION.cff](CITATION.cff).

## Earlier versions

Versions 0.2 to 0.2.5 are on the [releases page](https://github.com/redeian/capy-nano-tts/releases). The files in `model/`, `docs/model/` and `docs/vendor/` and the `V02x` documents in the source repository belong to them; their notices are in [NOTICE-v0.2.md](https://github.com/redeian/capy-nano-tts/blob/main/NOTICE-v0.2.md).

## License and credits

Apache-2.0. The training texts include CC-BY material that requires attribution; see [NOTICE.md](NOTICE.md).

Created by [Asst. Prof. Chatchai Wangwiwattana, Ph.D.](https://redeian.github.io/capy-nano-tts/about.html) (ผศ. ดร.ชัชชัย หวังวิวัฒนา), University of the Thai Chamber of Commerce (มหาวิทยาลัยหอการค้าไทย) and [Mark Digital Academy](https://markdigitalacademy.com).
