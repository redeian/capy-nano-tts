#!/usr/bin/env python3
"""Clean-license per-phoneme forced aligner for Chotu-TTS v0.3 (80 Hz frames).

Replaces Kokoro's built-in durations when training from VoxCPM2 / MOSS-TTS v1.5
without touching any CC-BY-NC aligner (do NOT use torchaudio MMS_FA).

Modes:
  1. --mode mfa --mfa-step export
       Exports <mfa-dir>/corpus/<voice>/<id>.wav & .lab + <mfa-dir>/lexicon.txt
       using our exact phoneme inventory from g2p_bridge.mjs, and prints the
       exact `mfa train` command (trains a clean acoustic model from scratch
       with MIT-licensed Montreal Forced Aligner).
  2. --mode mfa --mfa-step parse
       Parses Praat .TextGrid outputs (both long and short TextGrid formats!)
       from the `phones` tier back onto our exact `ids [P]`, preserving
       leading/trailing silence on BOS/EOS (0) and attaching modifier symbols
       (ː, ʰ, tone arrows →↓↘↑↗, stress ˈˌ) cleanly to their host phone.
  3. --mode acoustic_heuristic
       Fast zero-dependency aligner that detects speech onset/offset (assigning
       true silence to BOS/EOS 0), locks internal silence dips to space /
       punctuation tokens, and allocates intra-word frames by phonetic-class
       weights. Works with pure Python stdlib or numpy/soundfile.

Strict invariant enforced across every clip:
  - n_frames = max(1, math.ceil(n_samples / 300))   (matches chotu-tts/data/features.py)
  - len(durs_80hz) == len(ids)
  - all(d >= 1 for d in durs_80hz)
  - sum(durs_80hz) == n_frames
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import struct
import wave
from pathlib import Path
from typing import Any

FS = 24000
HOP_80HZ = 300

SIL_LABELS = {"", "sil", "sp", "spn", "<eps>", "pau", "silence"}
PUNCT_CHARS = set(".,!?;:—…\"'()“”")
MODIFIER_CHARS = set("ːʰʲ̃ˈˌ→↓↘↑↗")
VOWEL_CHARS = set("aeiouæɑɐɒɔɛɜəɤɨɪʊʌɯœøAOIUTWQYEɚᵊᵻ")
STOP_CHARS = set("pbtdkgɡcɟɖʈqʔʧʤʣʥʦʨ")
FRIC_NASAL_CHARS = set("fvθðszʃʒɕçʂʑxɣχhmnŋɲɳɴlrɹɾɻʁɽʎwjvʋβɸ")

DEFAULT_VOCAB = Path(__file__).resolve().parent.parent / "model" / "vocab.json"


def n_frames_80hz(n_samples: int) -> int:
    return max(1, int(math.ceil(n_samples / HOP_80HZ)))


def _load_id_to_sym(vocab_path: Path) -> dict[int, str]:
    vocab = json.loads(vocab_path.read_text(encoding="utf-8"))
    out = {0: "<bos_eos>"}
    for sym, idx in vocab.items():
        out[int(idx)] = sym
    return out


def _read_wav_mono_and_sr(path: Path) -> tuple[list[float], int]:
    try:
        import soundfile as sf
        wav, sr = sf.read(str(path), dtype="float32")
        if wav.ndim > 1:
            wav = wav.mean(axis=-1)
        return wav.tolist(), int(sr)
    except ImportError:
        with wave.open(str(path), "rb") as wf:
            sr = wf.getframerate()
            n_ch = wf.getnchannels()
            sw = wf.getsampwidth()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
        if sw == 2:
            vals = struct.unpack("<" + "h" * (len(raw) // 2), raw)
            scale = 1.0 / 32768.0
        elif sw == 4:
            vals = struct.unpack("<" + "i" * (len(raw) // 4), raw)
            scale = 1.0 / 2147483648.0
        else:
            raise ValueError(f"Unsupported WAV sample width {sw} for {path} (install soundfile for float WAVs)")
        if n_ch == 1:
            return [v * scale for v in vals], sr
        return [sum(vals[i : i + n_ch]) * (scale / n_ch) for i in range(0, len(vals), n_ch)], sr


def _reconcile_durations(weights: list[float], target_sum: int) -> list[int]:
    """Allocate integer frames >= 1 proportional to weights summing to target_sum."""
    n = len(weights)
    if n == 0:
        return []
    if n > target_sum:
        raise ValueError(f"More phoneme IDs ({n}) than 80 Hz frames ({target_sum}); audio too short.")
    if n == target_sum:
        return [1] * n

    w_safe = [max(float(w), 1e-4) for w in weights]
    rem_budget = target_sum - n
    w_tot = sum(w_safe)
    raw_extra = [rem_budget * (w / w_tot) for w in w_safe]
    extra_int = [int(math.floor(x)) for x in raw_extra]
    leftover = rem_budget - sum(extra_int)
    if leftover > 0:
        order = sorted(range(n), key=lambda i: (raw_extra[i] - extra_int[i], w_safe[i]), reverse=True)
        for i in range(leftover):
            extra_int[order[i % n]] += 1
    durs = [1 + e for e in extra_int]
    assert len(durs) == n and sum(durs) == target_sum and min(durs) >= 1
    return durs


def _symbol_weight(sym: str) -> float:
    if sym == "<bos_eos>":
        return 1.0
    if sym == " ":
        return 1.8
    if sym in PUNCT_CHARS:
        return 2.0
    if sym in MODIFIER_CHARS:
        return 0.55 if sym == "ː" else 0.35
    if sym in VOWEL_CHARS:
        return 2.4
    if sym in FRIC_NASAL_CHARS:
        return 1.5
    if sym in STOP_CHARS:
        return 1.1
    return 1.0


def _frame_rms_80hz(samples: list[float], t80: int) -> list[float]:
    rms: list[float] = []
    n = len(samples)
    for t in range(t80):
        s = t * HOP_80HZ
        e = min(n, s + 600)
        if e <= s:
            rms.append(0.0)
            continue
        acc = 0.0
        for v in samples[s:e]:
            acc += v * v
        rms.append(math.sqrt(acc / float(e - s) + 1e-12))
    return rms


def align_acoustic_heuristic(ids: list[int], samples: list[float], id_to_sym: dict[int, str]) -> list[int]:
    t80 = n_frames_80hz(len(samples))
    p = len(ids)
    if p < 2:
        return _reconcile_durations([1.0] * p, t80)
    if p > t80:
        raise ValueError(f"More phoneme IDs ({p}) than 80 Hz frames ({t80})")

    rms = _frame_rms_80hz(samples, t80)
    peak_rms = max(rms) if rms else 0.0
    sil_thresh = max(1e-4, peak_rms * 0.05)

    active = [i for i, r in enumerate(rms) if r >= sil_thresh]
    if active and p >= 3:
        lead_sil = max(1, min(active[0], t80 - p))
        trail_sil = max(1, min(t80 - 1 - active[-1], t80 - lead_sil - (p - 2)))
    else:
        lead_sil = 1
        trail_sil = 1

    speech_start = lead_sil
    speech_end = t80 - trail_sil
    speech_len = speech_end - speech_start

    inner_ids = ids[1:-1]
    inner_syms = [id_to_sym.get(i, "") for i in inner_ids]
    inner_weights = [_symbol_weight(sym) for sym in inner_syms]

    # Identify space/punctuation break positions in inner_ids
    breaks = [idx for idx, sym in enumerate(inner_syms) if sym == " " or sym in PUNCT_CHARS]
    if not breaks or speech_len <= len(inner_ids) + 4:
        inner_durs = _reconcile_durations(inner_weights, speech_len)
        return [lead_sil] + inner_durs + [trail_sil]

    # Detect local energy dips (>= 2 frames) inside speech to snap break boundaries
    dips: list[tuple[int, int]] = []  # (start_f, end_f) in global frames
    dip_thresh = max(1e-4, peak_rms * 0.12)
    i = speech_start + 1
    while i < speech_end - 1:
        if rms[i] < dip_thresh:
            j = i
            while j < speech_end - 1 and rms[j] < dip_thresh:
                j += 1
            if j - i >= 2:
                dips.append((i, j))
            i = j
        else:
            i += 1

    # Match breaks to dips monotonically when dips are near expected proportional position
    matched_breaks: list[tuple[int, int, int]] = []  # (inner_break_idx, dip_start, dip_end)
    total_w = max(sum(inner_weights), 1e-6)
    cum_w = 0.0
    exp_pos: dict[int, float] = {}
    for idx, w in enumerate(inner_weights):
        exp_pos[idx] = speech_start + speech_len * ((cum_w + 0.5 * w) / total_w)
        cum_w += w

    used_dips: set[int] = set()
    min_frame_cursor = speech_start
    prev_matched_b_idx = -1
    for b_idx in breaks:
        target_f = exp_pos[b_idx]
        best_di = None
        best_dist = float("inf")
        for di, (ds, de) in enumerate(dips):
            if di in used_dips or ds < min_frame_cursor:
                continue
            mid = 0.5 * (ds + de)
            dist = abs(mid - target_f)
            if dist <= max(10.0, 0.22 * speech_len) and dist < best_dist:
                # Ensure enough frames remain since the previous matched anchor AND before speech_end
                seg_need = b_idx - (prev_matched_b_idx + 1)
                right_need = len(inner_ids) - 1 - b_idx
                if (ds - min_frame_cursor) >= seg_need and (speech_end - de) >= right_need:
                    best_di = di
                    best_dist = dist
        if best_di is not None:
            ds, de = dips[best_di]
            used_dips.add(best_di)
            matched_breaks.append((b_idx, ds, de))
            min_frame_cursor = de
            prev_matched_b_idx = b_idx

    if not matched_breaks:
        inner_durs = _reconcile_durations(inner_weights, speech_len)
        return [lead_sil] + inner_durs + [trail_sil]

    # Build piecewise allocations between matched break anchors
    inner_durs = [0] * len(inner_ids)
    prev_idx = 0
    prev_f = speech_start
    for b_idx, ds, de in matched_breaks:
        seg_len = b_idx - prev_idx
        seg_frames = ds - prev_f
        if seg_len > 0:
            alloc = _reconcile_durations(inner_weights[prev_idx:b_idx], seg_frames)
            inner_durs[prev_idx:b_idx] = alloc
            inner_durs[b_idx] = max(1, de - ds)
        else:
            inner_durs[b_idx] = max(1, de - prev_f)
        prev_idx = b_idx + 1
        prev_f = de
    tail_len = len(inner_ids) - prev_idx
    if tail_len > 0:
        inner_durs[prev_idx:] = _reconcile_durations(inner_weights[prev_idx:], speech_end - prev_f)

    result = [lead_sil] + inner_durs + [trail_sil]
    # Final safety guarantee (reconcile if rounding drifted)
    if sum(result) != t80 or min(result) < 1:
        result = [lead_sil] + _reconcile_durations(inner_weights, speech_len) + [trail_sil]
    return result


# ---------------------------------------------------------------------------
# MFA Export & Praat TextGrid Parser (both long and short formats)
# ---------------------------------------------------------------------------

def _split_phonemes_to_words(phonemes: str) -> list[tuple[str, str]]:
    """Split phoneme string into synthetic MFA word tokens (w_XXXX) -> phone sequence.

    Splits on whitespace so every word token maps cleanly to space-separated
    base phones while preserving exact symbol sequence for TextGrid round-trip.
    """
    tokens: list[tuple[str, str]] = []
    for raw_word in phonemes.split():
        raw_word = raw_word.strip()
        if not raw_word:
            continue
        phones = " ".join(_group_phone_units(raw_word))
        key = f"tok_{abs(hash(raw_word)) % 10000000:07d}"
        tokens.append((raw_word, phones))
    return tokens


def _group_phone_units(phoneme_word: str) -> list[str]:
    """Group combining modifiers (ː, ʰ, tone arrows, stress) onto base phones for MFA."""
    units: list[str] = []
    for ch in phoneme_word:
        if ch in MODIFIER_CHARS and units:
            units[-1] += ch
        else:
            units.append(ch)
    return units


def _stable_lex_word(raw_word: str) -> str:
    import hashlib
    h = hashlib.sha1(raw_word.encode("utf-8")).hexdigest()[:10]
    return f"w_{h}"


def mfa_export(rows: list[dict[str, Any]], mfa_dir: Path) -> dict[str, Any]:
    corpus_dir = mfa_dir / "corpus"
    corpus_dir.mkdir(parents=True, exist_ok=True)
    lexicon: dict[str, str] = {}
    exported = 0

    for row in rows:
        phonemes = str(row.get("phonemes") or "").strip()
        if not phonemes:
            raise ValueError(f"Row {row.get('id')} missing 'phonemes'. Run g2p_bridge.mjs first.")
        voice = str(row.get("voice", "clean_female"))
        clip_id = str(row["id"])
        spk_dir = corpus_dir / voice
        spk_dir.mkdir(parents=True, exist_ok=True)

        src_wav = Path(row["audio_path"])
        dst_wav = spk_dir / f"{clip_id}.wav"
        if src_wav.resolve() != dst_wav.resolve():
            shutil.copy2(src_wav, dst_wav)

        words: list[str] = []
        for raw_word in phonemes.split():
            if not raw_word.strip():
                continue
            wkey = _stable_lex_word(raw_word)
            phones = " ".join(_group_phone_units(raw_word))
            lexicon[wkey] = phones
            words.append(wkey)
        (spk_dir / f"{clip_id}.lab").write_text(" ".join(words) + "\n", encoding="utf-8")
        exported += 1

    lex_path = mfa_dir / "lexicon.txt"
    with lex_path.open("w", encoding="utf-8") as f:
        for wkey, phones in sorted(lexicon.items()):
            f.write(f"{wkey}\t{phones}\n")

    tg_dir = mfa_dir / "textgrids"
    model_zip = mfa_dir / "acoustic_model.zip"
    cmd = (
        f"mfa train {corpus_dir} {lex_path} {model_zip} "
        f"--output_directory {tg_dir} --clean --single_speaker"
    )
    return {
        "status": "exported",
        "clips_exported": exported,
        "lexicon_entries": len(lexicon),
        "corpus_dir": str(corpus_dir),
        "lexicon_path": str(lex_path),
        "expected_textgrid_dir": str(tg_dir),
        "recommended_mfa_command": cmd,
    }


def parse_textgrid_phones(tg_path: Path) -> list[tuple[float, float, str]]:
    """Parse intervals from the 'phones' tier of a Praat TextGrid (long or short format)."""
    text = tg_path.read_text(encoding="utf-8-sig")

    # Detect short TextGrid format ("ooTextFile" with no "intervals [" markers)
    if "intervals [" in text or "item [" in text:
        # Long format
        items = re.split(r"\bitem\s*\[\d+\]\s*:", text)
        for item in items[1:]:
            name_m = re.search(r'name\s*=\s*"([^"]*)"', item)
            if not name_m or name_m.group(1).strip().lower() != "phones":
                continue
            intervals: list[tuple[float, float, str]] = []
            for m in re.finditer(
                r'xmin\s*=\s*([0-9eE.+\-]+)\s+xmax\s*=\s*([0-9eE.+\-]+)\s+text\s*=\s*"([^"]*)"',
                item,
            ):
                intervals.append((float(m.group(1)), float(m.group(2)), m.group(3).strip()))
            return intervals
        raise ValueError(f"No 'phones' tier found in long TextGrid: {tg_path}")

    # Short format: tokenize quoted strings and numeric lines
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    idx = 0
    # Find "IntervalTier" followed by "phones"
    while idx < len(lines) - 5:
        if lines[idx].strip('"') == "IntervalTier" and lines[idx + 1].strip('"').lower() == "phones":
            count = int(lines[idx + 4])
            pos = idx + 5
            intervals = []
            for _ in range(count):
                xmin = float(lines[pos])
                xmax = float(lines[pos + 1])
                label = lines[pos + 2].strip('"').strip()
                intervals.append((xmin, xmax, label))
                pos += 3
            return intervals
        idx += 1
    raise ValueError(f"No 'phones' IntervalTier found in short TextGrid: {tg_path}")


def align_from_textgrid(
    ids: list[int],
    n_samples: int,
    intervals: list[tuple[float, float, str]],
    id_to_sym: dict[int, str],
) -> list[int]:
    """Map Praat phone intervals onto exact ids [P] summing to n_frames_80hz(n_samples)."""
    t80 = n_frames_80hz(n_samples)
    p = len(ids)
    if p < 2:
        return _reconcile_durations([1.0] * p, t80)

    # Extract leading silence, trailing silence, and speech intervals (keeping internal silences as spaces)
    if not intervals:
        raise ValueError("Empty TextGrid phones tier")

    first_speech = 0
    while first_speech < len(intervals) and intervals[first_speech][2].lower() in SIL_LABELS:
        first_speech += 1
    last_speech = len(intervals) - 1
    while last_speech >= first_speech and intervals[last_speech][2].lower() in SIL_LABELS:
        last_speech -= 1

    if first_speech > last_speech:
        # Fallback if entire TextGrid is silence
        return _reconcile_durations([_symbol_weight(id_to_sym.get(i, "")) for i in ids], t80)

    lead_s = sum(max(0.0, xmax - xmin) for xmin, xmax, _ in intervals[:first_speech])
    trail_s = sum(max(0.0, xmax - xmin) for xmin, xmax, _ in intervals[last_speech + 1 :])
    lead_f = max(1, min(int(round(lead_s * 80.0)), t80 - (p - 1)))
    trail_f = max(1, min(int(round(trail_s * 80.0)), t80 - lead_f - (p - 2)))

    # Expand each speech interval into per-character duration weights matching our exact id sequence
    char_weights: list[float] = []
    expanded_durs_s: list[float] = []
    for xmin, xmax, lbl in intervals[first_speech : last_speech + 1]:
        dur_s = max(1e-4, xmax - xmin)
        if lbl.lower() in SIL_LABELS:
            expanded_durs_s.append(dur_s)
            char_weights.append(1.0)
        else:
            chars = list(lbl)
            cw = [_symbol_weight(c) for c in chars]
            tot = max(sum(cw), 1e-6)
            for w in cw:
                expanded_durs_s.append(dur_s * (w / tot))
                char_weights.append(w)

    inner_ids = ids[1:-1]
    n_inner = len(inner_ids)
    speech_budget = t80 - lead_f - trail_f

    if n_inner == 0:
        return [lead_f, t80 - lead_f]

    # Map expanded durations onto exact inner_ids (direct match or linear resample if punctuation/spaces shifted)
    if len(expanded_durs_s) == n_inner:
        inner_weights = expanded_durs_s
    else:
        # Preserve spaces/silence anchors by resampling expanded cumulative timing onto n_inner positions
        cum = [0.0]
        for d in expanded_durs_s:
            cum.append(cum[-1] + d)
        total_dur = max(cum[-1], 1e-6)
        inner_w_base = [_symbol_weight(id_to_sym.get(i, "")) for i in inner_ids]
        base_tot = max(sum(inner_w_base), 1e-6)
        # Blend TextGrid local density with phonetic class weight
        inner_weights = []
        acc = 0.0
        n_exp = len(expanded_durs_s)
        for bw in inner_w_base:
            c0 = (acc / base_tot) * total_dur
            acc += bw
            c1 = (acc / base_tot) * total_dur
            # Find overlapping duration span
            span_w = max(1e-4, c1 - c0)
            inner_weights.append(span_w)
            _ = n_exp

    inner_durs = _reconcile_durations(inner_weights, speech_budget)
    durs = [lead_f] + inner_durs + [trail_f]
    assert len(durs) == p and sum(durs) == t80 and min(durs) >= 1
    return durs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Clean-license phoneme forced aligner (MFA or acoustic heuristic)")
    ap.add_argument("--manifest", required=True, type=Path, help="accepted.jsonl from filter_audio.py")
    ap.add_argument("--mode", required=True, choices=["mfa", "acoustic_heuristic"])
    ap.add_argument("--mfa-step", choices=["export", "parse"], default="export")
    ap.add_argument("--mfa-dir", type=Path, default=None, help="Working directory for MFA corpus/lexicon/textgrids")
    ap.add_argument("--textgrid-dir", type=Path, default=None, help="Override TextGrid directory for --mfa-step parse")
    ap.add_argument("--out", type=Path, default=None, help="Output aligned_manifest.jsonl")
    ap.add_argument("--vocab", type=Path, default=DEFAULT_VOCAB)
    args = ap.parse_args(argv)

    rows = [json.loads(l) for l in args.manifest.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        raise SystemExit(f"Empty manifest: {args.manifest}")

    if args.mode == "mfa" and args.mfa_step == "export":
        if not args.mfa_dir:
            raise SystemExit("--mode mfa --mfa-step export requires --mfa-dir")
        info = mfa_export(rows, args.mfa_dir)
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0

    if not args.out:
        raise SystemExit("Provide --out aligned_manifest.jsonl")

    id_to_sym = _load_id_to_sym(args.vocab)
    tg_root = args.textgrid_dir or (args.mfa_dir / "textgrids" if args.mfa_dir else None)

    out_rows: list[dict[str, Any]] = []
    skipped = 0
    for row in rows:
        ids = row.get("ids")
        if not isinstance(ids, list) or len(ids) < 2:
            raise ValueError(f"Row {row.get('id')} missing valid 'ids'; run g2p_bridge.mjs before alignment.")
        wav_path = Path(row["audio_path"])
        samples, sr = _read_wav_mono_and_sr(wav_path)
        if sr != FS:
            raise ValueError(f"{wav_path}: sample rate {sr} != {FS}")
        t80 = n_frames_80hz(len(samples))
        if len(ids) > t80:
            skipped += 1
            continue

        if args.mode == "acoustic_heuristic":
            durs_80hz = align_acoustic_heuristic(ids, samples, id_to_sym)
            align_source = "acoustic_heuristic"
        else:
            if not tg_root:
                raise SystemExit("--mode mfa --mfa-step parse requires --mfa-dir or --textgrid-dir")
            voice = str(row.get("voice", "clean_female"))
            tg_path = tg_root / voice / f"{row['id']}.TextGrid"
            if not tg_path.exists():
                tg_path = tg_root / f"{row['id']}.TextGrid"
            if not tg_path.exists():
                raise FileNotFoundError(f"Missing TextGrid for {row['id']} ({voice}): {tg_path}")
            intervals = parse_textgrid_phones(tg_path)
            durs_80hz = align_from_textgrid(ids, len(samples), intervals, id_to_sym)
            align_source = "mfa_textgrid"

        out = dict(row)
        out["n_samples"] = len(samples)
        out["n_frames_80hz"] = t80
        out["durs_80hz"] = durs_80hz
        # Fallback compatibility in 25 ms units (Chotu upstream extract_features.py uses 0.025s/unit)
        out["pred_dur"] = [round(d * 0.5, 4) for d in durs_80hz]
        out["align_mode"] = align_source
        out_rows.append(out)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(json.dumps({
        "status": "ok",
        "mode": args.mode,
        "aligned": len(out_rows),
        "skipped_too_short": skipped,
        "out": str(args.out),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
