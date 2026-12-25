#!/usr/bin/env bash
# Upgraded 3-stage (+ Stage 2b full predictor) Chotu-TTS v0.3 training recipe
# for Capy Nano TTS Approach 2 (clean Apache-2.0 bilingual 48->24 kHz teacher).
#
# Key upgrades over v0.2/v0.2.3:
#   - Longer Stage 1/2/2b predictor convergence on higher-clarity bilingual data
#   - Stage 3 E2E Vocoder + Predictor trained for 20,000 steps (vs 2,000 in v0.2)
#     with --freeze-pred-steps 5000 warm-up + WeSpeaker WSS + UTMOS losses
#   - Keeps exact 806,015-param Chotu-TTS v0.3 streaming graph (3.69 MB ONNX FP32)
#
# Usage:
#   CHOTU_DIR=/path/to/chotu-tts \
#   MANIFEST=out/features/manifest_with_feats.jsonl \
#   OUT_DIR=runs/capy_v3_approach2 \
#   DEVICE=cuda AMP=bf16 \
#   bash training_v2/run_chotu_train.sh
#
# Optional env vars:
#   PY=python3
#   VOCAB=/path/to/capy-nano-tts/model/vocab.json
#   INIT_PRED=/path/to/chotu_v03_base.pt    # optional starting predictor ckpt
#   INIT_VOC=/path/to/chotu_v03_base.pt     # optional starting vocoder ckpt
#   S1_STEPS=5000 S2_STEPS=35000 S2B_STEPS=40000 S3_STEPS=20000
#   S3_FREEZE_PRED=5000 DISC_SIZE=medium
#   W_WSS=2.0 WSS_EVERY=4 W_UTMOS=1.0 UTMOS_EVERY=4
#   SKIP_EXPORT=0

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

CHOTU_DIR="${CHOTU_DIR:?Set CHOTU_DIR to your cloned KingNish24/chotu-tts directory}"
MANIFEST="${MANIFEST:?Set MANIFEST to out/features/manifest_with_feats.jsonl}"
OUT_DIR="${OUT_DIR:-${REPO_ROOT}/runs/capy_v3_approach2}"
VOCAB="${VOCAB:-${REPO_ROOT}/model/vocab.json}"
PY="${PY:-python3}"

DEVICE="${DEVICE:-cuda}"
AMP="${AMP:-none}"
THREADS="${THREADS:-4}"
DISC_SIZE="${DISC_SIZE:-medium}"

BATCH="${BATCH:-8}"
CROP="${CROP:-128}"
E2E_BATCH="${E2E_BATCH:-4}"
E2E_CROP="${E2E_CROP:-96}"

S1_STEPS="${S1_STEPS:-5000}"
S2_STEPS="${S2_STEPS:-35000}"
S2B_STEPS="${S2B_STEPS:-40000}"
S3_STEPS="${S3_STEPS:-20000}"
S3_FREEZE_PRED="${S3_FREEZE_PRED:-5000}"

W_MEL="${W_MEL:-15.0}"
W_SPEC="${W_SPEC:-1.0}"
W_WSS="${W_WSS:-2.0}"
WSS_EVERY="${WSS_EVERY:-4}"
W_UTMOS="${W_UTMOS:-1.0}"
UTMOS_EVERY="${UTMOS_EVERY:-4}"
SKIP_EXPORT="${SKIP_EXPORT:-0}"

export PYTHONPATH="${CHOTU_DIR}/src:${CHOTU_DIR}:${PYTHONPATH:-}"

if [[ ! -f "${MANIFEST}" ]]; then
  echo "[error] Manifest not found: ${MANIFEST}" >&2
  exit 1
fi
if [[ ! -f "${CHOTU_DIR}/training/train.py" ]]; then
  echo "[error] Chotu-TTS training script not found under ${CHOTU_DIR}/training/train.py" >&2
  exit 1
fi

mkdir -p "${OUT_DIR}"
echo "[info] Starting Approach 2 Chotu-TTS training -> ${OUT_DIR}"
echo "[info] device=${DEVICE} amp=${AMP} disc=${DISC_SIZE} steps=(S1:${S1_STEPS}, S2:${S2_STEPS}, S2b:${S2B_STEPS}, S3:${S3_STEPS})"

# Verify manifest contract before burning compute
"${PY}" "${SCRIPT_DIR}/verify_manifest.py" --manifest "${MANIFEST}" --vocab "${VOCAB}"

