# Capy Nano TTS — Approach 2 Teacher Replacement Pipeline (`training_v2/`)

ไปป์ไลน์แบบ **Clean License (Apache-2.0 ล้วนสำหรับตัวโมเดล/เสียงสังเคราะห์)** สำหรับแก้คอขวดความคมชัดทั้ง **ภาษาไทย** และ **ภาษาอังกฤษ / Code-Switching** ของ Capy Nano TTS โดย **เปลี่ยน Teacher จาก MakHamTTS (Kokoro-82M Thai, UTMOS 3.47)** ไปใช้ **Apache-2.0 Bilingual Foundation TTS ปี 2026** ที่มีเสียงคมระดับสตูดิโอ (48 kHz / 24 kHz) และพูดไทยปนอังกฤษได้ใน **เสียงเดียวกัน 100%** (ไม่ต้องตัดต่อ) พร้อม Best-of-K CTC/Acoustic Filtering (`arXiv:2609.03502`), Clean-License Forced Alignment, และสูตรเทรน **Stage 3 E2E Vocoder 20,000 steps** (แทน 2,000 steps เดิม)

> **สำคัญ:** ไฟล์ใน `training_v2/` ไม่ได้แก้ไขไฟล์ที่ปล่อยใช้งานแล้วใน `docs/`, `model/`, `README.md` เมื่อฝึกและฟังเทียบผ่านแล้วค่อยคัดลอก ONNX + voice bins ไปแทนที่ในรุ่นถัดไป

---

## เปิดรันบน Google Colab (จากมือถือได้ทันที)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/redeian/capy-nano-tts/blob/feat/approach2-teacher-pipeline/training_v2/capy_approach2_colab.ipynb)

ลิงก์โดยตรง: https://colab.research.google.com/github/redeian/capy-nano-tts/blob/feat/approach2-teacher-pipeline/training_v2/capy_approach2_colab.ipynb

1. แตะเปิดลิงก์ด้านบน → **Runtime → Change runtime type → GPU (`L4 24 GB` แนะนำ หรือ `T4 16 GB` สำหรับ `voxcpm2_only`)**
2. กด **Runtime → Run all** (ค่าเริ่มต้นจะทำเฉพาะเตรียมเสียงต้นแบบ + A/B Benchmark และหยุดให้ฟังเทียบใน Cell 6 ก่อน ไม่กิน Compute Units ฟรี)
3. เลื่อนลงฟังเทียบ **VoxCPM2 vs MOSS-TTS-Local-v1.5** บนมือถือ แล้วค่อยเปิด `RUN_BULK_GENERATION` / `RUN_TRAINING` ใน Cell 7–8

---

## 1. License Audit (สำคัญสำหรับ Apache-2.0)

