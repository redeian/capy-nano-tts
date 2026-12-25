#!/usr/bin/env python3
"""Extract Chotu-TTS v0.3 80 Hz acoustic features using exact G2P IDs & durs_80hz.

Reuses `chotu-tts/data/features.py` verbatim via --chotu-dir so mcep, bap,
log_f0, voicing, and z-scored log-RMS energy are 100% bit-for-bit compatible
with Chotu-TTS v0.3 training (`training/train.py` & `training/train_vocoder.py`).

Fixes two limitations of upstream `data/extract_features.py`:
  1. Uses exact Thai/English/code-switch `ids` produced by `g2p_bridge.mjs`
     (instead of English-only `chotu_tts.cli.textnorm`).
  2. Uses our clean-license `durs_80hz` from `align_phonemes.py` and maps
     `clean_female -> 0`, `clean_male -> 1` (instead of hardcoded 8 English voices).

Usage:
  python3 training_v2/extract_features_v2.py \\
    --manifest out/aligned/aligned_manifest.jsonl \\
    --chotu-dir /path/to/chotu-tts \\
    --out-dir out/features --workers 4 --resume
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
import sys
from pathlib import Path
from typing import Any

VOICE_TO_SPK_ID = {
    "clean_female": 0,
    "clean_male": 1,
}

_WORKER_FEATS_DIR: Path | None = None
_WORKER_COMPRESS: bool = False
_WORKER_CHOTU_DATA: str | None = None


def _import_chotu_features(chotu_dir: str):
    data_dir = str(Path(chotu_dir).resolve() / "data")
    if data_dir not in sys.path:
        sys.path.insert(0, data_dir)
    import features as chotu_features  # type: ignore
    return chotu_features


def _save_npz(path: Path, compress: bool, **arrays) -> None:
    import numpy as np
    if compress:
        np.savez_compressed(path, **arrays)
    else:
        np.savez(path, **arrays)


def _worker_init(chotu_data_dir: str, feats_dir: str, compress: bool) -> None:
    global _WORKER_CHOTU_DATA, _WORKER_FEATS_DIR, _WORKER_COMPRESS
    _WORKER_CHOTU_DATA = chotu_data_dir
    _WORKER_FEATS_DIR = Path(feats_dir)
    _WORKER_COMPRESS = compress
    if chotu_data_dir not in sys.path:
        sys.path.insert(0, chotu_data_dir)


def _read_wav_mono(path: Path, expected_sr: int):
    import numpy as np
    import soundfile as sf
    wav, sr = sf.read(str(path), dtype="float32")
    if wav.ndim > 1:
        wav = wav.mean(axis=-1)
    if sr != expected_sr:
        raise ValueError(f"{path}: sample rate {sr} != {expected_sr}")
    return np.asarray(wav, dtype=np.float32)


def _extract_one(task: tuple[int, dict[str, Any], bool, float | None, float | None]):
    import numpy as np
    import features as cf  # type: ignore

    idx, row, resume, e_mean, e_std = task
    assert _WORKER_FEATS_DIR is not None

    voice = str(row.get("voice", "clean_female"))
    spk_id = int(row["spk_id"]) if "spk_id" in row else VOICE_TO_SPK_ID.get(voice, 0)
    clip_id = f"{voice}__{row['id']}" if "__" not in str(row["id"]) else str(row["id"])
    final_path = _WORKER_FEATS_DIR / f"{clip_id}.npz"
    raw_path = _WORKER_FEATS_DIR / f"{clip_id}.raw.npz"

    if resume and e_mean is not None and e_std is not None and final_path.exists():
        with np.load(final_path) as d:
            t80 = int(d["mcep"].shape[0])
        rec = dict(row)
        rec["feat_path"] = str(final_path.resolve())
        rec["spk_id"] = spk_id
        rec["n_frames"] = t80
        return idx, rec, None

    if resume and e_mean is None and raw_path.exists():
        with np.load(raw_path) as d:
            le = np.asarray(d["energy"], dtype=np.float32)
            t80 = int(d["mcep"].shape[0])
        rec = dict(row)
        rec["feat_path"] = str(final_path.resolve())
        rec["spk_id"] = spk_id
        rec["n_frames"] = t80
        return idx, rec, le

    wav = _read_wav_mono(Path(row["audio_path"]), cf.FS)
    t80 = cf.n_frames_80hz(len(wav))
    ids = np.asarray(row["ids"], dtype=np.int64)
    durs = np.asarray(row["durs_80hz"], dtype=np.int64)

    if ids.ndim != 1 or durs.ndim != 1 or len(ids) != len(durs):
        raise ValueError(f"{clip_id}: ids/durs shape mismatch ({ids.shape} vs {durs.shape})")
    if int(np.min(durs)) < 1:
        raise ValueError(f"{clip_id}: duration < 1 frame found")
    if int(durs.sum()) != t80:
        raise ValueError(f"{clip_id}: durs sum {int(durs.sum())} != n_frames_80hz {t80}")
    if int(np.min(ids)) < 0 or int(np.max(ids)) >= 178:
        raise ValueError(f"{clip_id}: phoneme ID out of range [0, 177]")

    le = cf.compute_log_energy_80hz(wav, t80)
    feats = cf.extract_80hz_features(wav, t80)
    for name, arr in (
        ("mcep", feats["mcep"]),
        ("bap", feats["bap"]),
        ("log_f0", feats["log_f0"]),
        ("voicing", feats["voicing"]),
        ("energy", le),
    ):
        if arr.shape[0] != t80:
            raise ValueError(f"{clip_id}: {name} len {arr.shape[0]} != {t80}")
        if not np.all(np.isfinite(arr)):
            raise ValueError(f"{clip_id}: {name} contains NaN/Inf")

    rec = dict(row)
    rec["feat_path"] = str(final_path.resolve())
    rec["spk_id"] = spk_id
    rec["n_frames"] = t80

    if e_mean is not None and e_std is not None:
        energy_z = ((le - e_mean) / e_std).astype(np.float32)
        _save_npz(
            final_path,
            _WORKER_COMPRESS,
            ids=ids,
            spk_id=np.int64(spk_id),
            durs=durs,
            mcep=feats["mcep"],
            bap=feats["bap"],
            log_f0=feats["log_f0"],
            voicing=feats["voicing"],
            energy=energy_z,
        )
        return idx, rec, None

    _save_npz(
        raw_path,
        _WORKER_COMPRESS,
        ids=ids,
        spk_id=np.int64(spk_id),
        durs=durs,
        mcep=feats["mcep"],
        bap=feats["bap"],
        log_f0=feats["log_f0"],
        voicing=feats["voicing"],
        energy=le.astype(np.float32),
    )
    return idx, rec, le.astype(np.float32)


def _finalize_one(task: tuple[str, float, float]) -> None:
    import numpy as np
    feat_path_str, e_mean, e_std = task
    assert _WORKER_COMPRESS is not None
    final_path = Path(feat_path_str)
    raw_path = final_path.with_name(final_path.stem + ".raw.npz")
    if not raw_path.exists():
        return
    with np.load(raw_path) as d:
        arrays = {k: d[k] for k in d.files}
    arrays["energy"] = ((arrays["energy"] - e_mean) / e_std).astype(np.float32)
    _save_npz(final_path, _WORKER_COMPRESS, **arrays)
    raw_path.unlink(missing_ok=True)


class _NullCtx:
    def __enter__(self):
        return None
    def __exit__(self, *args):
        return False


def main(argv: list[str] | None = None) -> int:
    default_workers = max(1, min(os.cpu_count() or 1, 8))
    ap = argparse.ArgumentParser(description="Extract Chotu-TTS v0.3 80 Hz features from aligned_manifest.jsonl")
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--chotu-dir", required=True, type=Path, help="Path to cloned KingNish24/chotu-tts repo")
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--workers", type=int, default=default_workers)
    ap.add_argument("--compress", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args(argv)

    import numpy as np

    cf = _import_chotu_features(str(args.chotu_dir))
    feats_dir = args.out_dir / "feats"
    feats_dir.mkdir(parents=True, exist_ok=True)
    meta_path = args.out_dir / "features_meta.json"

    rows = [json.loads(l) for l in args.manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.limit > 0:
        rows = rows[: args.limit]
    if not rows:
        raise SystemExit(f"Empty manifest: {args.manifest}")

    e_mean = None
    e_std = None
    if args.resume and meta_path.exists():
        old = json.loads(meta_path.read_text(encoding="utf-8"))
        en = old.get("energy_norm") or {}
        if "mean" in en and "std" in en:
            e_mean = float(en["mean"])
            e_std = float(en["std"])

    chotu_data_dir = str(args.chotu_dir.resolve() / "data")
    workers = max(1, int(args.workers))
    tasks = [(i, r, bool(args.resume), e_mean, e_std) for i, r in enumerate(rows)]
    results = []

    with (
        ProcessPoolExecutor(
            max_workers=workers,
            initializer=_worker_init,
            initargs=(chotu_data_dir, str(feats_dir), bool(args.compress)),
        )
        if workers > 1
        else _NullCtx()
    ) as ex:
        if ex is None:
            _worker_init(chotu_data_dir, str(feats_dir), bool(args.compress))
            for t in tasks:
                results.append(_extract_one(t))
        else:
            results = list(ex.map(_extract_one, tasks, chunksize=8))

        results.sort(key=lambda r: r[0])
        out_rows = [r[1] for r in results]

        if e_mean is None or e_std is None:
            energies = [r[2] for r in results if r[2] is not None]
            all_e = np.concatenate(energies).astype(np.float64)
            e_mean = float(all_e.mean())
            e_std = float(max(all_e.std(), 1e-4))
            fin_tasks = [(rec["feat_path"], e_mean, e_std) for rec in out_rows]
            if ex is None:
                for t in fin_tasks:
                    _finalize_one(t)
            else:
                list(ex.map(_finalize_one, fin_tasks, chunksize=16))

    out_manifest = args.out_dir / "manifest_with_feats.jsonl"
    out_manifest.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out_rows) + "\n", encoding="utf-8")
    meta = {
        "energy_norm": {
            "mean": e_mean,
            "std": e_std,
            "formula": "z-scored log(rms(win=600, hop=300) + 1e-4)",
        },
        "n_clips": len(out_rows),
        "sample_rate": cf.FS,
        "hop_samples": cf.HOP_80HZ,
        "frame_rate_hz": 80,
        "compressed": bool(args.compress),
        "chotu_dir": str(args.chotu_dir.resolve()),
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "n_clips": len(out_rows), "manifest_with_feats": str(out_manifest)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
