# Capy Nano TTS



![Mark Digital Academy](docs/assets/markdigital-logo.png)

**โครงการจาก [Mark Digital Academy](https://markdigitalacademy.com)**

> **กำลังทดสอบ v0.3:** เว็บเดโมใช้ v0.3 แล้ว ตัวอย่างเสียงในหน้านี้จึงเป็น v0.3 ส่วนไฟล์ดาวน์โหลดและรายละเอียดด้านล่างยังเป็น v0.2.5 ([รายละเอียดโมเดล v0.3](docs/v0.3/MODEL_CARD.md) · [ช่วยฟังและประเมินเสียง](https://redeian.github.io/capy-nano-tts/listen/))

**v0.2.5 · 0.99 MB ONNX INT8_MIN · clean license Apache‑2.0 · เสียงไทย 2 voices (ชายหนุ่มใส — ค่าเริ่มต้น / หญิงใส)**

> **v0.2.5 — B3 female HF -8 dB vocoder fine-tune + INT8_MIN (2026-12-29):** default web demo and model use `docs/model/capy_nano_tts_stream_int8_min_perrow.onnx` (**992,441 bytes**, SHA-256 `4e7fd0e3…`, **804,671 params** in the 2-voice export). The predictor is frozen; only the vocoder was fine-tuned for clarity, with no Vocos/Mini-Vocos, no distillation and no new runtime dependency. The file is the standard exporter **INT8_MIN** hybrid; the `_perrow` filename is retained for v0.2.4 compatibility. The website default voice is **ชายหนุ่มใส (`clean_male`)**; หญิงใส remains selectable. The file needs **`chunk_init=36`** (then +8 per step; 8-phoneme lookahead) to preserve quality. **Download the complete package** [v0.2.5 release](https://github.com/redeian/capy-nano-tts/releases/tag/v0.2.5) — model + voices + vocab + dependencies + offline demo + guides. Details: [V025_B3_HF.md](V025_B3_HF.md). No full v0.2.4 benchmark re-run, no formal human MOS; v0.2.5 has a small 16-prompt held-out + 3-long prompt ASR proxy and informal owner listening.
> **v0.2.4 history:** 0.99 MB per-row INT8 E13 MaFai warm-start step49000 model (993,217 bytes) — see [V024_INT8_PERROW.md](V024_INT8_PERROW.md).
> **v0.2.3 history:** NVDA character echo + proper-name G2P (3.69 MB FP32) — see [V023_NVDA.md](V023_NVDA.md), [V023_NAME_G2P.md](V023_NAME_G2P.md); remains archived in [release v0.2.3](https://github.com/redeian/capy-nano-tts/releases/tag/v0.2.3).

![Capy Nano TTS v0.2.5 — 0.99 MB ONNX INT8_MIN · 2 voices](docs/assets/hero-banner-v025.jpg)

**804,671 พารามิเตอร์ · 0.99 MB ONNX INT8_MIN · 2 voices · Apache‑2.0**
สร้างมาเพื่ออุปกรณ์ที่ใช้ CPU — laptop, คอมพิวเตอร์เล็ก ๆ, บอร์ด Raspberry Pi-class ไม่ต้องใช้ GPU ไม่ต้องใช้คลาวด์

![Live demo](https://img.shields.io/badge/%E2%96%B6%20ลองใช้เลย-ในเบราว์เซอร์-ff6b35)
![Params](https://img.shields.io/badge/params-804%2C671-173f35)
![Size](https://img.shields.io/badge/ONNX%20INT8-0.99%20MB-b97745)
![ONNX](https://img.shields.io/badge/streaming%20ONNX%20INT8-0.99%20MB-173f35)
![Speed](https://img.shields.io/badge/CPU-205%C3%97%20contact%20median-173f35)
![License](https://img.shields.io/badge/license-Apache--2.0-3b82f6)

[**▶ ลองใช้ในเบราว์เซอร์ →**](https://redeian.github.io/capy-nano-tts/#voices)
หน้าเว็บรัน ONNX INT8_MIN **0.99 MB** ในแท็บผ่าน WebAssembly

[**ดาวน์โหลดแพ็กเกจครบชุด v0.2.5 (0.99 MB model + dependencies + demo + คู่มือ) →**](https://github.com/redeian/capy-nano-tts/releases/download/v0.2.5/capy-nano-tts-v0.2.5-0.99MB.zip) ·
[**ONNX 0.99 MB →**](docs/model/capy_nano_tts_stream_int8_min_perrow.onnx) ·
[**Release v0.2.5 →**](https://github.com/redeian/capy-nano-tts/releases/tag/v0.2.5)

## ทำไมต้อง Capy Nano v0.2?

- **clean license** — โมเดล, code, site, docs และ weights อยู่ภายใต้ **Apache‑2.0**; ใช้ Chotu‑TTS v0.3 (Apache‑2.0) เป็น base, MakHamTTS Kokoro‑82M (Apache‑2.0) เป็น teacher หลัก; ข้อมูล E13 เพิ่มจาก MaFaiTTS-v1 (Apache‑2.0; ใช้ model outputs ไม่ได้ใช้ dataset โดยตรง); ข้อมูลข้อความฝึกจาก MakHamTTS-dataset (CC‑BY‑4.0, attribution required) และเทมเพลตของเราเอง
- **เล็กมาก** — 804,671 พารามิเตอร์, **0.99 MB** streaming ONNX INT8_MIN
ขนาดใกล้เคียงภาพถ่ายหนึ่งรูปในมือถือ
- **เร็วมาก** — **205× contact median** (หญิง, v0.2.4 benchmark) บน Apple M4 CPU 4 thread;
**238×** Thai‑10 median (หญิง) / **182×** (ชาย); first chunk ≈ **4 ms**
- **ใช้งานได้ทุกที่** — CPU‑only ไม่ต้องใช้ GPU, API key หรือคลาวด์; ฝังใน laptop,
คอมเล็ก, จออัจฉริยะ, kiosk, หุ่นยนต์ หรือบอร์ด Raspberry Pi‑class ได้
- **2 voices: ชายหนุ่มใส (ค่าเริ่มต้น) · หญิงใส** — เลือกสลับได้ในเดโม; ข้อความตัวอย่างปรับสรรพนามหญิง/ชายให้อัตโนมัติ
- **คุณภาพ “พอใช้ ฟังรู้เรื่อง”** — โมเดลนี้เน้นขนาด ความเร็ว และการใช้งานในเครื่อง ไม่ใช่เสียงระดับสตูดิโอ

## เอาไปใช้ทำอะไรได้บ้าง

> **ทุกเคสด้านล่างมีเสียงจริงให้ลองในเดโม** — กดปุ่ม 🔊 ในแต่ละการ์ดของหน้าเว็บเพื่อฟังเสียงหญิงใส/ชายหนุ่มใสได้ทันที

เน้น **ข้อความสั้น ๆ ที่ธุรกิจ SME ใช้บ่อย** และใช้เป็นตัวอย่างทดลองในเดโม

- **ร้านอาหาร/คาเฟ่ — เรียกคิวและแจ้งออเดอร์** — “คิวที่ 42 กรุณามาที่ช่อง 3 ค่ะ”, “อาหารของคุณพร้อมแล้วค่ะ”
- **ไลฟ์ขายของ/ร้านออนไลน์** — “สินค้ารุ่นนี้เหลือชิ้นสุดท้ายแล้วนะคะ สนใจกดสั่งซื้อได้เลยค่ะ”
- **แชทบอท/บริการลูกค้า** — “ได้รับข้อความแล้วค่ะ เดี๋ยวทีมงานจะติดต่อกลับภายในห้านาทีนะคะ”
- **คลินิก/ร้านเสริมสวย — นัดหมาย** — “พรุ่งนี้คุณมีนัดกับคุณหมอเวลาสิบโมงเช้านะคะ”
- **ร้านค้าปลีก — โปรโมชั่น** — “วันนี้มีโปรโมชั่นพิเศษสำหรับลูกค้าทุกคนนะคะ”
- **คีออส/โรงแรม/เมนู** — “สวัสดีค่ะ วันนี้เรามีกาแฟเย็นและขนมอบสดใหม่นะคะ”
- **ร้านซ่อม/บริการหลังการขาย** — “รถของคุณซ่อมเสร็จแล้วค่ะ กรุณารับรถได้เลยนะคะ”
- **อุปกรณ์ฝังตัว/IoT/หุ่นยนต์** — “อุปกรณ์พร้อมใช้งานแล้วค่ะ อุณหภูมิปัจจุบัน 25 องศาเซลเซียส”
- **ในเบราว์เซอร์** — พิมพ์ข้อความแล้วฟังได้เลยภายในหน้า ไม่อัปโหลดข้อมูล ไม่ใช้คลาวด์ ไม่มีค่าใช้จ่าย

## ขนาดและความเร็ว


| โมเดล                  | พารามิเตอร์ | ไฟล์โมเดล                              | RTF (มัธยฐาน) ↑        | เทียบกับ Capy |
| ---------------------- | -----------: | --------------------------------------: | ----------------------: | -------------: |
| **Capy Nano TTS v0.2** | **804,671** | **0.99 MB ONNX INT8_MIN** | **205×** CPU (contact) | 1×            |
| OmniVoice 0.6B         | 600,000,000 | 3.27 GB                                | 0.78× MPS              | ช้ากว่า ≈263× |


- **≈3,300× เล็กกว่า** OmniVoice 0.6B (ONNX 0.99 MB vs 3.27 GB)
- วิธีวัด Capy v0.2: streaming ONNX INT8_MIN (chunk_init=36), Apple M4 CPU 4 threads — contact held‑out 14 ข้อความ
(205× หญิง / 155× ชาย), Thai‑10 (238× / 182×)
- **ASR proxy CER (contact): หญิง 18.0% / ชาย 14.3%**; Thai‑10: 14.75% / 12.52%;
teacher MakHamTTS: 12.3% / 8.06%
- ตัวเลขความเร็วและ contact/Thai‑10 ด้านบนเป็น **v0.2.4 baseline**; v0.2.5 ยังไม่ได้ re-benchmark ชุดนี้ — v0.2.5 วัด held-out 16 + long 3 ตาม [V025_B3_HF.md](V025_B3_HF.md)
- รายละเอียดทั้งหมด: [MODEL\_CARD.md](MODEL_CARD.md)

## ฟังเสียง

- [**ลองใช้สดในเบราว์เซอร์ →**](https://redeian.github.io/capy-nano-tts/#voices) — พิมพ์ไทย ≤2,000 ตัวอักษร หรือเลือกตัวอย่าง
- ตัวเลือกเสียงในเดโม: **ชายหนุ่มใส (ค่าเริ่มต้น)**, **หญิงใส**
- ตัวอย่างเสียงธุรกิจ:
[ชายหนุ่มใส — เรียกคิว](docs/audio/voices/voice1_queue.mp3) ·
[หญิงใส — เรียกคิว](docs/audio/voices/voice0_queue.mp3) ·
[ชายหนุ่มใส — แชทลูกค้า](docs/audio/voices/voice1_chat.mp3) ·
[หญิงใส — แชทลูกค้า](docs/audio/voices/voice0_chat.mp3) ·
[ชายหนุ่มใส — นัดหมาย](docs/audio/voices/voice1_appointment.mp3) ·
[หญิงใส — นัดหมาย](docs/audio/voices/voice0_appointment.mp3)



![หน้าเดโม Capy Nano TTS v0.2 แสดงช่องพิมพ์ข้อความและผลลัพธ์เสียง](docs/assets/live-preview.png)

## ดาวน์โหลด

- [**แพ็กเกจครบชุด v0.2.5**](https://github.com/redeian/capy-nano-tts/releases/download/v0.2.5/capy-nano-tts-v0.2.5-0.99MB.zip) — model 0.99 MB + voices + vocab + G2P + ORT Web + offline demo + คู่มือ
- [Streaming ONNX INT8_MIN, 0.99 MB](docs/model/capy_nano_tts_stream_int8_min_perrow.onnx) — ตัวที่ใช้ในเดโม
- [Vocab](model/vocab.json) · [Model card](MODEL_CARD.md) · [References](REFERENCES.md) · [NOTICE](NOTICE.md)
- [GitHub Release v0.2.5](https://github.com/redeian/capy-nano-tts/releases/tag/v0.2.5)

เดโมในเบราว์เซอร์รองรับข้อความ **ไม่เกิน 2,000 ตัวอักษร** — ตัวอย่างใช้ phoneme ที่เตรียมไว้
ส่วนข้อความที่พิมพ์จะโหลดตัวอ่านไทย **FastThaiG2P** และ (เมื่อมีอังกฤษ) ตัวอ่านอังกฤษ **misaki-js 0.2.0**
ตอนใช้งานครั้งแรก; คำอังกฤษทั่วไปอ่านแบบคำ ยกเว้น password/code ที่อ่านทีละตัวอักษร

## สัญญาอนุญาต

**Apache‑2.0** — ดู [LICENSE](LICENSE) และ [NOTICE.md](NOTICE.md) ข้อมูลข้อความฝึกจาก
MakHamTTS‑dataset อยู่ภายใต้ **CC‑BY‑4.0**; งานของบุคคลที่สามอื่น ๆ
ยังคงอยู่ภายใต้สัญญาอนุญาตของแต่ละโครงการ (ดู [THIRD\_PARTY\_LICENSES/README.md](THIRD_PARTY_LICENSES/README.md) และ [REFERENCES.md](REFERENCES.md))

## เครดิตและการอ้างอิง

สร้างโดย **Chatchai Wangwiwattana** / Mark Digital Academy
ขอบคุณ KingNish / Chotu‑TTS, PyThaiNLP / MakHamTTS, Kokoro‑82M, FastThaiG2P,
Whisper (Radford et al.), SpeechMOS/UTMOS และ ONNX Runtime Web
ลิงก์และหมายเหตุทั้งหมด: [REFERENCES.md](REFERENCES.md) · [NOTICE.md](NOTICE.md)

```bibtex
@software{wangwiwattana_capy_nano_tts_2026,
  author  = {Wangwiwattana, Chatchai},
  title   = {Capy Nano TTS: a 0.8M-parameter Thai-first text-to-speech model},
  year    = {2026},
  version = {0.2.5},
  url     = {https://github.com/redeian/capy-nano-tts},
  note    = {Apache-2.0}
}
```

[github.com/redeian](https://github.com/redeian) · [Live demo](https://redeian.github.io/capy-nano-tts/)
