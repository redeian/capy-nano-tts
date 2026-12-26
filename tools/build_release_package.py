#!/usr/bin/env python3
"""Build the complete v0.2.4 0.99 MB offline package zip (docs + dependencies + guides)."""
from __future__ import annotations
import hashlib, json, shutil, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OUT_DIR = DOCS / "downloads"
NAME = "capy-nano-tts-v0.2.4-0.99MB"
STAGE = ROOT / "dist" / NAME
ZIP = OUT_DIR / f"{NAME}.zip"

PACKAGE_README = """# Capy Nano TTS v0.2.4 — offline package (0.99 MB model)

Unzip, then run:

    python3 serve.py

Open **http://127.0.0.1:8000/** in Chrome/Edge/Firefox/Safari. Type Thai/English text
(≤200 chars) or pick a preset, then press **สร้างเสียงจากข้อความของฉัน**.

The package is self-contained: 0.99 MB per-row INT8 ONNX model + voices + vocab +
FastThaiG2P + misaki-js 0.2.0 + ONNX Runtime Web 1.20.1 (JS+WASM) + the full browser
demo + `runtime.json` + guides. No CDN or network is needed after you open the page.

## Important runtime setting

Use **`chunk_init=36`**, then `chunk_step=8` (8 phoneme lookahead). The web app does this
for you. The old browser default `chunk_init=8` is much worse for this model
(v2-22 Pruksa mean CER 18.56% vs **15.90%** at 36).

## Files

- `index.html`, `app.js`, `styles.css` — offline live demo
- `serve.py` — stdlib static server (HTTP/1.1, threaded); `PORT=8000 python3 serve.py`
- `model/capy_nano_tts_stream_int8_min_perrow.onnx` — **993,217 bytes** (0.99 MB)
- `model/voices/clean_female.bin`, `clean_male.bin` — 224 float32 each
- `model/vocab.json`, `model/prompt_ids.json` — 115-symbol phoneme vocab + 9 preset IDs
- `vendor/` — pinned local deps: ONNX Runtime Web 1.20.1, FastThaiG2P, misaki-js 0.2.0
- `audio/` — 18 preset MP3s regenerated from this 0.99 MB model
- `runtime.json` — exact config, checksums, dependency list
- `V024_INT8_PERROW.md` — full model card / metrics / provenance / limitations
- `README.md` (this file), `LICENSE`, `NOTICE.md`, `THIRD_PARTY_LICENSES/`

## Checksums

Model SHA-256: `036ad6137935a5f79fd70d9ae2528b9cee018eb988cb660415a041a65e3e15e9`

## Notes

- No human MOS; ASR proxy results are in `V024_INT8_PERROW.md`.
- v0.2.4's 0.99 MB model is the E13 MaFai warm-start step49000 checkpoint. MaFaiTTS-v1
  dataset is CC-BY-SA-4.0 (attribution/share-alike obligations).
- v0.2.3's 3.69 MB FP32 model + NVDA character-echo adapter remains in the v0.2.3 release.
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
