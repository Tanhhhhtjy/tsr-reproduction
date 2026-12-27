# Source only from the trusted engineering checkout.
rb=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
export XDG_CACHE_HOME="$rb/cache/xdg" XDG_CONFIG_HOME="$rb/cache/config" XDG_DATA_HOME="$rb/cache/share"
export PIP_CACHE_DIR="$rb/cache/pip" PIP_CONFIG_FILE=/dev/null PIP_DISABLE_PIP_VERSION_CHECK=1
export TMPDIR="$(dirname "$rb")/t" HF_HOME="$rb/cache/hf" HF_DATASETS_CACHE="$rb/cache/datasets"
export TORCH_HOME="$rb/cache/torch" TORCH_EXTENSIONS_DIR="$rb/cache/torch-extensions"
export TRITON_CACHE_DIR="$rb/cache/triton" TORCHINDUCTOR_CACHE_DIR="$rb/cache/inductor"
export VLLM_CACHE_ROOT="$rb/cache/vllm" VLLM_CONFIG_ROOT="$rb/cache/vllm-config" CUDA_CACHE_PATH="$rb/cache/cuda"
export CUDA_HOME=/usr/local/cuda-12.4 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 MAX_JOBS=4
export OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 RAY_USAGE_STATS_ENABLED=0
export RAY_TMPDIR="$rb/cache/ray" TRITON_HOME="$rb/cache/triton-home"
export HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 WANDB_DISABLED=true
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy PIP_EXTRA_INDEX_URL
export NO_PROXY='*' no_proxy='*'
mkdir -p "$TMPDIR" "$rb/logs"
