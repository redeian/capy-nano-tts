#!/usr/bin/env python3
"""End-to-end smoke test suite for Capy Nano TTS Approach 2 pipeline.

Runs completely on CPU with stdlib Python 3.12 + Node.js 22 (no GPU or
heavy ML libraries required). Uses a temporary directory and cleans up
after completion.
"""
from __future__ import annotations

import ast
import json
import math
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
V2_DIR = REPO_ROOT / "training_v2"
HOP_80HZ = 300


def n_frames_80hz(n_samples: int) -> int:
    return max(1, int(math.ceil(n_samples / HOP_80HZ)))


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(cmd, cwd=str(REPO_ROOT), text=True, capture_output=True)
    if res.returncode != 0:
        raise AssertionError(
            f"Command failed ({res.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return res


def _write_synthetic_textgrid_long(tg_path: Path, dur_s: float, tokens: list[str]) -> None:
    tg_path.parent.mkdir(parents=True, exist_ok=True)
    lead = 0.06
    trail = 0.08
    speech_dur = max(0.2, dur_s - lead - trail)
    step = speech_dur / max(1, len(tokens))
    intervals = [(0.0, lead, "sil")]
    cur = lead
    for tok in tokens:
        intervals.append((cur, cur + step, tok))
        cur += step
    intervals.append((cur, dur_s, "sil"))

    lines = [
        'File type = "ooTextFile"',
        'Object class = "TextGrid"',
        "",
        "xmin = 0",
        f"xmax = {dur_s:.6f}",
        "tiers? <exists>",
        "size = 1",
        "item []:",
        "    item [1]:",
        '        class = "IntervalTier"',
        '        name = "phones"',
        "        xmin = 0",
        f"        xmax = {dur_s:.6f}",
        f"        intervals: size = {len(intervals)}",
    ]
    for i, (xmin, xmax, lbl) in enumerate(intervals, 1):
        lines.extend([
            f"        intervals [{i}]:",
            f"            xmin = {xmin:.6f}",
            f"            xmax = {xmax:.6f}",
            f'            text = "{lbl}"',
        ])
    tg_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_synthetic_textgrid_short(tg_path: Path, dur_s: float, tokens: list[str]) -> None:
    tg_path.parent.mkdir(parents=True, exist_ok=True)
    lead = 0.05
    trail = 0.07
    speech_dur = max(0.2, dur_s - lead - trail)
    step = speech_dur / max(1, len(tokens))
    intervals = [(0.0, lead, "sil")]
    cur = lead
    for tok in tokens:
        intervals.append((cur, cur + step, tok))
        cur += step
    intervals.append((cur, dur_s, ""))

    lines = [
        'File type = "ooTextFile"',
        'Object class = "TextGrid"',
        "0",
        f"{dur_s:.6f}",
        "<exists>",
        "1",
        '"IntervalTier"',
        '"phones"',
        "0",
        f"{dur_s:.6f}",
        str(len(intervals)),
    ]
    for xmin, xmax, lbl in intervals:
        lines.extend([f"{xmin:.6f}", f"{xmax:.6f}", f'"{lbl}"'])
    tg_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class TestApproach2Pipeline(unittest.TestCase):
    def test_colab_notebook_validity(self) -> None:
        nb_path = V2_DIR / "capy_approach2_colab.ipynb"
        self.assertTrue(nb_path.exists(), f"Missing notebook: {nb_path}")
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        self.assertEqual(nb.get("nbformat"), 4)
        self.assertEqual(nb.get("metadata", {}).get("accelerator"), "GPU")
        self.assertEqual(nb.get("metadata", {}).get("colab", {}).get("gpuType"), "L4")
        cells = nb.get("cells", [])
        self.assertGreaterEqual(len(cells), 9)
        code_cells = [c for c in cells if c.get("cell_type") == "code"]
        self.assertEqual(len(code_cells), 8)
        for c in code_cells:
            src = "".join(c.get("source", []))
            self.assertTrue(src.strip())
            ast.parse(src, filename=f"{c.get('id', 'cell')}.py")

    def test_g2p_verify_presets_and_oov(self) -> None:
        res = _run(["node", str(V2_DIR / "g2p_bridge.mjs"), "--verify-presets"])
        data = json.loads(res.stdout.strip())
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["exact_matches"], 14)
        self.assertEqual(data["known_python_vs_js_diffs"], 4)
        self.assertEqual(data["unexpected_mismatches"], 0)
        self.assertTrue(data["tltk_oov_name_ok"])

    def test_g2p_misaki_from_dir_loader_and_error_reporting(self) -> None:
        import os

        with tempfile.TemporaryDirectory(prefix="capy_v2_misaki_") as tmp:
            tmp_p = Path(tmp)
            mock_mod = tmp_p / "mock_misaki.mjs"
            mock_mod.write_text(
                """
export function fromDir(dir) {
  return async (accent) => {
    if (accent !== "us") throw new Error("unexpected accent: " + accent);
    return (text) => {
      if (text.trim().toLowerCase() === "ai marketing") return "ˌAˈI mˈɑɹkɪtɪŋ";
      return "tˈɛst";
    };
  };
}
export function fromUrl(url) {
  throw new Error("BUG: fromUrl must not be called when fromDir is available; got " + url);
}
""".strip() + "\n",
                encoding="utf-8",
            )
            env_ok = os.environ.copy()
            env_ok["CAPY_MISAKI_MODULE"] = str(mock_mod)
            res = subprocess.run(
                [
                    "node", str(V2_DIR / "g2p_bridge.mjs"),
                    "--text", "สวัสดีค่ะ AI marketing",
                    "--en-g2p", "misaki",
                ],
                cwd=str(REPO_ROOT),
                env=env_ok,
                text=True,
                capture_output=True,
            )
            self.assertEqual(res.returncode, 0, f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
            doc = json.loads(res.stdout)
            self.assertEqual(doc["ids"][0], 0)
            self.assertEqual(doc["ids"][-1], 0)
            self.assertGreater(len(doc["ids"]), 5)
            en_segs = [s for s in doc["segments"] if s.get("kind") == "en"]
            self.assertEqual(len(en_segs), 1)
            self.assertEqual(en_segs[0]["source"], "misaki")
            self.assertEqual(en_segs[0]["phonemes"], "ˌAˈI mˈɑɹkɪtɪŋ")

            broken_mod = tmp_p / "broken_misaki.mjs"
            broken_mod.write_text(
                """
export function fromDir() {
  return async () => {
    throw new Error("simulated disk read error");
  };
}
""".strip() + "\n",
                encoding="utf-8",
            )
            env_err = os.environ.copy()
            env_err["CAPY_MISAKI_MODULE"] = str(broken_mod)
            res_err = subprocess.run(
                [
                    "node", str(V2_DIR / "g2p_bridge.mjs"),
                    "--text", "สวัสดีค่ะ AI marketing",
                    "--en-g2p", "misaki",
                ],
                cwd=str(REPO_ROOT),
                env=env_err,
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(res_err.returncode, 0)
            self.assertIn("simulated disk read error", res_err.stderr)

    def test_end_to_end_dry_run_pipeline(self) -> None:
        with tempfile.TemporaryDirectory(prefix="capy_v2_smoke_") as tmp:
            tmp_p = Path(tmp)
            prompts_dir = tmp_p / "prompts"
            voices_dir = tmp_p / "voices"
            teacher_dir = tmp_p / "teacher"
            filtered_dir = tmp_p / "filtered"
            mfa_dir = tmp_p / "mfa"

            # 1. Build prompts
            res_p = _run([sys.executable, str(V2_DIR / "build_prompts.py"), "--out-dir", str(prompts_dir)])
            summary_p = json.loads(res_p.stdout)
            self.assertEqual(summary_p["ab_bench_count"], 30)
            self.assertGreaterEqual(summary_p["starter_corpus_count"], 120)

            # Check code-switch hard words appear in ab_bench_30
            ab_rows = [json.loads(l) for l in (prompts_dir / "ab_bench_30.jsonl").read_text(encoding="utf-8").splitlines() if l]
            by_lang = {}
            for r in ab_rows:
                by_lang[r["lang_type"]] = by_lang.get(r["lang_type"], 0) + 1
            self.assertEqual(by_lang, {"th": 10, "cs": 10, "en": 10})

            # Take 6 representative prompts (2 th, 2 cs, 2 en) + 1 OOV test
            subset_path = tmp_p / "subset.jsonl"
            subset_rows = [ab_rows[0], ab_rows[3], ab_rows[10], ab_rows[11], ab_rows[20], ab_rows[21]]
            subset_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in subset_rows) + "\n", encoding="utf-8")

            # 2. G2P bridge with offline en-cache
            en_cache = tmp_p / "en_cache.json"
            en_cache.write_text(json.dumps({
                "password": "pˈæswɜɹd",
                "ai": "ˌAˈI",
                "marketing": "mˈɑɹkɪtɪŋ",
                "good morning": "ɡˈʊd mˈɔɹnɪŋ",
                "your order number forty-two is ready at counter three": "jˈʊɹ ˈɔɹdɚ nˈʌmbɚ fˈɔɹti tˈu ɪz ɹˈɛdi æt kˈWntɚ θɹˈi",
                "please reset your password and verify your email address before logging in": "plˈiz ɹˌisˈɛt jˈʊɹ pˈæswɜɹd ænd vˈɛɹɪfˌI jˈʊɹ ˈimˌAl ˌædɹˈɛs bɪfˈɔɹ lˈɔɡɪŋ ˈɪn",
            }, ensure_ascii=False), encoding="utf-8")
            g2p_path = tmp_p / "subset_g2p.jsonl"
            _run([
                "node", str(V2_DIR / "g2p_bridge.mjs"),
                "--input", str(subset_path),
                "--output", str(g2p_path),
                "--en-cache", str(en_cache),
                "--quiet",
            ])
            g2p_rows = [json.loads(l) for l in g2p_path.read_text(encoding="utf-8").splitlines() if l]
            self.assertEqual(len(g2p_rows), 6)
            for gr in g2p_rows:
                self.assertEqual(gr["ids"][0], 0)
                self.assertEqual(gr["ids"][-1], 0)
                self.assertGreater(len(gr["ids"]), 5)
                self.assertIn("segments", gr)

            # 3. Design voices (dry_run)
            _run([
                sys.executable, str(V2_DIR / "design_voices.py"),
                "--backend", "dry_run", "--out-dir", str(voices_dir),
            ])
            voices_doc = json.loads((voices_dir / "voices.json").read_text(encoding="utf-8"))
            self.assertIn("clean_female", voices_doc["voices"])
            self.assertIn("clean_male", voices_doc["voices"])

            # 4. Generate teacher audio (dry_run, resume-safe)
            _run([
                sys.executable, str(V2_DIR / "generate_teacher.py"),
                "--prompts", str(g2p_path),
                "--voices", str(voices_dir / "voices.json"),
                "--teacher", "dry_run",
                "--attempt-k", "1",
                "--out-dir", str(teacher_dir),
            ])
            # Re-run to verify resume skips all 12 clips
            res_resume = _run([
                sys.executable, str(V2_DIR / "generate_teacher.py"),
                "--prompts", str(g2p_path),
                "--voices", str(voices_dir / "voices.json"),
                "--teacher", "dry_run",
                "--attempt-k", "1",
                "--out-dir", str(teacher_dir),
            ])
            resume_info = json.loads(res_resume.stdout)
            self.assertEqual(resume_info["generated"], 0)
            self.assertEqual(resume_info["skipped"], 12)

            # 5. Filter audio (acoustic_only)
            res_f = _run([
                sys.executable, str(V2_DIR / "filter_audio.py"),
                "--raw-manifest", str(teacher_dir / "raw_manifest.jsonl"),
                "--out-dir", str(filtered_dir),
                "--asr-backend", "acoustic_only",
                "--min-hf-ratio", "0.0",
            ])
            filt_report = json.loads(res_f.stdout)
            self.assertEqual(filt_report["accepted_count"], 12)
            self.assertEqual(filt_report["retry_prompt_count"], 0)

            # 6a. Align with acoustic_heuristic + verify_manifest --pre-extract
            aligned_heur = tmp_p / "aligned_heur.jsonl"
            _run([
                sys.executable, str(V2_DIR / "align_phonemes.py"),
                "--manifest", str(filtered_dir / "accepted.jsonl"),
                "--mode", "acoustic_heuristic",
                "--out", str(aligned_heur),
            ])
            res_v1 = _run([
                sys.executable, str(V2_DIR / "verify_manifest.py"),
                "--manifest", str(aligned_heur),
                "--pre-extract",
            ])
            v1_report = json.loads(res_v1.stdout)
            self.assertEqual(v1_report["status"], "ok")
            self.assertEqual(v1_report["error_count"], 0)
            self.assertEqual(v1_report["rows_checked"], 12)

            # Verify strict ceil frame formula directly on non-multiple-of-300 WAV
            aligned_rows = [json.loads(l) for l in aligned_heur.read_text(encoding="utf-8").splitlines() if l]
            for r in aligned_rows:
                with wave.open(r["audio_path"], "rb") as wf:
                    ns = wf.getnframes()
                self.assertEqual(sum(r["durs_80hz"]), n_frames_80hz(ns))
                self.assertEqual(len(r["durs_80hz"]), len(r["ids"]))
                self.assertGreaterEqual(min(r["durs_80hz"]), 1)

            # 6b. MFA export + synthetic Praat TextGrid round-trip (long AND short formats)
            res_mfa_exp = _run([
                sys.executable, str(V2_DIR / "align_phonemes.py"),
                "--manifest", str(filtered_dir / "accepted.jsonl"),
                "--mode", "mfa", "--mfa-step", "export",
                "--mfa-dir", str(mfa_dir),
            ])
            exp_info = json.loads(res_mfa_exp.stdout)
            self.assertEqual(exp_info["clips_exported"], 12)
            self.assertTrue(Path(exp_info["lexicon_path"]).exists())

            tg_dir = mfa_dir / "textgrids"
            accepted_rows = [json.loads(l) for l in (filtered_dir / "accepted.jsonl").read_text(encoding="utf-8").splitlines() if l]
            for idx, r in enumerate(accepted_rows):
                dur_s = r["n_samples"] / 24000.0
                # Alternate long and short Praat TextGrid formats
                tokens = [ch for ch in r["phonemes"].replace(" ", "") if ch]
                tg_path = tg_dir / r["voice"] / f"{r['id']}.TextGrid"
                if idx % 2 == 0:
                    _write_synthetic_textgrid_long(tg_path, dur_s, tokens)
                else:
                    _write_synthetic_textgrid_short(tg_path, dur_s, tokens)

            aligned_mfa = tmp_p / "aligned_mfa.jsonl"
            _run([
                sys.executable, str(V2_DIR / "align_phonemes.py"),
                "--manifest", str(filtered_dir / "accepted.jsonl"),
                "--mode", "mfa", "--mfa-step", "parse",
                "--mfa-dir", str(mfa_dir),
                "--out", str(aligned_mfa),
            ])
            res_v2 = _run([
                sys.executable, str(V2_DIR / "verify_manifest.py"),
                "--manifest", str(aligned_mfa),
                "--pre-extract",
            ])
            v2_report = json.loads(res_v2.stdout)
            self.assertEqual(v2_report["status"], "ok")
            self.assertEqual(v2_report["error_count"], 0)
            self.assertEqual(v2_report["rows_checked"], 12)


if __name__ == "__main__":
    unittest.main(verbosity=2)
