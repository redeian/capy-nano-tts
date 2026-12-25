#!/usr/bin/env python3
"""Prepare studio-clean seed voice references (clean_female & clean_male).

Backends (strictly Apache-2.0 / user-consented clean):
  - voxcpm2:       Design brand-new voices via openbmb/VoxCPM2 Voice Design mode,
                   rank candidates by duration / clipping / SNR / 4-12 kHz crispness.
  - moss_voicegen: Design brand-new voices via OpenMOSS-Team/MOSS-VoiceGenerator.
  - prep_local:    Ingest user-supplied studio recordings (--female-wav, --male-wav,
                   --female-text, --male-text), trim silence, high-pass filter 60 Hz,
                   normalize RMS to -18 dBFS (-1 dBFS peak ceiling).
  - dry_run:       Generate deterministic synthetic 24 kHz WAV references for testing
                   (works with stdlib Python if numpy/soundfile are not installed).

Outputs:
  <out-dir>/voices.json
  <out-dir>/<voice>_ref_24k.wav  (and _48k.wav when available)
  <out-dir>/candidates/<voice>_seed<S>.wav (for voxcpm2 / moss_voicegen)
"""
from __future__ import annotations

import argparse
import array
import json
import math
import struct
import wave
from pathlib import Path
from typing import Any

TARGET_SR = 24000
TARGET_RMS_DBFS = -18.0
PEAK_CEIL_LINEAR = 10.0 ** (-1.0 / 20.0)  # -1 dBFS ≈ 0.89125

DEFAULT_VOICES: dict[str, dict[str, Any]] = {
    "clean_female": {
        "spk_id": 0,
        "gender": "female",
        "description": (
            "A young Thai woman, clear, bright, crisp studio voice, warm and friendly, "
            "natural speaking pace, clean diction, no background noise, no reverb"
        ),
        "prompt_text": (
            "สวัสดีค่ะ ยินดีต้อนรับสู่บริการของเรา วันนี้เราพร้อมช่วยเหลือคุณด้วยเสียงที่คมชัดและเป็นธรรมชาติค่ะ "
            "Thank you for contacting customer service today."
        ),
        "f0_hz": 225.0,
    },
    "clean_male": {
        "spk_id": 1,
        "gender": "male",
        "description": (
            "A young Thai man, clear, crisp, warm studio voice, polite and confident, "
            "natural speaking pace, clean diction, no background noise, no reverb"
        ),
        "prompt_text": (
            "สวัสดีครับ ยินดีต้อนรับสู่บริการของเรา วันนี้เราพร้อมช่วยเหลือคุณด้วยเสียงที่คมชัดและเป็นธรรมชาติครับ "
            "Thank you for contacting customer service today."
        ),
        "f0_hz": 128.0,
    },
}


def _has_numpy_sf() -> bool:
    try:
        import numpy  # noqa: F401
        import soundfile  # noqa: F401
        return True
    except ImportError:
        return False


