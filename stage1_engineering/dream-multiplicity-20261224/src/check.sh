#!/bin/bash
set -eu -o pipefail
umask 077
cd -- "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
py=../judge-stage1-20261119/rebuild/env/bin/python
if [ -e SHA256SUMS ];then sha256sum --quiet -c SHA256SUMS;fi
"$py" -IBu src/count.py >/dev/null
"$py" -IBu src/check.py
if [ -e SHA256SUMS ];then sha256sum --quiet -c SHA256SUMS;fi
