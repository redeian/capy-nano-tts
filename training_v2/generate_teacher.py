#!/usr/bin/env python3
"""Resumable multi-backend bilingual teacher audio generator (Apache-2.0).

Backends:
  - voxcpm2:        openbmb/VoxCPM2 (2B, 48 kHz studio output -> 24 kHz mono)
                    Supports --voxcpm-mode ultimate (prompt_wav + prompt_text +
                    reference_wav) and controllable (reference_wav only).
  - moss_v15:       OpenMOSS-Team/MOSS-TTS-v1.5 (8B, 24 kHz mono, language tags).
  - moss_local_v15: OpenMOSS-Team/MOSS-TTS-Local-Transformer-v1.5 (4B, 48 kHz
                    stereo -> mono -> 24 kHz).
  - dry_run:        Deterministic synthetic 24 kHz WAV generator with syllabic
                    envelope & realistic duration (works with stdlib Python only).

Shared post-processing:
  - 24 kHz mono float32, DC-offset removal
  - Smart lead/trail silence trim preserving 50 ms head + 70 ms tail
  - RMS normalize to -18 dBFS with -1 dBFS peak ceiling
  - Fast acoustic diagnostics (duration, peak, RMS, 4-12 kHz HF ratio,
    max internal pause ms, voiced ratio)
  - Atomic append to <out-dir>/raw_manifest.jsonl with resume skip by
    (id, voice, attempt_k)

Usage:
  python3 training_v2/generate_teacher.py \\
    --prompts out/prompts/ab_bench_30.jsonl \\
    --voices out/voices/voices.json \\
    --teacher voxcpm2 --voxcpm-mode ultimate \\
    --out-dir out/teacher_voxcpm2 --attempt-k 1
"""
from __future__ import annotations

import argparse
import array
import json
import math
import struct
import time
import wave
from pathlib import Path
from typing import Any

FS = 24000
HOP_80HZ = 300
TARGET_RMS_DBFS = -18.0
PEAK_CEIL_LINEAR = 10.0 ** (-1.0 / 20.0)


def n_frames_80hz(n_samples: int) -> int:
    """Exact match to KingNish24/chotu-tts/data/features.py."""
    return max(1, int(math.ceil(n_samples / HOP_80HZ)))


def _has_numpy_scipy_sf() -> bool:
    try:
        import numpy  # noqa: F401
        import scipy.signal  # noqa: F401
        import soundfile  # noqa: F401
        return True
    except ImportError:
        return False


def _choose_text(row: dict[str, Any], voice_name: str, gender: str) -> str:
    if gender == "male" and row.get("text_m"):
        return str(row["text_m"])
    if gender == "female" and row.get("text_f"):
        return str(row["text_f"])
    return str(row["text"])


def _language_tag(lang_type: str) -> str:
    if lang_type == "en":
        return "English"
    return "Thai"


