#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1
if test -f SHA256SUMS;then sha256sum --quiet -c SHA256SUMS;fi
py=../judge-stage1-20261119/rebuild/env/bin/python
"$py" -IBu src/balance.py >/dev/null
"$py" -IBu src/check.py
"$py" -IBu src/widget.py
nodebin="$(command -v node || true)"
if test -z "$nodebin";then
 for b in "$HOME"/.vscode-server/cli/servers/Stable-*/server/node;do
  if test -x "$b";then nodebin="$b";break;fi
 done
fi
if test -n "$nodebin";then "$nodebin" src/widget-test.js;else echo "NO_JS_RUNTIME";exit 2;fi
if test -f SHA256SUMS;then sha256sum --quiet -c SHA256SUMS;fi
