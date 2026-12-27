#!/bin/bash
set -euo pipefail
source "$(dirname "$0")/public_env.sh"
cd "$rb/src"
[ -x "$rb/env/bin/python" ] || /usr/bin/python3 -I -B -m venv --without-pip --system-site-packages "$rb/env"
py="$rb/env/bin/python"
"$py" -I -B -c 'import sys; assert sys.prefix!=sys.base_prefix; print(sys.prefix,sys.base_prefix)'
# Install inside the overlay only. The active host torch/torchvision/xformers stack stays read-only.
"$py" -I -B -m pip install --index-url https://mirrors.aliyun.com/pypi/simple --timeout 40 --retries 2 --ignore-installed --no-deps pip==24.3.1 setuptools==75.6.0 wheel==0.45.1 ninja==1.11.1.3
"$py" -I -B -m pip install --index-url https://mirrors.aliyun.com/pypi/simple --timeout 40 --retries 2 \
  numpy==2.0.2 transformers==4.46.3 tokenizers==0.20.3 huggingface-hub==0.26.2 \
  datasets==2.21.0 accelerate==1.1.1 peft==0.13.2 trl==0.12.2 tensorboard==2.20.0 scipy==1.15.3 evaluate==0.4.0
DS_BUILD_OPS=0 "$py" -I -B -m pip install --index-url https://mirrors.aliyun.com/pypi/simple --timeout 40 --retries 2 --no-build-isolation deepspeed==0.15.4
"$py" -I -B -m pip install --index-url https://mirrors.aliyun.com/pypi/simple --timeout 40 --retries 2 --no-deps vllm==0.6.4.post1
