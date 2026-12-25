#!/usr/bin/env python3
"""Best-of-K quality filter & rejection sampler following arXiv:2609.03502.

Checks:
  1. Acoustic hygiene (always on):
     - Duration bounds (0.35s - 15.0s; relaxed 0.18s - 3.5s for lang_type="short")
     - Peak clipping (< 0.995)
     - Minimum high-frequency energy ratio (4-12 kHz crispness; configurable)
     - Max internal silence (<= 380 ms for non-comma clauses to catch intra-word pauses)
     - Speaking rate (phonemes or chars per voiced second within ±25% of voice median
       once >= 10 clips exist for that voice)
  2. Pluggable ASR content verifier (--asr-backend):
     - acoustic_only: no ASR model loaded (fast triage / offline CI)
     - ctc_dual:      Thai CTC (typhoon-ai/typhoon-whisper-large-v3-ctc or
                      airesearch/wav2vec2-large-xlsr-53-th [FILTER-ONLY, CC-BY-SA-4.0])
                      + English CTC (facebook/wav2vec2-base-960h [Apache-2.0])
     - qwen3_asr:     Qwen/Qwen3-ASR-0.6B (Apache-2.0) bilingual ASR
     - whisper:       faster-whisper large-v3-turbo (MIT)
  3. Optional speaker similarity (--speaker-sim):
     - Cosine similarity to voices.json reference via speechbrain/spkrec-ecapa-voxceleb
       (Apache-2.0) or WeSpeaker.

Aggregates multiple attempt_k takes per (id, voice), selects the best passing take
into accepted.jsonl, writes remaining failed prompts with attempt_k < max_k into
retry_prompts.jsonl, and writes filter_report.json.

Usage:
  python3 training_v2/filter_audio.py \\
    --raw-manifest out/teacher/raw_manifest.jsonl \\
    --out-dir out/filtered \\
    --asr-backend ctc_dual --max-k 4
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def _norm_text(s: str) -> str:
    return re.sub(r"[\s.,!?;:\"'“”‘’()\[\]\-–—_/]+", "", s.lower())


def _char_error_rate(ref: str, hyp: str) -> float:
    a = _norm_text(ref)
    b = _norm_text(hyp)
    if not a:
        return 0.0 if not b else 1.0
    # Levenshtein distance (O(len(b)) memory)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return min(2.0, prev[len(b)] / float(len(a)))


def _hard_tokens_missing(hard_tokens: list[str], transcript: str) -> list[str]:
    if not hard_tokens:
        return []
    hyp_norm = _norm_text(transcript)
    missing: list[str] = []
    for tok in hard_tokens:
        t_norm = _norm_text(tok)
        if not t_norm:
            continue
        if t_norm not in hyp_norm:
            missing.append(tok)
    return missing


def _speaking_rate(row: dict[str, Any]) -> float:
    voiced_s = max(0.05, float(row.get("duration_s", 0.0)) * max(0.05, float(row.get("voiced_ratio", 0.7))))
    ids = row.get("ids")
    if isinstance(ids, list) and len(ids) > 2:
        n_units = len(ids) - 2
    else:
        n_units = max(1, len(str(row.get("text", "")).strip()))
    return n_units / voiced_s


class ASRVerifier:
    def __init__(self, backend: str, thai_ctc_model: str, en_ctc_model: str, device: str):
        self.backend = backend
        self.thai_ctc_model = thai_ctc_model
        self.en_ctc_model = en_ctc_model
        self.device = device
        self._th_pipe = None
        self._en_pipe = None
        self._qwen = None
        self._whisper = None

    def _resolve_device_idx(self) -> int:
        if self.device == "cuda":
            return 0
        if self.device == "auto":
            try:
                import torch
                return 0 if torch.cuda.is_available() else -1
            except ImportError:
                return -1
        return -1

    def transcribe(self, audio_path: str, lang_type: str) -> str:
        if self.backend == "acoustic_only":
            return ""
        if self.backend == "ctc_dual":
            from transformers import pipeline
            dev_idx = self._resolve_device_idx()
            if lang_type == "en":
                if self._en_pipe is None:
                    self._en_pipe = pipeline("automatic-speech-recognition", model=self.en_ctc_model, device=dev_idx)
                return str(self._en_pipe(audio_path)["text"])
            if self._th_pipe is None:
                self._th_pipe = pipeline("automatic-speech-recognition", model=self.thai_ctc_model, device=dev_idx)
            return str(self._th_pipe(audio_path)["text"])
        if self.backend == "qwen3_asr":
            if self._qwen is None:
                from transformers import pipeline
                dev_idx = self._resolve_device_idx()
                self._qwen = pipeline("automatic-speech-recognition", model="Qwen/Qwen3-ASR-0.6B", device=dev_idx, trust_remote_code=True)
            return str(self._qwen(audio_path)["text"])
        if self.backend == "whisper":
            if self._whisper is None:
                from faster_whisper import WhisperModel
                dev = "cuda" if self._resolve_device_idx() >= 0 else "cpu"
                ctype = "float16" if dev == "cuda" else "int8"
                self._whisper = WhisperModel("turbo", device=dev, compute_type=ctype)
            lang = "en" if lang_type == "en" else "th"
            segs, _ = self._whisper.transcribe(audio_path, language=lang, beam_size=1)
            return " ".join(s.text.strip() for s in segs).strip()
        raise ValueError(f"Unsupported ASR backend: {self.backend}")


class SpeakerSimScorer:
    def __init__(self, voices_json: Path, device: str):
        from speechbrain.inference.speaker import EncoderClassifier
        import soundfile as sf
        import torch
        from scipy.signal import resample_poly

        self.sf = sf
        self.torch = torch
        self.resample_poly = resample_poly
        dev = "cuda" if (device == "cuda" or (device == "auto" and torch.cuda.is_available())) else "cpu"
        self.model = EncoderClassifier.from_hparams(
            source="speechbrain/spkrec-ecapa-voxceleb",
            run_opts={"device": dev},
        )
        self.ref_embs: dict[str, Any] = {}
        doc = json.loads(voices_json.read_text(encoding="utf-8"))
        for vname, vinfo in doc["voices"].items():
            ref_path = vinfo.get("ref_wav_24k") or vinfo.get("ref_wav_native")
            self.ref_embs[vname] = self._embed(ref_path)

    def _embed(self, wav_path: str):
        wav, sr = self.sf.read(wav_path, dtype="float32")
        if wav.ndim > 1:
            wav = wav.mean(axis=-1)
        if sr != 16000:
            g = math.gcd(sr, 16000)
            wav = self.resample_poly(wav, 16000 // g, sr // g).astype("float32")
        t = self.torch.from_numpy(wav).unsqueeze(0)
        with self.torch.no_grad():
            emb = self.model.encode_batch(t).squeeze().float()
            emb = emb / (emb.norm() + 1e-8)
        return emb

    def similarity(self, voice: str, wav_path: str) -> float:
        emb = self._embed(wav_path)
        ref = self.ref_embs[voice]
        return float((emb * ref).sum().item())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Filter & Best-of-K select clean bilingual teacher clips")
    ap.add_argument("--raw-manifest", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--asr-backend", default="acoustic_only", choices=["acoustic_only", "ctc_dual", "qwen3_asr", "whisper"])
    ap.add_argument("--thai-ctc-model", default="typhoon-ai/typhoon-whisper-large-v3-ctc",
                    help="Thai CTC verifier (eval/filter only; alt: airesearch/wav2vec2-large-xlsr-53-th)")
    ap.add_argument("--en-ctc-model", default="facebook/wav2vec2-base-960h", help="English CTC verifier (Apache-2.0)")
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--voices", type=Path, default=None, help="voices.json (required if --speaker-sim)")
    ap.add_argument("--speaker-sim", action="store_true", help="Check ECAPA-TDNN cosine similarity to reference")
    ap.add_argument("--min-speaker-sim", type=float, default=0.72)
    ap.add_argument("--min-dur", type=float, default=0.35)
    ap.add_argument("--max-dur", type=float, default=15.0)
    ap.add_argument("--max-peak", type=float, default=0.995)
    ap.add_argument("--min-hf-ratio", type=float, default=0.002, help="Min 4-12 kHz HF energy ratio (0 disables)")
    ap.add_argument("--max-internal-pause-ms", type=float, default=380.0)
    ap.add_argument("--rate-tol", type=float, default=0.25, help="Allowed ± deviation from per-voice median rate")
    ap.add_argument("--max-cer-th", type=float, default=0.12)
    ap.add_argument("--max-cer-en", type=float, default=0.08)
    ap.add_argument("--max-cer-cs", type=float, default=0.18)
    ap.add_argument("--max-k", type=int, default=4, help="Max attempts before giving up on a prompt")
    ap.add_argument("--require-hard-tokens", action=argparse.BooleanOptionalAction, default=True)
    args = ap.parse_args(argv)

    rows = [json.loads(l) for l in args.raw_manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        raise SystemExit(f"Empty raw manifest: {args.raw_manifest}")

    # Compute per-voice median speaking rate (excluding short character echo clips)
    rates_by_voice: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if r.get("lang_type") != "short":
            rates_by_voice[str(r["voice"])].append(_speaking_rate(r))
    median_rate: dict[str, float] = {
        v: statistics.median(vals) for v, vals in rates_by_voice.items() if len(vals) >= 10
    }

    asr = ASRVerifier(args.asr_backend, args.thai_ctc_model, args.en_ctc_model, args.device)
    spk_scorer = None
    if args.speaker_sim:
        if not args.voices:
            raise SystemExit("--speaker-sim requires --voices voices.json")
        spk_scorer = SpeakerSimScorer(args.voices, args.device)

    reject_counts: Counter[str] = Counter()
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    for r in rows:
        reasons: list[str] = []
        audio_path = Path(r["audio_path"])
        if not audio_path.exists():
            reasons.append("missing_audio")
        lang_type = str(r.get("lang_type", "th"))
        dur = float(r.get("duration_s", 0.0))
        min_d = 0.18 if lang_type == "short" else args.min_dur
        max_d = 3.5 if lang_type == "short" else args.max_dur
        if dur < min_d:
            reasons.append("too_short")
        if dur > max_d:
            reasons.append("too_long")

        peak = float(r.get("peak_linear", 0.0))
        if peak >= args.max_peak:
            reasons.append("clipping")

        hf = float(r.get("hf_energy_ratio_4_12k", 0.0))
        if args.min_hf_ratio > 0 and hf < args.min_hf_ratio and lang_type != "short":
            reasons.append("low_hf_sharpness")

        text = str(r.get("text", ""))
        has_clause_punct = bool(re.search(r"[,.;!?]", text))
        pause_limit = args.max_internal_pause_ms * (1.8 if has_clause_punct else 1.0)
        if float(r.get("max_internal_pause_ms", 0.0)) > pause_limit:
            reasons.append("internal_pause")

        voice = str(r["voice"])
        rate = _speaking_rate(r)
        if lang_type != "short" and voice in median_rate:
            med = median_rate[voice]
            if med > 0 and abs(rate - med) / med > args.rate_tol:
                reasons.append("speaking_rate_outlier")

        cer = 0.0
        transcript = ""
        missing_hard: list[str] = []
        if args.asr_backend != "acoustic_only" and "missing_audio" not in reasons and lang_type != "short":
            transcript = asr.transcribe(str(audio_path), lang_type)
            cer = _char_error_rate(text, transcript)
            max_cer = args.max_cer_en if lang_type == "en" else (args.max_cer_cs if lang_type == "cs" else args.max_cer_th)
            if cer > max_cer:
                reasons.append("high_cer")
            if args.require_hard_tokens:
                missing_hard = _hard_tokens_missing(r.get("hard_tokens", []), transcript)
                if missing_hard:
                    reasons.append("missing_hard_token")

        spk_sim = None
        if spk_scorer is not None and "missing_audio" not in reasons:
            spk_sim = spk_scorer.similarity(voice, str(audio_path))
            if spk_sim < args.min_speaker_sim:
                reasons.append("low_speaker_sim")

        for reason in reasons:
            reject_counts[reason] += 1

        # Higher score is better when selecting best take across attempts
        quality_score = (
            (1.0 - min(cer, 1.0)) * 3.0
            + min(hf * 10.0, 1.0)
            + (0.5 if spk_sim is None else spk_sim)
            - float(r.get("max_internal_pause_ms", 0.0)) / 1000.0
        )

        enriched = dict(r)
        enriched["filter_passed"] = len(reasons) == 0
        enriched["reject_reasons"] = reasons
        enriched["speaking_rate"] = round(rate, 3)
        enriched["cer"] = round(cer, 4) if args.asr_backend != "acoustic_only" else None
        enriched["asr_transcript"] = transcript if args.asr_backend != "acoustic_only" else None
        enriched["missing_hard_tokens"] = missing_hard
        enriched["speaker_sim"] = round(spk_sim, 4) if spk_sim is not None else None
        enriched["quality_score"] = round(quality_score, 4)
        grouped[(str(r["id"]), voice)].append(enriched)

    accepted: list[dict[str, Any]] = []
    retry_prompts: dict[str, dict[str, Any]] = {}
    exhausted = 0

    for (clip_id, voice), takes in sorted(grouped.items()):
        passing = [t for t in takes if t["filter_passed"]]
        if passing:
            best = max(passing, key=lambda t: t["quality_score"])
            accepted.append(best)
        else:
            max_attempt = max(int(t.get("attempt_k", 1)) for t in takes)
            if max_attempt < args.max_k:
                sample = takes[0]
                entry = retry_prompts.setdefault(clip_id, {
                    "id": clip_id,
                    "text": sample["text"],
                    "lang_type": sample.get("lang_type", "th"),
                    "hard_tokens": sample.get("hard_tokens", []),
                    "source": sample.get("source", ""),
                    "failed_voices": [],
                    "next_attempt_k": max_attempt + 1,
                })
                if voice not in entry["failed_voices"]:
                    entry["failed_voices"].append(voice)
                if sample.get("gender") == "female":
                    entry["text_f"] = sample["text"]
                    if sample.get("ids") is not None:
                        entry["ids_f"] = sample["ids"]
                        entry["phonemes_f"] = sample.get("phonemes")
                        entry["segments_f"] = sample.get("segments")
                elif sample.get("gender") == "male":
                    entry["text_m"] = sample["text"]
                    if sample.get("ids") is not None:
                        entry["ids_m"] = sample["ids"]
                        entry["phonemes_m"] = sample.get("phonemes")
                        entry["segments_m"] = sample.get("segments")
                entry["next_attempt_k"] = max(entry["next_attempt_k"], max_attempt + 1)
            else:
                exhausted += 1

    args.out_dir.mkdir(parents=True, exist_ok=True)
    accepted_path = args.out_dir / "accepted.jsonl"
    retry_path = args.out_dir / "retry_prompts.jsonl"
    report_path = args.out_dir / "filter_report.json"

    with accepted_path.open("w", encoding="utf-8") as f:
        for row in accepted:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    with retry_path.open("w", encoding="utf-8") as f:
        for row in retry_prompts.values():
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    report = {
        "total_takes": len(rows),
        "unique_id_voice_pairs": len(grouped),
        "accepted_count": len(accepted),
        "retry_prompt_count": len(retry_prompts),
        "exhausted_pairs": exhausted,
        "asr_backend": args.asr_backend,
        "speaker_sim_enabled": bool(args.speaker_sim),
        "reject_reason_counts": dict(reject_counts),
        "median_speaking_rate_by_voice": {k: round(v, 3) for k, v in median_rate.items()},
        "accepted_path": str(accepted_path),
        "retry_prompts_path": str(retry_path),
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
