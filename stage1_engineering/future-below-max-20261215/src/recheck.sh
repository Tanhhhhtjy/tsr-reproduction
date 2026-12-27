#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 TRANSFORMERS_OFFLINE=1
(cd ../future-tie-audit-20261215 && sha256sum --quiet -c SHA256SUMS)
python3 -IB src/join.py
python3 -IB src/verify.py
python3 -IB src/extent.py
python3 -IB src/example.py
