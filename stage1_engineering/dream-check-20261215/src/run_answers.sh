#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
py="$PWD/../judge-stage1-20261119/rebuild/env/bin/python"
cpu() { env CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HOME="$PWD/work/hf_home" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 "$py" -IB "$@"; }
gpu() {
 nvidia-smi --query-gpu=index,uuid,memory.used,utilization.gpu --format=csv >checks/answers-devices.csv || true
 "$py" -IBu src/drive.py answers >logs/answers.log 2>&1
 echo 0 > logs/answers.exit
}
cpu src/screen.py
gpu
cpu src/pack.py review
cpu src/check_raw.py answers
cd cap
cpu src/allow.py
gpu
cpu src/pack_cap.py
echo FINISHED