def _postprocess_and_metrics_stdlib(samples: list[float], sr: int = FS) -> tuple[list[float], dict[str, Any]]:
    if not samples:
        return [0.0] * FS, {"duration_s": 1.0, "n_samples": FS, "n_frames_80hz": n_frames_80hz(FS)}
    mean_v = sum(samples) / len(samples)
    x = [s - mean_v for s in samples]

    frame = max(1, int(0.01 * sr))  # 10 ms
    n_f = len(x) // frame
    rms_frames: list[float] = []
    for i in range(n_f):
        seg = x[i * frame : (i + 1) * frame]
        rms_frames.append(math.sqrt(sum(v * v for v in seg) / frame + 1e-12))

    max_rms = max(rms_frames) if rms_frames else 0.0
    thresh = max(1e-4, max_rms * 0.03)
    active = [i for i, r in enumerate(rms_frames) if r >= thresh]
    if active:
        s_idx = max(0, active[0] * frame - int(0.05 * sr))
        e_idx = min(len(x), (active[-1] + 1) * frame + int(0.07 * sr))
        x = x[s_idx:e_idx]

    cur_rms = math.sqrt(sum(v * v for v in x) / len(x) + 1e-12)
    target_rms = 10.0 ** (TARGET_RMS_DBFS / 20.0)
    if cur_rms > 1e-6:
        gain = target_rms / cur_rms
        x = [v * gain for v in x]
    peak = max(abs(v) for v in x) if x else 0.0
    if peak > PEAK_CEIL_LINEAR:
        scale = PEAK_CEIL_LINEAR / peak
        x = [v * scale for v in x]

    # Recompute metrics on normalized output
    n_f2 = len(x) // frame
    rf2: list[float] = []
    hf_diff_e = 0.0
    tot_e = 1e-12
    for i in range(n_f2):
        seg = x[i * frame : (i + 1) * frame]
        rf2.append(math.sqrt(sum(v * v for v in seg) / frame + 1e-12))
    for i in range(1, len(x)):
        d = x[i] - x[i - 1]
        hf_diff_e += d * d
        tot_e += x[i] * x[i]
    # Simple HF proxy (normalized first-difference energy) when numpy is absent
    hf_ratio_proxy = min(1.0, hf_diff_e / (4.0 * tot_e))

    max_rf2 = max(rf2) if rf2 else 0.0
    sil_thresh = max(1e-4, max_rf2 * 0.04)
    active2 = [i for i, r in enumerate(rf2) if r >= sil_thresh]
    max_pause_frames = 0
    if len(active2) >= 2:
        run = 0
        for i in range(active2[0], active2[-1] + 1):
            if rf2[i] < sil_thresh:
                run += 1
                if run > max_pause_frames:
                    max_pause_frames = run
            else:
                run = 0
    voiced_ratio = (len(active2) / float(n_f2)) if n_f2 else 0.0
    peak_out = max(abs(v) for v in x) if x else 0.0
    rms_out = math.sqrt(sum(v * v for v in x) / len(x) + 1e-12)
    metrics = {
        "duration_s": round(len(x) / float(sr), 4),
        "n_samples": len(x),
        "n_frames_80hz": n_frames_80hz(len(x)),
        "peak_linear": round(peak_out, 5),
        "peak_db": round(20.0 * math.log10(max(peak_out, 1e-9)), 2),
        "rms_db": round(20.0 * math.log10(max(rms_out, 1e-9)), 2),
        "hf_energy_ratio_4_12k": round(hf_ratio_proxy, 5),
        "hf_metric_kind": "first_diff_proxy",
        "max_internal_pause_ms": round(max_pause_frames * 10.0, 1),
        "voiced_ratio": round(voiced_ratio, 4),
    }
    return x, metrics