# ── Stage 1: Duration path ──────────────────────────────────────────
S1_DIR="${OUT_DIR}/s1_dur"
S1_ARGS=(
  "${CHOTU_DIR}/training/train.py"
  --manifest "${MANIFEST}"
  --out-dir "${S1_DIR}"
  --stage 1 --dur-loss mse
  --steps "${S1_STEPS}"
  --batch-size "${BATCH}" --crop-frames "${CROP}"
  --lr 2e-4 --warmup-steps 100 --lr-schedule cosine
  --device "${DEVICE}" --amp "${AMP}" --threads "${THREADS}"
  --save-every 1000 --val-every 500
)
if [[ -n "${INIT_PRED:-}" ]]; then
  S1_ARGS+=(--resume "${INIT_PRED}")
fi
echo "[stage 1] Duration path -> ${S1_DIR}"
"${PY}" "${S1_ARGS[@]}"

# ── Stage 2: Decoder path ───────────────────────────────────────────
S2_DIR="${OUT_DIR}/s2_dec"
echo "[stage 2] Decoder path -> ${S2_DIR}"
"${PY}" "${CHOTU_DIR}/training/train.py" \
  --manifest "${MANIFEST}" \
  --out-dir "${S2_DIR}" \
  --stage 2 \
  --resume "${S1_DIR}/checkpoints/v03_s1_latest.pt" \
  --steps "${S2_STEPS}" \
  --batch-size "${BATCH}" --crop-frames "${CROP}" \
  --lr 2e-4 --lr-schedule cosine \
  --device "${DEVICE}" --amp "${AMP}" --threads "${THREADS}" \
  --save-every 2000 --val-every 1000

# ── Stage 2b: Full predictor (voice table frozen) ───────────────────
S2B_DIR="${OUT_DIR}/s2b_full_pred"
echo "[stage 2b] Full predictor -> ${S2B_DIR}"
"${PY}" "${CHOTU_DIR}/training/train.py" \
  --manifest "${MANIFEST}" \
  --out-dir "${S2B_DIR}" \
  --stage 3 \
  --resume "${S2_DIR}/checkpoints/v03_s2_latest.pt" \
  --steps "${S2B_STEPS}" \
  --batch-size "${BATCH}" --crop-frames "${CROP}" \
  --lr 1e-4 --lr-schedule cosine \
  --device "${DEVICE}" --amp "${AMP}" --threads "${THREADS}" \
  --save-every 2000 --val-every 1000

# ── Stage 3: End-to-end predictor + vocoder (key clarity upgrade) ───
S3_DIR="${OUT_DIR}/s3_voc_e2e"
S3_ARGS=(
  "${CHOTU_DIR}/training/train_vocoder.py"
  --manifest "${MANIFEST}"
  --out-dir "${S3_DIR}"
  --stage 3
  --init-predictor "${S2B_DIR}/checkpoints/v03_s3_latest.pt"
  --steps "${S3_STEPS}"
  --freeze-pred-steps "${S3_FREEZE_PRED}"
  --batch-size "${E2E_BATCH}" --crop-frames "${E2E_CROP}"
  --lr-g 1e-4 --lr-voc-mult 0.5
  --disc-size "${DISC_SIZE}"
  --w-mel "${W_MEL}" --w-spec "${W_SPEC}"
  --w-wss "${W_WSS}" --wss-every "${WSS_EVERY}"
  --w-utmos "${W_UTMOS}" --utmos-every "${UTMOS_EVERY}"
  --eval-wss --eval-utmos --eval-every 1000
  --device "${DEVICE}" --amp "${AMP}" --threads "${THREADS}"
  --save-every 2000
)
if [[ -n "${INIT_VOC:-}" ]]; then
  S3_ARGS+=(--init-ckpt "${INIT_VOC}")
fi
echo "[stage 3] E2E Vocoder + Predictor -> ${S3_DIR}"
"${PY}" "${S3_ARGS[@]}"

# ── Streaming ONNX Export (FP32) ────────────────────────────────────
if [[ "${SKIP_EXPORT}" != "1" ]]; then
  EXPORT_DIR="${OUT_DIR}/export_onnx"
  FINAL_CKPT="${S3_DIR}/checkpoints/v03_s3_latest.pt"
  echo "[export] Streaming ONNX -> ${EXPORT_DIR}"
  "${PY}" "${CHOTU_DIR}/training/export_onnx.py" \
    --ckpt "${FINAL_CKPT}" \
    --vocab "${VOCAB}" \
    --out-dir "${EXPORT_DIR}"
  ls -lh "${EXPORT_DIR}"/*.onnx || true
fi

echo "[done] Approach 2 pipeline complete -> ${OUT_DIR}"
