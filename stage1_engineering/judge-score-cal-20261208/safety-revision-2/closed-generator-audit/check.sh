#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1
python3 -B src/cpu_check.py
