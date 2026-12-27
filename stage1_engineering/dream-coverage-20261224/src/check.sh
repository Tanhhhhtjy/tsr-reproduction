#!/bin/bash
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1
test -f SHA256SUMS
sha256sum --quiet -c SHA256SUMS
py=../judge-stage1-20261119/rebuild/env/bin/python
for k in reach chain audit_chain page;do "$py" -IBu "src/$k.py" >/dev/null;done
sha256sum --quiet -c SHA256SUMS
echo "PASS: 459 records, 180 coverage scenarios, 18 trace scenarios, 126 table cells. No inference."
