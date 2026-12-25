#!/usr/bin/env python3
"""Strict contract verifier for Capy Nano TTS Approach 2 manifests & features.

Validates:
  - WAV existence, 24 kHz mono sample rate, non-empty audio
  - Exact frame count: n_frames_80hz = max(1, math.ceil(n_samples / 300))
  - Alignment invariants: len(ids) == len(durs), min(durs) >= 1, sum(durs) == T
  - Phoneme ID range: 0 <= id < 178 (PAD_ID=178 reserved)
  - Full mode (after extract_features_v2.py): exact .npz keys, dtypes, shapes,
    finite values (no NaN/Inf) for mcep [T,48], bap [T,5], log_f0 [T],
    voicing [T], energy [T], ids [P], durs [P], spk_id scalar.
  - Prints per-voice and per-lang_type duration and 4-12 kHz sharpness summaries.

Usage:
  python3 training_v2/verify_manifest.py --manifest out/aligned/aligned_manifest.jsonl --pre-extract
  python3 training_v2/verify_manifest.py --manifest out/features/manifest_with_feats.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import wave
from collections import defaultdict
from pathlib import Path
from typing import Any

FS = 24000
HOP_80HZ = 300
PAD_ID = 178


def n_frames_80hz(n_samples: int) -> int:
    return max(1, int(math.ceil(n_samples / HOP_80HZ)))


def _probe_wav(path: Path) -> tuple[int, int, int]:
    """Return (sample_rate, channels, n_samples)."""
    try:
        import soundfile as sf
        info = sf.info(str(path))
        return int(info.samplerate), int(info.channels), int(info.frames)
    except ImportError:
        with wave.open(str(path), "rb") as wf:
            return int(wf.getframerate()), int(wf.getnchannels()), int(wf.getnframes())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate manifest against Chotu-TTS v0.3 contract")
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--pre-extract", action="store_true", help="Verify aligned_manifest.jsonl before .npz extraction")
    ap.add_argument("--vocab", type=Path, default=Path(__file__).resolve().parent.parent / "model" / "vocab.json")
    args = ap.parse_args(argv)

    rows = [json.loads(l) for l in args.manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        print(json.dumps({"status": "fail", "errors": ["Empty manifest"]}))
        return 1

    valid_ids = {0}
    if args.vocab.exists():
        vocab = json.loads(args.vocab.read_text(encoding="utf-8"))
        valid_ids.update(int(v) for v in vocab.values())

    errors: list[str] = []
    dur_by_voice: dict[str, list[float]] = defaultdict(list)
    dur_by_lang: dict[str, list[float]] = defaultdict(list)
    hf_by_voice: dict[str, list[float]] = defaultdict(list)

    for idx, row in enumerate(rows):
        cid = f"{row.get('voice', '?')}:{row.get('id', idx)}"
        wav_path = Path(str(row.get("audio_path", "")))
        if not wav_path.exists():
            errors.append(f"{cid}: missing audio_path {wav_path}")
            continue
        try:
            sr, ch, n_samples = _probe_wav(wav_path)
        except Exception as exc:
            errors.append(f"{cid}: unreadable wav ({exc})")
            continue
        if sr != FS:
            errors.append(f"{cid}: sample_rate {sr} != {FS}")
        if ch != 1:
            errors.append(f"{cid}: channels {ch} != 1")
        t80 = n_frames_80hz(n_samples)

        ids = row.get("ids")
        if not isinstance(ids, list) or len(ids) < 2:
            errors.append(f"{cid}: invalid/missing ids")
            continue
        if ids[0] != 0 or ids[-1] != 0:
            errors.append(f"{cid}: ids must start and end with BOS/EOS 0")
        bad_ids = [x for x in ids if (not isinstance(x, int) or x < 0 or x >= PAD_ID or x not in valid_ids)]
        if bad_ids:
            errors.append(f"{cid}: invalid phoneme ids {bad_ids[:5]}")

        if args.pre_extract:
            durs = row.get("durs_80hz")
            if not isinstance(durs, list) or len(durs) != len(ids):
                errors.append(f"{cid}: durs_80hz len mismatch vs ids ({len(durs) if isinstance(durs, list) else type(durs)} vs {len(ids)})")
            elif min(durs) < 1:
                errors.append(f"{cid}: durs_80hz contains value < 1")
            elif sum(durs) != t80:
                errors.append(f"{cid}: sum(durs_80hz)={sum(durs)} != n_frames_80hz={t80}")
        else:
            import numpy as np
            feat_path = Path(str(row.get("feat_path", "")))
            if not feat_path.exists():
                errors.append(f"{cid}: missing feat_path {feat_path}")
                continue
            with np.load(feat_path) as z:
                required = ("ids", "spk_id", "durs", "mcep", "bap", "log_f0", "voicing", "energy")
                missing = [k for k in required if k not in z.files]
                if missing:
                    errors.append(f"{cid}: npz missing keys {missing}")
                    continue
                z_ids = z["ids"]
                z_durs = z["durs"]
                z_spk = int(z["spk_id"])
                if z_ids.dtype != np.int64 or z_durs.dtype != np.int64:
                    errors.append(f"{cid}: ids/durs must be int64")
                if z_ids.shape != z_durs.shape or z_ids.ndim != 1:
                    errors.append(f"{cid}: ids/durs shape mismatch {z_ids.shape} vs {z_durs.shape}")
                if int(z_durs.min()) < 1 or int(z_durs.sum()) != t80:
                    errors.append(f"{cid}: durs min/sum invalid (min={int(z_durs.min())}, sum={int(z_durs.sum())}, t80={t80})")
                if z_spk not in (0, 1):
                    errors.append(f"{cid}: unexpected spk_id {z_spk}")
                expected_shapes = {
                    "mcep": (t80, 48),
                    "bap": (t80, 5),
                    "log_f0": (t80,),
                    "voicing": (t80,),
                    "energy": (t80,),
                }
                for key, exp_shape in expected_shapes.items():
                    arr = z[key]
                    if arr.dtype != np.float32:
                        errors.append(f"{cid}: {key} dtype {arr.dtype} != float32")
                    if arr.shape != exp_shape:
                        errors.append(f"{cid}: {key} shape {arr.shape} != {exp_shape}")
                    if not np.all(np.isfinite(arr)):
                        errors.append(f"{cid}: {key} has NaN/Inf")

        voice = str(row.get("voice", "unknown"))
        lt = str(row.get("lang_type", "unknown"))
        dur_s = n_samples / float(FS)
        dur_by_voice[voice].append(dur_s)
        dur_by_lang[lt].append(dur_s)
        if row.get("hf_energy_ratio_4_12k") is not None:
            hf_by_voice[voice].append(float(row["hf_energy_ratio_4_12k"]))

    def _stats(vals: list[float]) -> dict[str, Any]:
        return {
            "count": len(vals),
            "total_h": round(sum(vals) / 3600.0, 4),
            "mean_s": round(statistics.mean(vals), 3),
            "median_s": round(statistics.median(vals), 3),
            "min_s": round(min(vals), 3),
            "max_s": round(max(vals), 3),
        }

    report = {
        "status": "ok" if not errors else "fail",
        "mode": "pre_extract" if args.pre_extract else "full_npz",
        "rows_checked": len(rows),
        "error_count": len(errors),
        "errors": errors[:25],
        "by_voice": {v: _stats(vals) for v, vals in sorted(dur_by_voice.items())},
        "by_lang_type": {lt: _stats(vals) for lt, vals in sorted(dur_by_lang.items())},
        "hf_ratio_mean_by_voice": {v: round(statistics.mean(vals), 5) for v, vals in sorted(hf_by_voice.items())},
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
