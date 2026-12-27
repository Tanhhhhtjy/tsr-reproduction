#!/usr/bin/env bash
set -eu -o pipefail
cd "$(dirname "$0")/.."
umask 077
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
test -x "$py"
sha256sum --check checks/link-plan.sha256
"$py" -IBc 'import sys,numpy,scipy;print(sys.version, numpy.__version__,scipy.__version__)'
for task in audit_inputs curve independent aggregate bridge recheck_bridge design verify_design publish render check_release
do
  echo "--- $task ---"
  "$py" -IBu "src/$task.py"
done
if test -f SHA256SUMS
then
  sha256sum --check --quiet SHA256SUMS
fi
echo 'OFFLINE_REPLAY_OK'
