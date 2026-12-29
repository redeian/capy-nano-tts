#!/usr/bin/env python3
"""Regenerate docs/audio preset MP3s from the shipped 0.99 MB INT8_MIN ONNX model.

Uses prompt_ids.json (same phoneme IDs as the browser) with chunk_init=36 and +8 per step,
matching docs/app.js. Requires onnxruntime, numpy and ffmpeg.
"""
from __future__ import annotations
import argparse, json, subprocess, tempfile
from pathlib import Path
import numpy as np
import onnxruntime as ort

STATES = ["enc_kv", "dec_kv", "enc_pos", "dec_pos", "stem_buf", "conv_buf", "phase_state", "ola_tail", "noise_pos"]
FS = 24000

def synth(sess, infos, out_names, ids, voice, chunk_init=36, chunk_step=8):
    states = {}
    for name in STATES:
        info = infos[name]
        shape = [d if isinstance(d, int) else 1 for d in info.shape]
        states[name] = np.zeros(shape, dtype=np.int64 if "int64" in info.type else np.float32)
    pos, chunk, aud = 0, chunk_init, []
    while pos < len(ids):
        commit = min(chunk, len(ids) - pos)
        window = ids[pos:min(len(ids), pos + commit + 8)]
        out = sess.run(None, {"phoneme_chunk": np.array([window], dtype=np.int64), "voice_vec": voice,
                              "commit_len": np.array([commit], dtype=np.int64), **states})
        om = dict(zip(out_names, out))
        aud.append(np.asarray(om["audio_chunk"], dtype=np.float32).reshape(-1))
        for name in STATES:
            if om.get(f"new_{name}") is not None: states[name] = om[f"new_{name}"]
        pos += commit; chunk += chunk_step
    return np.concatenate(aud).astype(np.float32)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", type=Path, default=Path("docs/model/capy_nano_tts_stream_int8_min_perrow.onnx"))
    ap.add_argument("--prompts", type=Path, default=Path("docs/model/prompt_ids.json"))
    ap.add_argument("--voices-dir", type=Path, default=Path("docs/model/voices"))
    ap.add_argument("--out-dir", type=Path, default=Path("docs/audio/voices"))
    ap.add_argument("--manifest", type=Path, default=Path("docs/audio/manifest.json"))
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    prompts = json.loads(args.prompts.read_text(encoding="utf-8"))
    so = ort.SessionOptions(); so.intra_op_num_threads = 2; so.inter_op_num_threads = 1
    sess = ort.InferenceSession(str(args.model), sess_options=so, providers=["CPUExecutionProvider"])
    infos = {i.name: i for i in sess.get_inputs()}; out_names = [o.name for o in sess.get_outputs()]
    import soundfile as sf
    files = []
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        for vi, vname in enumerate(["clean_female", "clean_male"]):
            voice = np.fromfile(args.voices_dir / f"{vname}.bin", dtype=np.float32).reshape(1, 224).copy()
            for row in prompts:
                ids = [int(x) for x in (row["ids_f"] if vi == 0 else row["ids_m"])]
                audio = synth(sess, infos, out_names, ids, voice)
                wav = Path(td) / f"voice{vi}_{row['key']}.wav"
                sf.write(str(wav), audio, FS, subtype="PCM_16")
                mp3 = args.out_dir / f"voice{vi}_{row['key']}.mp3"
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ar", "24000", "-ac", "1", "-b:a", "128k", str(mp3)], check=True)
                dur = round(len(audio) / FS, 2)
                files.append({"file": f"audio/voices/{mp3.name}", "voice_id": vi, "voice": vname, "key": row["key"], "duration": dur})
                print(f"voice{vi}_{row['key']} {dur:.2f}s", flush=True)
    # Preserve text metadata, replace files list.
    m = json.loads(args.manifest.read_text(encoding="utf-8"))
    # Order same as existing manifest if possible
    old_order = [f["file"] for f in m.get("files", [])]
    byfile = {x["file"]: x for x in files}
    merged = [byfile.get(f, m["files"][i]) for i, f in enumerate(old_order)] if old_order else files
    if len(merged) != len(files):
        merged = files
    m["files"] = merged
    m["model"] = "capy_nano_tts_stream_int8_min_perrow.onnx"
    m["chunk_init"] = 36
    m["note"] = "Regenerated 2026-12-29 with the shipped v0.2.5 0.99 MB INT8_MIN model (chunk_init=36); website default voice clean_male."
    args.manifest.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", len(files), "mp3 files")

if __name__ == "__main__":
    main()