| Component | ตัวเลือกที่แนะนำ | License | สถานะ |
| --- | --- | --- | --- |
| **Teacher (ตัวเลือก A — แนะนำสุดสำหรับ 48 kHz)** | `openbmb/VoxCPM2` (2B, 30 langs incl. `th`+`en`, 48 kHz) | **Apache-2.0** | ใช้ได้เชิงพาณิชย์ |
| **Teacher (ตัวเลือก B — แนะนำถ้าเน้นคุม Thai lang tag)** | `OpenMOSS-Team/MOSS-TTS-v1.5` (8B, 24 kHz) / `MOSS-TTS-Local-Transformer-v1.5` (4B, 48 kHz stereo) | **Apache-2.0** | ใช้ได้เชิงพาณิชย์ |
| **Voice Design** | `VoxCPM2` Voice Design / `MOSS-VoiceGenerator` (1.7B) / เสียงอัดเองที่มีสิทธิ์ | **Apache-2.0** | ใช้ได้เชิงพาณิชย์ |
| **Thai G2P & Vocab** | `docs/vendor/makham-g2p/` + `model/vocab.json` (115 symbols, 179 slots) | **Apache-2.0** (TLTK OOV BSD-3) | ตรงกับ browser runtime 100% |
| **English G2P** | `misaki-js` 0.2.0 (`--en-g2p misaki` หรือ `--en-cache`) | **Apache-2.0** | ตรงกับ browser runtime |
| **Forced Aligner** | **Montreal Forced Aligner (`mfa train` from scratch)** | **MIT** | สะอาด 100% |
| **ASR Filter (filter-only)** | `Qwen/Qwen3-ASR-0.6B` (Apache-2.0), `facebook/wav2vec2-base-960h` (Apache-2.0), `faster-whisper` (MIT), `typhoon-ai/typhoon-whisper-large-v3-ctc` | ใช้คัดกรองข้อมูลเท่านั้น (ไม่ถูก ship) | ตรวจเงื่อนไขโมเดลที่เลือกอีกครั้ง |
| **Text Corpus (เมื่อขยายชุดใหญ่)** | ข้อความแต่งเอง + `MakHamTTS-dataset` (**CC-BY-4.0**, ใส่เครดิตใน `NOTICE.md`) + `Common Voice TH` (**CC0**) + `LibriTTS-R` (**CC-BY-4.0**) | สะอาด 100% | ระบุ attribution |
| **Student & Export** | `KingNish24/chotu-tts` v0.3 (806,015 params, 3.69 MB FP32 ONNX) | **Apache-2.0** | โครงสร้างเดิมเป๊ะ |

### ❌ โมเดลที่ไม่ควรนำมาใช้เป็น Teacher / Aligner (ผิดเงื่อนไข Apache-2.0)
- `k2-fsa/OmniVoice` weights → **CC-BY-NC** (ห้ามใช้เชิงพาณิชย์)
- `SWivid/F5-TTS` / `JTS-AI/JaiTTS-F5TTS` weights → **CC-BY-NC-4.0**
- `torchaudio MMS_FA` weights → **CC-BY-NC**
- `Plachtaa/seed-vc` → **GPL-3.0**
- `dubbing-ai/SiangTTS-VoxCPM2-Thai-LoRA` → **CC-BY-SA-4.0** (Share-Alike)

---

## 2. Hardware Matrix

| ขั้นตอน | NVIDIA T4 / RTX 3060 (12–16 GB) | RTX 3090 / 4090 / A100 (24–40 GB) | Apple M4 (16–32 GB) |
| --- | --- | --- | --- |
| `design_voices.py` (`voxcpm2`) | ✅ (8+ GB VRAM) | ✅ เร็วมาก | ⚠️ ช้า (MPS) |
| `generate_teacher.py` (`voxcpm2` 2B) | ✅ ~8–10 GB VRAM | ✅ แนะนำ (RTF ~0.13–0.3) | ⚠️ ช้า |
| `generate_teacher.py` (`moss_local_v15` 4B) | ✅ bf16 ~12–16 GB | ✅ แนะนำ | ❌ แนะนำใช้ GPU |
| `generate_teacher.py` (`moss_v15` 8B) | ⚠️ bf16 ~18–24 GB (ต้อง ≥24 GB) | ✅ แนะนำ | ❌ แนะนำใช้ GPU |
| `filter_audio.py` + `align_phonemes.py` | ✅ CPU/GPU | ✅ เร็วมาก | ✅ ดี |
| `extract_features_v2.py` | ✅ CPU 4–8 threads | ✅ เร็วมาก | ✅ ดี |
| `run_chotu_train.sh` (S1→S2→S2b→S3 20k) | ✅ เร็วมาก (ไม่กี่ชม.) | ✅ ~1–2 ชม. | ⚠️ CPU ได้แต่ S3 20k ช้า |

---

## 3. โครงสร้างไฟล์ใน `training_v2/`