def _write_wav_stdlib_pcm16(path: Path, samples: list[float], sr: int = FS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = array.array("h", (max(-32767, min(32767, int(round(s * 32767.0)))) for s in samples))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _postprocess_and_metrics_np(wav, sr: int) -> tuple[Any, dict[str, Any]]:
    import numpy as np
    from scipy.signal import resample_poly

    x = np.asarray(wav, dtype=np.float32)
    if x.ndim == 2:
        # Handle both [channels, samples] (torchaudio/MOSS) and [samples, channels] (soundfile)
        if x.shape[0] <= 2 and x.shape[1] > x.shape[0]:
            x = x.mean(axis=0)
        else:
            x = x.mean(axis=1)
    if sr != FS:
        g = math.gcd(sr, FS)
        x = resample_poly(x, FS // g, sr // g).astype(np.float32)
    x = x - float(np.mean(x))

    # Smart lead/trail silence trimming preserving 50 ms head + 70 ms tail
    frame = max(1, int(0.01 * FS))
    n_f = len(x) // frame
    if n_f >= 4:
        rms_f = np.sqrt(np.mean(x[: n_f * frame].reshape(n_f, frame) ** 2, axis=1) + 1e-12)
        thresh = max(1e-4, float(np.max(rms_f)) * 0.03)
        active = np.nonzero(rms_f >= thresh)[0]
        if len(active) > 0:
            s_idx = max(0, int(active[0]) * frame - int(0.05 * FS))
            e_idx = min(len(x), (int(active[-1]) + 1) * frame + int(0.07 * FS))
            x = x[s_idx:e_idx]

    cur_rms = float(np.sqrt(np.mean(x * x) + 1e-12))
    target_rms = 10.0 ** (TARGET_RMS_DBFS / 20.0)
    if cur_rms > 1e-6:
        x = x * (target_rms / cur_rms)
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if peak > PEAK_CEIL_LINEAR:
        x = x * (PEAK_CEIL_LINEAR / peak)

    # Metrics
    n_f2 = len(x) // frame
    max_pause_frames = 0
    voiced_ratio = 0.0
    if n_f2 >= 2:
        rf2 = np.sqrt(np.mean(x[: n_f2 * frame].reshape(n_f2, frame) ** 2, axis=1) + 1e-12)
        sil_thresh = max(1e-4, float(np.max(rf2)) * 0.04)
        active2 = np.nonzero(rf2 >= sil_thresh)[0]
        voiced_ratio = float(len(active2)) / float(n_f2)
        if len(active2) >= 2:
            run = 0
            for v in rf2[int(active2[0]) : int(active2[-1]) + 1]:
                if v < sil_thresh:
                    run += 1
                    if run > max_pause_frames:
                        max_pause_frames = run
                else:
                    run = 0

    spec = np.abs(np.fft.rfft(x)) ** 2
    freqs = np.fft.rfftfreq(len(x), d=1.0 / FS)
    hf_e = float(np.sum(spec[(freqs >= 4000.0) & (freqs <= 12000.0)]))
    tot_e = float(np.sum(spec) + 1e-12)
    peak_out = float(np.max(np.abs(x))) if len(x) else 0.0
    rms_out = float(np.sqrt(np.mean(x * x) + 1e-12))

    metrics = {
        "duration_s": round(len(x) / float(FS), 4),
        "n_samples": int(len(x)),
        "n_frames_80hz": n_frames_80hz(len(x)),
        "peak_linear": round(peak_out, 5),
        "peak_db": round(20.0 * math.log10(max(peak_out, 1e-9)), 2),
        "rms_db": round(20.0 * math.log10(max(rms_out, 1e-9)), 2),
        "hf_energy_ratio_4_12k": round(hf_e / tot_e, 5),
        "hf_metric_kind": "fft_4_12k",
        "max_internal_pause_ms": round(max_pause_frames * 10.0, 1),
        "voiced_ratio": round(voiced_ratio, 4),
    }
    return x.astype(np.float32), metrics


def _synth_dry_run(text: str, lang_type: str, gender: str, seed: int) -> list[float]:
    n_chars = max(1, len(text.strip()))
    if lang_type == "short":
        dur_s = 0.55 + (seed % 5) * 0.04
    else:
        dur_s = min(10.0, max(1.1, 0.45 + n_chars * 0.062))
    n = int(round(dur_s * FS))
    head = int(0.06 * FS)
    tail = int(0.08 * FS)
    f0 = (225.0 if gender == "female" else 128.0) * (1.0 + ((seed % 7) - 3) * 0.015)

    # Place short dips near whitespace positions so align_phonemes heuristic can lock on them
    dip_centers: list[float] = []
    if len(text) > 8:
        speech_dur = max(0.2, dur_s - 0.14)
        for idx, ch in enumerate(text):
            if ch in (" ", ",", ".", "!", "?"):
                frac = (idx + 0.5) / len(text)
                if 0.12 < frac < 0.88:
                    dip_centers.append(0.06 + frac * speech_dur)

    samples: list[float] = []
    phase_mod = (seed % 19) * 0.17
    for i in range(n):
        t = i / float(FS)
        if i < head or i >= n - tail:
            samples.append(0.0)
            continue
        env = 0.58 + 0.38 * math.sin(2.0 * math.pi * 5.2 * t + phase_mod)
        for dc in dip_centers:
            if abs(t - dc) < 0.032:
                env *= 0.06
        freq = f0 * (1.0 + 0.07 * math.sin(2.0 * math.pi * 1.4 * t + phase_mod))
        # Include harmonics up into 4-8 kHz so HF ratio reflects crispness
        sig = 0.0
        for h, amp in ((1, 0.32), (2, 0.24), (3, 0.16), (5, 0.11), (10, 0.08), (22, 0.06), (34, 0.05)):
            if h * freq < FS * 0.48:
                sig += amp * math.sin(2.0 * math.pi * h * freq * t)
        samples.append(sig * max(0.01, env) * 0.24)
    return samples


def _load_existing_keys(manifest_path: Path) -> set[tuple[str, str, int]]:
    done: set[tuple[str, str, int]] = set()
    if not manifest_path.exists():
        return done
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
            done.add((str(row["id"]), str(row["voice"]), int(row.get("attempt_k", 1))))
        except Exception:
            continue
    return done


def _resolve_device(device: str) -> str:
    if device != "auto":
        return device
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
    except ImportError:
        pass
    return "cpu"


def _load_backend(teacher: str, model_id: str | None, device: str):
    if teacher == "dry_run":
        return None
    if teacher == "voxcpm2":
        from voxcpm import VoxCPM
        mid = model_id or "openbmb/VoxCPM2"
        model = VoxCPM.from_pretrained(mid, load_denoiser=False)
        return {"kind": "voxcpm2", "model": model, "model_id": mid, "sr": int(model.tts_model.sample_rate)}
    if teacher in ("moss_v15", "moss_local_v15"):
        import importlib.util
        import torch
        from transformers import AutoModel, AutoProcessor

        default_mid = (
            "OpenMOSS-Team/MOSS-TTS-v1.5"
            if teacher == "moss_v15"
            else "OpenMOSS-Team/MOSS-TTS-Local-Transformer-v1.5"
        )
        mid = model_id or default_mid
        dev = _resolve_device(device)
        dtype = torch.bfloat16 if dev == "cuda" else torch.float32
        if dev == "cuda":
            torch.backends.cuda.enable_cudnn_sdp(False)
            torch.backends.cuda.enable_flash_sdp(True)
            torch.backends.cuda.enable_mem_efficient_sdp(True)
            torch.backends.cuda.enable_math_sdp(True)
        attn = "eager"
        if dev == "cuda" and dtype in (torch.float16, torch.bfloat16):
            if importlib.util.find_spec("flash_attn") is not None and torch.cuda.get_device_capability()[0] >= 8:
                attn = "flash_attention_2"
            else:
                attn = "sdpa"
        processor = AutoProcessor.from_pretrained(mid, trust_remote_code=True)
        processor.audio_tokenizer = processor.audio_tokenizer.to(dev)
        model = AutoModel.from_pretrained(
            mid,
            trust_remote_code=True,
            attn_implementation=attn,
            dtype=dtype,
        ).to(dev)
        model.eval()
        return {
            "kind": teacher,
            "model": model,
            "processor": processor,
            "device": dev,
            "model_id": mid,
            "sr": int(processor.model_config.sampling_rate),
        }
    raise ValueError(f"Unsupported teacher backend: {teacher}")


def _synthesize_one(
    backend: dict[str, Any] | None,
    teacher: str,
    text: str,
    lang_type: str,
    voice_info: dict[str, Any],
    voxcpm_mode: str,
    cfg_value: float,
    timesteps: int,
    seed: int,
) -> tuple[Any, int]:
    if teacher == "dry_run":
        return _synth_dry_run(text, lang_type, str(voice_info["gender"]), seed), FS

    assert backend is not None
    if teacher == "voxcpm2":
        model = backend["model"]
        ref_wav = voice_info.get("ref_wav_native") or voice_info["ref_wav_24k"]
        if voxcpm_mode == "ultimate" and voice_info.get("prompt_text"):
            wav = model.generate(
                text=text,
                prompt_wav_path=ref_wav,
                prompt_text=voice_info["prompt_text"],
                reference_wav_path=ref_wav,
                cfg_value=cfg_value,
                inference_timesteps=timesteps,
                retry_badcase=True,
                seed=seed,
            )
        else:
            wav = model.generate(
                text=text,
                reference_wav_path=ref_wav,
                cfg_value=cfg_value,
                inference_timesteps=timesteps,
                retry_badcase=True,
                seed=seed,
            )
        return wav, backend["sr"]

    # MOSS-TTS v1.5 / Local-Transformer v1.5
    import torch

    torch.manual_seed(seed)
    processor = backend["processor"]
    model = backend["model"]
    dev = backend["device"]
    ref_wav = voice_info.get("ref_wav_native") or voice_info["ref_wav_24k"]
    lang = _language_tag(lang_type)
    conv = [[processor.build_user_message(text=text, language=lang, reference=[ref_wav])]]
    batch = processor(conv, mode="generation")
    gen_kwargs: dict[str, Any] = {
        "input_ids": batch["input_ids"].to(dev),
        "attention_mask": batch["attention_mask"].to(dev),
        "max_new_tokens": 4096,
    }
    if teacher == "moss_local_v15":
        gen_kwargs.update({
            "do_sample": True,
            "audio_temperature": 1.7,
            "audio_top_p": 0.8,
            "audio_top_k": 25,
            "audio_repetition_penalty": 1.0,
        })
    with torch.no_grad():
        outputs = model.generate(**gen_kwargs)
    msgs = [m for m in processor.decode(outputs) if m is not None]
    if not msgs:
        raise RuntimeError(f"{teacher} returned empty decoded audio for: {text!r}")
    audio = msgs[0].audio_codes_list[0].detach().cpu().to(torch.float32).numpy()
    return audio, backend["sr"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate clean bilingual teacher audio (Approach 2)")
    ap.add_argument("--prompts", required=True, type=Path, help="Input prompt JSONL (preferably G2P-enriched)")
    ap.add_argument("--voices", required=True, type=Path, help="voices.json from design_voices.py")
    ap.add_argument("--teacher", required=True, choices=["voxcpm2", "moss_v15", "moss_local_v15", "dry_run"])
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--model-id", default=None)
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "mps", "cpu"])
    ap.add_argument("--voxcpm-mode", default="ultimate", choices=["ultimate", "controllable"])
    ap.add_argument("--cfg-value", type=float, default=2.0)
    ap.add_argument("--timesteps", type=int, default=12)
    ap.add_argument("--attempt-k", type=int, default=1)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--only-voices", nargs="*", default=None, help="Subset of voices (e.g. clean_female)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    args = ap.parse_args(argv)

    voices_doc = json.loads(args.voices.read_text(encoding="utf-8"))
    voices_map: dict[str, dict[str, Any]] = voices_doc["voices"]
    if args.only_voices:
        voices_map = {k: v for k, v in voices_map.items() if k in args.only_voices}
    if not voices_map:
        raise SystemExit("No matching voices found in voices.json")

    rows = [json.loads(l) for l in args.prompts.read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.limit > 0:
        rows = rows[: args.limit]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    wav_root = args.out_dir / "wavs"
    manifest_path = args.out_dir / "raw_manifest.jsonl"
    done_keys = _load_existing_keys(manifest_path) if args.resume else set()

    use_np = _has_numpy_scipy_sf()
    backend = _load_backend(args.teacher, args.model_id, args.device)

    generated = 0
    skipped = 0
    t0 = time.time()

    with manifest_path.open("a", encoding="utf-8") as mf:
        for row_idx, row in enumerate(rows):
            clip_id = str(row["id"])
            lang_type = str(row.get("lang_type", "th"))
            for voice_name, voice_info in voices_map.items():
                key = (clip_id, voice_name, args.attempt_k)
                if key in done_keys:
                    skipped += 1
                    continue
                gender = str(voice_info["gender"])
                spk_id = int(voice_info["spk_id"])
                text = _choose_text(row, voice_name, gender)
                clip_seed = int(args.seed + args.attempt_k * 1009 + row_idx + spk_id * 100003)
                raw_wav, raw_sr = _synthesize_one(
                    backend=backend,
                    teacher=args.teacher,
                    text=text,
                    lang_type=lang_type,
                    voice_info=voice_info,
                    voxcpm_mode=args.voxcpm_mode,
                    cfg_value=args.cfg_value,
                    timesteps=args.timesteps,
                    seed=clip_seed,
                )

                out_wav = wav_root / voice_name / f"{clip_id}__k{args.attempt_k}.wav"
                out_wav.parent.mkdir(parents=True, exist_ok=True)
                if use_np and args.teacher != "dry_run":
                    import soundfile as sf
                    x_24k, metrics = _postprocess_and_metrics_np(raw_wav, raw_sr)
                    sf.write(str(out_wav), x_24k, FS, subtype="FLOAT")
                elif use_np and args.teacher == "dry_run":
                    import numpy as np
                    import soundfile as sf
                    x_24k, metrics = _postprocess_and_metrics_np(np.asarray(raw_wav, dtype=np.float32), raw_sr)
                    sf.write(str(out_wav), x_24k, FS, subtype="FLOAT")
                else:
                    x_24k, metrics = _postprocess_and_metrics_stdlib(list(raw_wav), raw_sr)
                    _write_wav_stdlib_pcm16(out_wav, x_24k, FS)

                # Carry gender-specific phonemes/ids if present
                if gender == "male" and row.get("ids_m"):
                    phonemes = row.get("phonemes_m", row.get("phonemes"))
                    ids = row.get("ids_m")
                    segments = row.get("segments_m", row.get("segments"))
                elif gender == "female" and row.get("ids_f"):
                    phonemes = row.get("phonemes_f", row.get("phonemes"))
                    ids = row.get("ids_f")
                    segments = row.get("segments_f", row.get("segments"))
                else:
                    phonemes = row.get("phonemes")
                    ids = row.get("ids")
                    segments = row.get("segments")

                rec = {
                    "id": clip_id,
                    "voice": voice_name,
                    "spk_id": spk_id,
                    "gender": gender,
                    "attempt_k": int(args.attempt_k),
                    "seed": clip_seed,
                    "teacher": args.teacher,
                    "model_id": backend["model_id"] if backend else "dry_run",
                    "lang_type": lang_type,
                    "text": text,
                    "audio_path": str(out_wav.resolve()),
                    "sample_rate": FS,
                    "hard_tokens": row.get("hard_tokens", []),
                    "source": row.get("source", ""),
                    **metrics,
                }
                if phonemes is not None:
                    rec["phonemes"] = phonemes
                if ids is not None:
                    rec["ids"] = ids
                if segments is not None:
                    rec["segments"] = segments

                mf.write(json.dumps(rec, ensure_ascii=False) + "\n")
                mf.flush()
                done_keys.add(key)
                generated += 1

    elapsed = round(time.time() - t0, 2)
    print(json.dumps({
        "status": "ok",
        "teacher": args.teacher,
        "attempt_k": args.attempt_k,
        "generated": generated,
        "skipped": skipped,
        "elapsed_s": elapsed,
        "manifest": str(manifest_path),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
