#!/usr/bin/env bash
# CPU only. Verify the sealed study. No model inference, reader dispatch or external clients.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
test -s checks/ballots.json
test -s checks/independent-all.json
"$py" -IBu src/test_flow.py
"$py" -IBu src/paired.py
"$py" -IBu src/check_readers.py --complete
"$py" -IBu src/decoding.py gen
"$py" -IBu src/decoding.py judge
"$py" -IBu src/tables.py
"$py" -IBu src/proof.py all
"$py" -IBu src/page.py
"$py" -IBu src/unsealed_alignment.py verify
"$py" -IBu src/cells.py
"$py" -IBu counts/recount_public.py > /dev/null
"$py" -IBu src/availability.py
