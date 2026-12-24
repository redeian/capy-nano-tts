# Capy Nano TTS



![Mark Digital Academy](docs/assets/markdigital-logo.png)

**โครงการจาก [Mark Digital Academy](https://markdigitalacademy.com)**

**v0.2 clean baseline · v0.2.3 · clean license Apache‑2.0 · เสียงไทย 2 voices (หญิงใส / ชายหนุ่มใส)**

> **v0.2.2 = v0.2.1 code-switch weights + G2P fixes**: Thai `ๆ` word segmentation (repeat only the last word), guarded standalone Thai-transliteration lexicon (`iPhone` / `workout` / `Canva` / `Like`), and English code-switch G2P. Model weights and the held-out ASR metrics are unchanged from v0.2.1.
> **v0.2.3 — NVDA character echo:** complete Thai/Latin character-name G2P; a duration-head-only fine-tune (3,137 params, 300 steps, lr 1e-4) on 296 short clips; single 3.69 MB ONNX for all inputs. Details: [V023_NVDA.md](V023_NVDA.md).
> **v0.2.3 — proper-name/nickname G2P front-end update:** add a lazy TLTK pseudo-syllable OOV fallback for Thai names (standalone names, names in sentences, whitespace-separated segments). Normal text does not load the extra 2.7 MB gzip OOV data. Details: [V023_NAME_G2P.md](V023_NAME_G2P.md).


> **อัปเดต 2026-12-23 — Thai–English code-switch preview:** โมเดลในหน้านี้เพิ่มการอ่านคำอังกฤษปนไทยด้วย
> **misaki-js 0.2.0** (Apache-2.0) แทนการสะกดตัวอักษรทุกคำ; password/code เท่านั้นที่ยังอ่านเป็นตัวอักษร.
> ข้อมูลฝึก clean เพิ่ม 1,694 คลิป (847 prompt × 2 voices, 1.71 h) รวม 6,524 คลิป / 6.73 h.
> Held-out 58 prompt: CER 30.97% → **26.69%**; ชุดธรรมชาติ 20 prompt: 41.86% → **30.31%**;
> isolated English 30 คำ (Whisper-en proxy): weighted CER **22.85%**; Thai-10 14.75% → **12.52%**;
> contact 18.0% → **16.63%**. ยังไม่มี human MOS และอังกฤษยังไม่สมบูรณ์ทุกคำ —
> รายละเอียด/ข้อจำกัด: [CODESWITCH.md](CODESWITCH.md). ไฟล์รุ่นนี้เป็น **[Release v0.2.3](https://github.com/redeian/capy-nano-tts/releases/tag/v0.2.3)**.

![Capy Nano TTS v0.2 — 3.69 MB ONNX FP32 · 2 voices](docs/assets/hero-banner.jpg?v=20261223-7)

**806,015 พารามิเตอร์ · 3.6 MB PyTorch · 3.69 MB ONNX FP32 · 2 voices · Apache‑2.0**
สร้างมาเพื่ออุปกรณ์ที่ใช้ CPU — laptop, คอมพิวเตอร์เล็ก ๆ, บอร์ด Raspberry Pi-class ไม่ต้องใช้ GPU ไม่ต้องใช้คลาวด์

![Live demo](https://img.shields.io/badge/%E2%96%B6%20ลองใช้เลย-ในเบราว์เซอร์-ff6b35)
![Params](https://img.shields.io/badge/params-806%2C015-173f35)
![Size](https://img.shields.io/badge/checkpoint-3.6%20MB-b97745)
![ONNX](https://img.shields.io/badge/streaming%20ONNX%20FP32-3.69%20MB-173f35)
![Speed](https://img.shields.io/badge/CPU-205%C3%97%20contact%20median-173f35)
![License](https://img.shields.io/badge/license-Apache--2.0-3b82f6)

[**▶ ลองใช้ในเบราว์เซอร์ →**](https://redeian.github.io/capy-nano-tts/#voices)
หน้าเว็บรัน ONNX FP32 **3.69 MB** ในแท็บผ่าน WebAssembly

[**ดาวน์โหลด checkpoint →**](model/capy_nano_tts.pt) ·
[**ดาวน์โหลด ONNX →**](docs/model/capy_nano_tts_stream_fp32.onnx) ·
[**Release v0.2 →**](https://github.com/redeian/capy-nano-tts/releases/tag/v0.2)

## ทำไมต้อง Capy Nano v0.2?

- **clean license** — โมเดล, code, site, docs และ weights อยู่ภายใต้ **Apache‑2.0**; ใช้ Chotu‑TTS v0.3 (Apache‑2.0) เป็น base และ MakHamTTS Kokoro‑82M (Apache‑2.0) เป็น teacher; ข้อมูลข้อความฝึกจาก MakHamTTS-dataset (CC‑BY‑4.0, attribution required) และเทมเพลตของเราเอง 
- **เล็กมาก** — 806,015 พารามิเตอร์, **3.6 MB** PyTorch, **3.69 MB** streaming ONNX FP32
ขนาดใกล้เคียงภาพถ่ายหนึ่งรูปในมือถือ
- **เร็วมาก** — **205× contact median** (หญิง) บน Apple M4 CPU 4 thread;
**238×** Thai‑10 median (หญิง) / **182×** (ชาย); first chunk ≈ **4 ms**
- **ใช้งานได้ทุกที่** — CPU‑only ไม่ต้องใช้ GPU, API key หรือคลาวด์; ฝังใน laptop,
คอมเล็ก, จออัจฉริยะ, kiosk, หุ่นยนต์ หรือบอร์ด Raspberry Pi‑class ได้
- **2 voices: หญิงใส · ชายหนุ่มใส** — เลือกสลับได้ในเดโม; ข้อความตัวอย่างปรับสรรพนามหญิง/ชายให้อัตโนมัติ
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
| **Capy Nano TTS v0.2** | **806,015** | **3.6 MB PyTorch · 3.69 MB ONNX FP32** | **205×** CPU (contact) | 1×            |
| OmniVoice 0.6B         | 600,000,000 | 3.27 GB                                | 0.78× MPS              | ช้ากว่า ≈263× |


- **≈886× เล็กกว่า** OmniVoice 0.6B (ONNX 3.69 MB vs 3.27 GB)
- วิธีวัด Capy v0.2: streaming ONNX FP32, Apple M4 CPU 4 threads — contact held‑out 14 ข้อความ
(205× หญิง / 155× ชาย), Thai‑10 (238× / 182×)
- **ASR proxy CER (contact): หญิง 18.0% / ชาย 14.3%**; Thai‑10: 14.75% / 12.52%;
teacher MakHamTTS: 12.3% / 8.06%
- รายละเอียดทั้งหมด: [MODEL\_CARD.md](MODEL_CARD.md)

## ฟังเสียง

- [**ลองใช้สดในเบราว์เซอร์ →**](https://redeian.github.io/capy-nano-tts/#voices) — พิมพ์ไทย ≤200 ตัวอักษร หรือเลือกตัวอย่าง
- ตัวเลือกเสียงในเดโม: **หญิงใส**, **ชายหนุ่มใส**
- ตัวอย่างเสียงธุรกิจ:
[หญิงใส — เรียกคิว](docs/audio/voices/voice0_queue.mp3) ·
[ชายหนุ่มใส — เรียกคิว](docs/audio/voices/voice1_queue.mp3) ·
[หญิงใส — แชทลูกค้า](docs/audio/voices/voice0_chat.mp3) ·
[ชายหนุ่มใส — แชทลูกค้า](docs/audio/voices/voice1_chat.mp3) ·
[หญิงใส — นัดหมาย](docs/audio/voices/voice0_appointment.mp3) ·
[ชายหนุ่มใส — นัดหมาย](docs/audio/voices/voice1_appointment.mp3)



![หน้าเดโม Capy Nano TTS v0.2 แสดงช่องพิมพ์ข้อความและผลลัพธ์เสียง](docs/assets/live-preview.png)

## ดาวน์โหลด

- [PyTorch checkpoint, 3.62 MB](model/capy_nano_tts.pt) — 806,015 พารามิเตอร์, 2 voices
- [Streaming ONNX FP32, 3.69 MB](docs/model/capy_nano_tts_stream_fp32.onnx) — ตัวที่ใช้ในเดโม
- [Vocab](model/vocab.json) · [Model card](MODEL_CARD.md) · [References](REFERENCES.md) · [NOTICE](NOTICE.md)
- [GitHub Release v0.2](https://github.com/redeian/capy-nano-tts/releases/tag/v0.2)

เดโมในเบราว์เซอร์รองรับข้อความ **ไม่เกิน 200 ตัวอักษร** — ตัวอย่างใช้ phoneme ที่เตรียมไว้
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
  version = {0.2},
  url     = {https://github.com/redeian/capy-nano-tts},
  note    = {Apache-2.0}
}
```

[github.com/redeian](https://github.com/redeian) · [Live demo](https://redeian.github.io/capy-nano-tts/)