- `requirements-pipeline.txt` / `requirements-voxcpm.txt` / `requirements-moss.txt` — แยก venv เพื่อกัน dependency conflict
- `g2p_bridge.mjs` — Node.js bridge ที่เรียกใช้ `docs/vendor/makham-g2p/g2p.js` + `tltk-oov.js` + `model/vocab.json` โดยตรง (รองรับ `--verify-presets`)
- `build_prompts.py` — สร้างชุด **`ab_bench_30.jsonl`** (10 TH + 10 CS คำยาก + 10 EN) และ **`starter_corpus.jsonl`** (~60% TH / 25% EN / 15% CS + short NVDA echo) และขยายได้ถึง 10k–15k ประโยค
- `design_voices.py` — ออกแบบหรือ ingest เสียงอ้างอิง `clean_female` / `clean_male` (48→24 kHz, -18 dBFS, HF ranking)
- `generate_teacher.py` — เจนเสียงแบบ resumable รองรับ `voxcpm2` (`ultimate`/`controllable`), `moss_v15`, `moss_local_v15`, และ `dry_run`
- `filter_audio.py` — Best-of-K quality filter (Acoustic + CTC/ASR + optional ECAPA speaker sim) พร้อมออก `retry_prompts.jsonl`
- `align_phonemes.py` — หา per-phoneme `durs_80hz` (`mfa` export/parse `.TextGrid` ทั้ง long/short หรือ `acoustic_heuristic`) บังคับ `sum(durs) == ceil(n_samples / 300)` ตรงกับ `chotu-tts/data/features.py`
- `extract_features_v2.py` — เรียก `chotu-tts/data/features.py` ตรง ๆ แต่ใช้ `ids` และ `durs_80hz` ของไทย/CS แทนของเดิมที่เป็นอังกฤษล้วน
- `verify_manifest.py` — ตรวจสอบ contract `.npz` / `.wav` / `ids` / `durs` ก่อนเทรน
- `run_chotu_train.sh` — สคริปต์เทรน S1 → S2 → S2b → **S3 E2E Vocoder 20,000 steps** → Export ONNX
- `capy_approach2_colab.ipynb` — 1-click Google Colab Notebook พร้อม Colab Forms และเครื่องเล่นเสียงเทียบ A/B บนมือถือ
- `tests/test_pipeline.py` — end-to-end smoke test (รันได้ทันทีบน CPU โดยไม่ต้องมี GPU)

---

## 4. ขั้นตอนรันจริง (ตั้งแต่ A/B Test จนได้ไฟล์ ONNX)

### ขั้นที่ 0: ตรวจ G2P bridge และติดตั้ง env
```bash
node training_v2/g2p_bridge.mjs --verify-presets

# Core pipeline venv
uv venv .venv-pipe --python 3.12
uv pip install --python .venv-pipe/bin/python -r training_v2/requirements-pipeline.txt

# Clone Chotu-TTS v0.3 (สำหรับ feature extractor + training + ONNX export)
git clone https://github.com/KingNish24/chotu-tts.git ../chotu-tts

# (Optional) ติดตั้ง misaki-js เพื่อให้คำอังกฤษใน g2p_bridge.mjs ตรงกับ browser 100%
npm install --no-save misaki-js@0.2.0
```

### ขั้นที่ 1: สร้างชุด Prompts + แปลง G2P IDs
```bash
.venv-pipe/bin/python training_v2/build_prompts.py --out-dir out/prompts

node training_v2/g2p_bridge.mjs \
  --input out/prompts/ab_bench_30.jsonl \
  --output out/prompts/ab_bench_30_g2p.jsonl \
  --en-g2p misaki

node training_v2/g2p_bridge.mjs \
  --input out/prompts/starter_corpus.jsonl \
  --output out/prompts/starter_corpus_g2p.jsonl \
  --en-g2p misaki
```

