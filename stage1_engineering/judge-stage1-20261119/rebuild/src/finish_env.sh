#!/bin/bash
set -eu -o pipefail
source "$(dirname "$0")/public_env.sh"
cd "$rb/src"
export PATH="$rb/env/bin:$PATH"
py="$rb/env/bin/python"
wheelhouse="$rb/staging"
wheels=()
for pkg in numpy transformers tokenizers huggingface_hub datasets accelerate peft trl tensorboard scipy evaluate; do
  wheels+=("$wheelhouse"/"$pkg"-*.whl)
done
opts=(--index-url https://mirrors.huaweicloud.com/repository/pypi/simple --timeout 35 --retries 2)
"$py" -I -B -m pip install "${opts[@]}" "${wheels[@]}" lm-format-enforcer==0.10.12 Jinja2==3.1.6
DS_BUILD_OPS=0 "$py" -I -B -m pip install "${opts[@]}" --no-build-isolation "$wheelhouse"/deepspeed-0.15.4.tar.gz
"$py" -I -B -m pip install --no-index --no-deps "$wheelhouse"/vllm-*.whl "$wheelhouse"/flash_attn-*.whl
"$py" -I -B -m pip freeze --all > "$rb/logs/actual-pip-freeze.txt"
"$py" -I -B -c 'import torch, flash_attn, deepspeed, trl, transformers, vllm; from trl import DPOTrainer, SFTTrainer; from vllm import LLM; print("entry imports", torch.__version__, flash_attn.__version__, deepspeed.__version__, trl.__version__,transformers.__version__,vllm.__version__)'