def _write_wav_stdlib_pcm16(path: Path, samples: list[float], sr: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = array.array("h", (max(-32767, min(32767, int(round(s * 32767.0)))) for s in samples))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _synth_dry_run_wav(duration_s: float, f0_hz: float, sr: int = TARGET_SR) -> list[float]:
    n = int(round(duration_s * sr))
    out: list[float] = []
    head = int(0.06 * sr)
    tail = int(0.08 * sr)
    for i in range(n):
        t = i / sr
        if i < head or i >= n - tail:
            out.append(0.0)
            continue
        # Syllabic envelope (~4.5 syllables/sec) + harmonic speech-like tone
        env = 0.55 + 0.45 * math.sin(2.0 * math.pi * 4.5 * t)
        env = max(0.05, env)
        # Slow pitch contour
        freq = f0_hz * (1.0 + 0.08 * math.sin(2.0 * math.pi * 1.1 * t))
        sig = 0.0
        for h, amp in ((1, 0.35), (2, 0.25), (3, 0.16), (4, 0.10), (7, 0.07), (12, 0.06), (18, 0.04)):
            sig += amp * math.sin(2.0 * math.pi * h * freq * t)
        out.append(sig * env * 0.22)
    return out


def _score_and_process_np(wav, sr: int, target_sr: int = TARGET_SR):
    import numpy as np
    from scipy.signal import butter, resample_poly, sosfiltfilt

    x = np.asarray(wav, dtype=np.float32)
    if x.ndim > 1:
        x = x.mean(axis=-1)
    x = x - float(np.mean(x))

    # Gentle 60 Hz high-pass to remove DC rumble/plosive thump
    if len(x) > sr // 5:
        sos = butter(2, 60.0, btype="highpass", fs=sr, output="sos")
        x = sosfiltfilt(sos, x).astype(np.float32)

    # Smart trim preserving 50 ms head + 70 ms tail
    frame = max(1, int(0.01 * sr))
    n_f = len(x) // frame
    if n_f >= 4:
        rms_f = np.sqrt(np.mean(x[: n_f * frame].reshape(n_f, frame) ** 2, axis=1) + 1e-12)
        thresh = max(1e-4, float(np.max(rms_f)) * 0.03)
        active = np.nonzero(rms_f >= thresh)[0]
        if len(active) > 0:
            s_idx = max(0, int(active[0]) * frame - int(0.05 * sr))
            e_idx = min(len(x), (int(active[-1]) + 1) * frame + int(0.07 * sr))
            x = x[s_idx:e_idx]

    # RMS normalize to -18 dBFS with -1 dBFS peak limit
    cur_rms = float(np.sqrt(np.mean(x * x) + 1e-12))
    target_rms = 10.0 ** (TARGET_RMS_DBFS / 20.0)
    if cur_rms > 1e-6:
        x = x * (target_rms / cur_rms)
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if peak > PEAK_CEIL_LINEAR:
        x = x * (PEAK_CEIL_LINEAR / peak)

    # Quality metrics at native sr (up to 48 kHz)
    dur_s = len(x) / float(sr)
    clip_frac = float(np.mean(np.abs(x) >= 0.99)) if len(x) else 1.0

    if sr == 48000:
        g = math.gcd(sr, target_sr)
        x_24k = resample_poly(x, target_sr // g, sr // g).astype(np.float32)
    elif sr != target_sr:
        g = math.gcd(sr, target_sr)
        x_24k = resample_poly(x, target_sr // g, sr // g).astype(np.float32)
    else:
        x_24k = x.copy()

    # 4-12 kHz spectral crispness ratio on 24 kHz signal
    spec = np.abs(np.fft.rfft(x_24k)) ** 2
    freqs = np.fft.rfftfreq(len(x_24k), d=1.0 / target_sr)
    total_e = float(np.sum(spec) + 1e-12)
    hf_e = float(np.sum(spec[(freqs >= 4000.0) & (freqs <= 12000.0)]))
    hf_ratio = hf_e / total_e

    # Frame-level SNR estimate (90th / 10th percentile RMS)
    f24 = max(1, int(0.02 * target_sr))
    nf24 = len(x_24k) // f24
    if nf24 >= 5:
        rf = np.sqrt(np.mean(x_24k[: nf24 * f24].reshape(nf24, f24) ** 2, axis=1) + 1e-12)
        snr_db = float(20.0 * np.log10((np.percentile(rf, 90) + 1e-8) / (np.percentile(rf, 10) + 1e-8)))
    else:
        snr_db = 0.0

    # Composite score favoring 6-12s duration, crisp highs, low clipping, high SNR
    dur_score = 1.0 if 6.0 <= dur_s <= 12.0 else max(0.0, 1.0 - abs(dur_s - 9.0) / 9.0)
    score = dur_score * 2.0 + min(snr_db, 40.0) / 20.0 + min(hf_ratio * 20.0, 1.5) - clip_frac * 100.0

    metrics = {
        "duration_s": round(dur_s, 3),
        "peak_linear": round(float(np.max(np.abs(x_24k))) if len(x_24k) else 0.0, 5),
        "rms_dbfs": round(float(20.0 * np.log10(np.sqrt(np.mean(x_24k * x_24k) + 1e-12))), 2),
        "hf_energy_ratio_4_12k": round(hf_ratio, 5),
        "snr_est_db": round(snr_db, 2),
        "clip_frac": round(clip_frac, 6),
        "rank_score": round(score, 4),
    }
    return x, sr, x_24k, metrics


def _save_np_wav(path: Path, wav, sr: int) -> None:
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), wav, sr, subtype="FLOAT")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Prepare clean-license studio reference voices for Approach 2")
    ap.add_argument("--backend", choices=["voxcpm2", "moss_voicegen", "prep_local", "dry_run"], required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--model-id", default=None, help="Override HF model ID")
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "mps", "cpu"])
    ap.add_argument("--num-candidates", type=int, default=4)
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--female-wav", type=Path, default=None)
    ap.add_argument("--male-wav", type=Path, default=None)
    ap.add_argument("--female-text", default=DEFAULT_VOICES["clean_female"]["prompt_text"])
    ap.add_argument("--male-text", default=DEFAULT_VOICES["clean_male"]["prompt_text"])
    ap.add_argument("--female-desc", default=DEFAULT_VOICES["clean_female"]["description"])
    ap.add_argument("--male-desc", default=DEFAULT_VOICES["clean_male"]["description"])
    args = ap.parse_args(argv)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    voices_spec = {
        "clean_female": {**DEFAULT_VOICES["clean_female"], "description": args.female_desc, "prompt_text": args.female_text},
        "clean_male": {**DEFAULT_VOICES["clean_male"], "description": args.male_desc, "prompt_text": args.male_text},
    }

    result_voices: dict[str, Any] = {}

    if args.backend == "dry_run":
        for name, spec in voices_spec.items():
            wav_24k = out_dir / f"{name}_ref_24k.wav"
            samples = _synth_dry_run_wav(duration_s=6.0, f0_hz=spec["f0_hz"], sr=TARGET_SR)
            _write_wav_stdlib_pcm16(wav_24k, samples, TARGET_SR)
            result_voices[name] = {
                "spk_id": spec["spk_id"],
                "gender": spec["gender"],
                "ref_wav_24k": str(wav_24k.resolve()),
                "ref_wav_48k": None,
                "prompt_text": spec["prompt_text"],
                "description": spec["description"],
                "source_backend": "dry_run",
                "metrics": {"duration_s": 6.0, "rank_score": 0.0},
            }
    elif args.backend == "prep_local":
        import soundfile as sf
        if not args.female_wav or not args.male_wav:
            raise SystemExit("--backend prep_local requires both --female-wav and --male-wav")
        for name, src_wav in (("clean_female", args.female_wav), ("clean_male", args.male_wav)):
            spec = voices_spec[name]
            wav, sr = sf.read(str(src_wav), dtype="float32")
            x_nat, nat_sr, x_24k, metrics = _score_and_process_np(wav, sr)
            out_24 = out_dir / f"{name}_ref_24k.wav"
            out_48 = out_dir / f"{name}_ref_{nat_sr}hz.wav"
            _save_np_wav(out_24, x_24k, TARGET_SR)
            _save_np_wav(out_48, x_nat, nat_sr)
            result_voices[name] = {
                "spk_id": spec["spk_id"],
                "gender": spec["gender"],
                "ref_wav_24k": str(out_24.resolve()),
                "ref_wav_native": str(out_48.resolve()),
                "native_sr": nat_sr,
                "prompt_text": spec["prompt_text"],
                "description": spec["description"],
                "source_backend": "prep_local",
                "source_file": str(src_wav.resolve()),
                "metrics": metrics,
            }
    elif args.backend == "voxcpm2":
        from voxcpm import VoxCPM
        model_id = args.model_id or "openbmb/VoxCPM2"
        model = VoxCPM.from_pretrained(model_id, load_denoiser=False)
        sr = int(model.tts_model.sample_rate)
        cand_dir = out_dir / "candidates"
        for name, spec in voices_spec.items():
            best = None
            ranked = []
            for ci in range(args.num_candidates):
                seed = args.seed + spec["spk_id"] * 100 + ci
                text = f"({spec['description']}){spec['prompt_text']}"
                wav = model.generate(text=text, cfg_value=2.0, inference_timesteps=12, seed=seed)
                x_nat, nat_sr, x_24k, metrics = _score_and_process_np(wav, sr)
                cand_path = cand_dir / f"{name}_seed{seed}.wav"
                _save_np_wav(cand_path, x_nat, nat_sr)
                rec = {"seed": seed, "path": str(cand_path.resolve()), "metrics": metrics}
                ranked.append(rec)
                if best is None or metrics["rank_score"] > best["metrics"]["rank_score"]:
                    best = {"seed": seed, "x_nat": x_nat, "nat_sr": nat_sr, "x_24k": x_24k, "metrics": metrics}
            assert best is not None
            out_24 = out_dir / f"{name}_ref_24k.wav"
            out_nat = out_dir / f"{name}_ref_{best['nat_sr']}hz.wav"
            _save_np_wav(out_24, best["x_24k"], TARGET_SR)
            _save_np_wav(out_nat, best["x_nat"], best["nat_sr"])
            result_voices[name] = {
                "spk_id": spec["spk_id"],
                "gender": spec["gender"],
                "ref_wav_24k": str(out_24.resolve()),
                "ref_wav_native": str(out_nat.resolve()),
                "native_sr": best["nat_sr"],
                "prompt_text": spec["prompt_text"],
                "description": spec["description"],
                "source_backend": "voxcpm2",
                "model_id": model_id,
                "best_seed": best["seed"],
                "metrics": best["metrics"],
                "candidates": sorted(ranked, key=lambda r: r["metrics"]["rank_score"], reverse=True),
            }
    elif args.backend == "moss_voicegen":
        import torch
        import torchaudio
        from transformers import AutoModel, AutoProcessor

        model_id = args.model_id or "OpenMOSS-Team/MOSS-VoiceGenerator"
        device = args.device
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else ("mps" if hasattr(torch.backends, "mps") and torch.backends.mps.is_available() else "cpu")
        dtype = torch.bfloat16 if device == "cuda" else torch.float32
        processor = AutoProcessor.from_pretrained(model_id, trust_remote_code=True)
        processor.audio_tokenizer = processor.audio_tokenizer.to(device)
        model = AutoModel.from_pretrained(model_id, trust_remote_code=True, dtype=dtype).to(device)
        model.eval()
        sr = int(processor.model_config.sampling_rate)
        cand_dir = out_dir / "candidates"
        for name, spec in voices_spec.items():
            best = None
            ranked = []
            for ci in range(args.num_candidates):
                seed = args.seed + spec["spk_id"] * 100 + ci
                torch.manual_seed(seed)
                conv = [[processor.build_user_message(text=spec["prompt_text"], instruct=spec["description"])]]
                batch = processor(conv, mode="generation")
                with torch.no_grad():
                    outputs = model.generate(
                        input_ids=batch["input_ids"].to(device),
                        attention_mask=batch["attention_mask"].to(device),
                        max_new_tokens=2048,
                    )
                msg = [m for m in processor.decode(outputs) if m is not None][0]
                audio = msg.audio_codes_list[0].detach().cpu().float()
                if audio.ndim == 2:
                    audio = audio.mean(dim=0)
                x_nat, nat_sr, x_24k, metrics = _score_and_process_np(audio.numpy(), sr)
                cand_path = cand_dir / f"{name}_seed{seed}.wav"
                _save_np_wav(cand_path, x_nat, nat_sr)
                ranked.append({"seed": seed, "path": str(cand_path.resolve()), "metrics": metrics})
                if best is None or metrics["rank_score"] > best["metrics"]["rank_score"]:
                    best = {"seed": seed, "x_nat": x_nat, "nat_sr": nat_sr, "x_24k": x_24k, "metrics": metrics}
            assert best is not None
            out_24 = out_dir / f"{name}_ref_24k.wav"
            out_nat = out_dir / f"{name}_ref_{best['nat_sr']}hz.wav"
            _save_np_wav(out_24, best["x_24k"], TARGET_SR)
            _save_np_wav(out_nat, best["x_nat"], best["nat_sr"])
            result_voices[name] = {
                "spk_id": spec["spk_id"],
                "gender": spec["gender"],
                "ref_wav_24k": str(out_24.resolve()),
                "ref_wav_native": str(out_nat.resolve()),
                "native_sr": best["nat_sr"],
                "prompt_text": spec["prompt_text"],
                "description": spec["description"],
                "source_backend": "moss_voicegen",
                "model_id": model_id,
                "best_seed": best["seed"],
                "metrics": best["metrics"],
                "candidates": sorted(ranked, key=lambda r: r["metrics"]["rank_score"], reverse=True),
            }

    manifest = {"sample_rate": TARGET_SR, "backend": args.backend, "voices": result_voices}
    voices_json = out_dir / "voices.json"
    voices_json.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "voices_json": str(voices_json), "voices": list(result_voices.keys())}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