### ขั้นที่ 2: เตรียมเสียงต้นแบบ (`clean_female` / `clean_male`)
```bash
# ตัวเลือก A: ออกแบบเสียงใหม่ด้วย VoxCPM2 (Apache-2.0)
uv venv .venv-voxcpm --python 3.11
uv pip install --python .venv-voxcpm/bin/python -r training_v2/requirements-voxcpm.txt
.venv-voxcpm/bin/python training_v2/design_voices.py \
  --backend voxcpm2 --num-candidates 4 --out-dir out/voices

# ตัวเลือก B: ใช้เสียงอัดสตูดิโอของตัวเอง
.venv-pipe/bin/python training_v2/design_voices.py \
  --backend prep_local --out-dir out/voices \
  --female-wav my_female.wav --female-text "สวัสดีค่ะ ..." \
  --male-wav my_male.wav --male-text "สวัสดีครับ ..."
```
*(เปิดฟัง `out/voices/candidates/*.wav` แล้วตรวจสอบเสียงที่ดีที่สุดใน `out/voices/voices.json` ก่อนเจนชุดใหญ่!)*

### ขั้นที่ 3: A/B Test เปรียบเทียบ Teacher บน 30 ประโยคก่อนลงทุนเจนใหญ่
```bash
# A) VoxCPM2 (48->24 kHz, Ultimate Cloning)
.venv-voxcpm/bin/python training_v2/generate_teacher.py \
  --prompts out/prompts/ab_bench_30_g2p.jsonl \
  --voices out/voices/voices.json \
  --teacher voxcpm2 --voxcpm-mode ultimate \
  --out-dir out/ab_voxcpm2

# B) MOSS-TTS-Local-Transformer-v1.5 (4B, 48 kHz stereo->24 kHz mono)
uv venv .venv-moss --python 3.12
uv pip install --python .venv-moss/bin/python -r training_v2/requirements-moss.txt
.venv-moss/bin/python training_v2/generate_teacher.py \
  --prompts out/prompts/ab_bench_30_g2p.jsonl \
  --voices out/voices/voices.json \
  --teacher moss_local_v15 \
  --out-dir out/ab_moss_local
```
ฟังเทียบ 10 ประโยคไทย + 10 ประโยค code-switch คำยาก (`password`, `AI`, `marketing`, `email`, `receipt`, `VAT`, `discount`, `warranty`, `Bangkok`, `Chiang Mai`) + 10 ประโยคอังกฤษ และดูค่า `hf_energy_ratio_4_12k` ใน `raw_manifest.jsonl` แล้วเลือกผู้ชนะ!

### ขั้นที่ 4: เจนชุดใหญ่ + Best-of-K CTC/Acoustic Filtering
แนะนำขยาย prompt เป็น **8,000–15,000 ประโยค** (~15–25 ชม./เสียง สัดส่วน **60% TH / 25% EN / 15% CS**) โดยส่ง `--makham-texts` / `--common-voice-th` / `--libritts-r` เข้า `build_prompts.py`
```bash
# รอบที่ 1
.venv-voxcpm/bin/python training_v2/generate_teacher.py \
  --prompts out/prompts/starter_corpus_g2p.jsonl \
  --voices out/voices/voices.json \
  --teacher voxcpm2 --attempt-k 1 --out-dir out/teacher_full

# คัดกรอง + ออก retry_prompts.jsonl
.venv-pipe/bin/python training_v2/filter_audio.py \
  --raw-manifest out/teacher_full/raw_manifest.jsonl \
  --out-dir out/filtered --asr-backend ctc_dual --max-k 4 \
  --voices out/voices/voices.json --speaker-sim

# รอบที่ 2..4 (สุ่ม seed ใหม่เฉพาะข้อที่ไม่ผ่าน — รันซ้ำได้จน retry หมด)
.venv-voxcpm/bin/python training_v2/generate_teacher.py \
  --prompts out/filtered/retry_prompts.jsonl \
  --voices out/voices/voices.json \
  --teacher voxcpm2 --attempt-k 2 --out-dir out/teacher_full
```

