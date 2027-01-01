#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" NVIDIA_VISIBLE_DEVICES=void PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TORCH_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAYON_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false HF_HUB_OFFLINE=1
py=../judge-stage1-20261119/rebuild/env/bin/python
test -f runtime/inference-seal.json
test -s logs/released.json
test -s verification/stage0.json
steps="account closeout verify_training decode ifeval gsm gsm_diagnostic transitions rejudge statistics_m2 verify_benchmarks paired_detail decision assemble check_report index"
for check in "$@";do [[ " $steps " == *" $check "* ]] || exit 1;done
if (( $# ));then steps="$*";fi
for check in $steps; do
 echo "$(date -Iseconds)" "$check"
 interp="$py"
 if [[ "$check" == ifeval ]];then interp=/mnt/ultrarag_env/bin/python; fi
 "$interp" -IBu "post/$check.py"
done
