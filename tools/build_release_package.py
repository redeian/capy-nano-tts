#!/usr/bin/env python3
"""Build the complete v0.2.5 0.99 MB offline package zip (docs + dependencies + guides)."""
from __future__ import annotations
import hashlib, json, shutil, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT_DIR = DOCS / "downloads"
NAME = "capy-nano-tts-v0.2.5-0.99MB"
STAGE = ROOT / "dist" / NAME
ZIP = OUT_DIR / f"{NAME}.zip"

PACKAGE_README = """# Capy Nano TTS v0.2.5 — offline package (0.99 MB model)

Unzip, then run:

    python3 serve.py

Open **http://127.0.0.1:8000/** in Chrome/Edge/Firefox/Safari. Type Thai/English text
(≤200 chars) or pick a preset, then press **สร้างเสียงจากข้อความของฉัน**.

The package is self-contained: 0.99 MB INT8_MIN ONNX model + voices + vocab +
FastThaiG2P + misaki-js 0.2.0 + ONNX Runtime Web 1.20.1 (JS+WASM) + the full browser
demo + `runtime.json` + guides. No CDN or network is needed after you open the page.
The website default voice is **ชายหนุ่มใส (`clean_male`)**; **หญิงใส (`clean_female`)**
remains selectable.

This is the **B3 female HF -8 dB vocoder-only fine-tune** of the v0.2.4 / E13 MaFai
warm-start step49000 model. The predictor is frozen; no Vocos/Mini-Vocos, distillation
or new runtime dependency is in this package. The shipped file is the standard exporter
INT8_MIN hybrid (11 INT8 tables, 86 FP16 tables). The `_perrow` filename is retained
from v0.2.4 for compatibility, not the v0.2.4 per-row noise/creak recipe.

## Important runtime setting

Use **`chunk_init=36`**, then `chunk_step=8` (8 phoneme lookahead). The web app does this
for you. The old browser default `chunk_init=8` is much worse for this model
(v0.2.4 v2-22 Pruksa mean CER 18.56% vs **15.90%** at 36).

## Files

- `index.html`, `app.js`, `styles.css` — offline live demo
- `serve.py` — stdlib static server (HTTP/1.1, threaded); `PORT=8000 python3 serve.py`
- `model/capy_nano_tts_stream_int8_min_perrow.onnx` — **992,441 bytes** (0.992 MB);
  INT8_MIN hybrid; 804,671 params (2-voice export; v0.2.4 card's 806,015 counted eight
  speaker rows)
- `model/voices/clean_female.bin`, `clean_male.bin` — 224 float32 each
- `model/vocab.json`, `model/prompt_ids.json` — 115-symbol phoneme vocab + 9 preset IDs
- `vendor/` — pinned local deps: ONNX Runtime Web 1.20.1, FastThaiG2P, misaki-js 0.2.0
- `audio/` — 18 preset MP3s regenerated from this 0.99 MB model
- `runtime.json` — exact config, checksums, dependency list
- `V025_B3_HF.md` — full v0.2.5 guide / metrics / provenance / limitations
- `V024_INT8_PERROW.md` — historical v0.2.4 guide
- `README.md` (this file), `LICENSE`, `NOTICE.md`, `THIRD_PARTY_LICENSES/`

## Checksums

Model SHA-256: `4e7fd0e39d0f02c5d531dd57c99847c2da1a2354691844a0677cc30bf65490e5`

## Notes

- No formal human MOS; v0.2.5 uses a small 16-prompt held-out + 3-long prompt Pruksa-Stream
  ASR proxy and informal owner listening; no full v0.2.4 benchmark re-run. Results are in
  `V025_B3_HF.md`.
- v0.2.5 is the v0.2.4 / E13 MaFai warm-start step49000 checkpoint with vocoder-only
  fine-tuning. E13 audio came from the Apache-2.0 **MaFaiTTS-v1 model** (model outputs
  only; its upstream `MaFaiTTS-v1-dataset` CC-BY-SA-4.0 was not used directly).
  MakHamTTS-dataset text is CC-BY-4.0 (attribution).
- No Xajja, Wayu, Pruksa, Vocos or Mini-Vocos training data/weights are added. Pruksa is
  an ASR evaluation proxy only.
- v0.2.4 and v0.2.3's 3.69 MB FP32/NVDA models remain archived in their releases.
"""


def main():
    if STAGE.exists(): shutil.rmtree(STAGE)
    STAGE.mkdir(parents=True)
    # copy docs, excluding downloads, .DS_Store
    for src in DOCS.rglob("*"):
        rel = src.relative_to(DOCS)
        if any(part == "downloads" for part in rel.parts) or src.name == ".DS_Store":
            continue
        dst = STAGE / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    # top-level guides and licences
    shutil.copy2(ROOT / "V025_B3_HF.md", STAGE / "V025_B3_HF.md")
    shutil.copy2(ROOT / "V024_INT8_PERROW.md", STAGE / "V024_INT8_PERROW.md")
    shutil.copy2(ROOT / "LICENSE", STAGE / "LICENSE")
    shutil.copy2(ROOT / "NOTICE.md", STAGE / "NOTICE.md")
    shutil.copy2(ROOT / "MODEL_CARD.md", STAGE / "MODEL_CARD.md")
    if (ROOT / "THIRD_PARTY_LICENSES").exists():
        shutil.copytree(ROOT / "THIRD_PARTY_LICENSES", STAGE / "THIRD_PARTY_LICENSES", dirs_exist_ok=True)
    (STAGE / "README.md").write_text(PACKAGE_README, encoding="utf-8")
    # checksums (key files)
    rows = []
    for rel in ["model/capy_nano_tts_stream_int8_min_perrow.onnx", "model/voices/clean_female.bin",
                "model/voices/clean_male.bin", "model/vocab.json", "model/prompt_ids.json", "runtime.json"]:
        h = hashlib.sha256((STAGE / rel).read_bytes()).hexdigest()
        rows.append(f"{h}  {rel}")
    (STAGE / "CHECKSUMS.sha256").write_text("\n".join(rows) + "\n", encoding="utf-8")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if ZIP.exists(): ZIP.unlink()
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src in sorted(STAGE.rglob("*")):
            if src.is_file():
                z.write(src, src.relative_to(STAGE.parent))
    print(json.dumps({"stage": str(STAGE), "zip": str(ZIP), "zip_bytes": ZIP.stat().st_size,
                      "zip_mb": round(ZIP.stat().st_size / 1e6, 1),
                      "files": sum(1 for p in STAGE.rglob("*") if p.is_file())}))


if __name__ == "__main__":
    main()