### ขั้นที่ 5: Forced Alignment (`mfa` แนะนำสำหรับชุดเทรนจริง)
```bash
# 5a) Export corpus + lexicon
.venv-pipe/bin/python training_v2/align_phonemes.py \
  --manifest out/filtered/accepted.jsonl \
  --mode mfa --mfa-step export --mfa-dir out/mfa

# 5b) รัน MFA train จาก scratch (MIT, สะอาด 100%)
conda run -n mfa mfa train out/mfa/corpus out/mfa/lexicon.txt \
  out/mfa/acoustic_model.zip --output_directory out/mfa/textgrids --clean --single_speaker

# 5c) Parse TextGrid -> durs_80hz
.venv-pipe/bin/python training_v2/align_phonemes.py \
  --manifest out/filtered/accepted.jsonl \
  --mode mfa --mfa-step parse --mfa-dir out/mfa \
  --out out/aligned/aligned_manifest.jsonl
```
*(สำหรับทดสอบเร็วแบบไม่ลง MFA ใช้ `--mode acoustic_heuristic` แทนได้ทันที)*

### ขั้นที่ 6: Extract 80 Hz Features + ตรวจสอบ Contract
```bash
.venv-pipe/bin/python training_v2/extract_features_v2.py \
  --manifest out/aligned/aligned_manifest.jsonl \
  --chotu-dir ../chotu-tts \
  --out-dir out/features --workers 4 --resume

.venv-pipe/bin/python training_v2/verify_manifest.py \
  --manifest out/features/manifest_with_feats.jsonl
```

### ขั้นที่ 7: เทรน Student Chotu-TTS v0.3 + Stage 3 Vocoder (20,000 steps) + Export ONNX
```bash
CHOTU_DIR=../chotu-tts \
MANIFEST=out/features/manifest_with_feats.jsonl \
OUT_DIR=runs/capy_v3_approach2 \
DEVICE=cuda AMP=bf16 \
S1_STEPS=5000 S2_STEPS=35000 S2B_STEPS=40000 S3_STEPS=20000 \
bash training_v2/run_chotu_train.sh
```
> **หมายเหตุ:** ค่า `INIT_PRED` และ `INIT_VOC` (ถ้าต้องการ warm-start จาก `Chotu-TTS-v0.3` base weights หรือ checkpoint เดิม) สามารถส่งเป็น environment variable ได้ทันที

### ขั้นที่ 8: ทดสอบเปรียบเทียบกับ `v0.2.3` ก่อนปล่อยจริง
- รันชุดวัดเดิมจาก `CODESWITCH.md` (`held-out 58`, `natural 20`, `isolated English 30`, `Thai-10`, `contact 14`)
- เพิ่ม **UTMOS22-strong** และ **4–12 kHz spectral energy** เทียบกับ `v0.2.3` (UTMOS เดิม 2.38 หญิง / 2.70 ชาย)
- ฟังจริงแบบ blind A/B (human MOS / preference) — โดยเฉพาะพยัญชนะเสียดแทรก `ส/ซ/ช/s/sh/th` และรอยต่อคำไทย→อังกฤษ

---

## 5. หมายเหตุเรื่อง Known Diff ใน `--verify-presets`

`node training_v2/g2p_bridge.mjs --verify-presets` ตรวจทั้ง 9 presets (18 เคส หญิง/ชาย) เทียบกับ `docs/model/prompt_ids.json`:
- **14/18 ตรงกันเป๊ะ 100%**
- **4/18** เป็นความต่างที่รู้สาเหตุระหว่าง Python FastThaiG2P ที่ใช้สร้าง `prompt_ids.json` กับ JS live G2P ใน `docs/vendor/makham-g2p/g2p.js`:
  - `kiosk` (f/m): `!→` (preset Python) vs `!` (JS live)
  - `device` (f/m): `jiː↘ sip↓.haː↘` (preset Python) vs `jiː↘.sip↓ haː↘` (JS live)
- **TLTK OOV fallback**: `"เต้หล่อมาก มิ้นท์สวยมาก"` → `"teː↘.lɔː↓.maːk↘ min↑.suaj↗.maːk↘"` ผ่านตรงตาม `V023_NAME_G2P.md`

การยึดตาม JS live `g2p.js` ช่วยให้ phoneme IDs ตอนเทรนตรงกับข้อความที่ผู้ใช้พิมพ์ในเบราว์เซอร์จริง 100%
