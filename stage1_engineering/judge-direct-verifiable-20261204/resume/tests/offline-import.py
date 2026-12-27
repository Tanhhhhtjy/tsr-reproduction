"""Exercise worker read restrictions with libraries only. No model constructor or CUDA query."""
from pathlib import Path
import os,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import shared
assert os.environ['CUDA_VISIBLE_DEVICES']==''
root=Path(sys.argv[1]);shared.F=root
allowed=root/'working/raw-held';allowed.mkdir(parents=True)
for name in ('HF_HOME','XDG_CACHE_HOME','TORCH_HOME','CUDA_CACHE_PATH','TRITON_CACHE_DIR','TMPDIR','TORCHINDUCTOR_CACHE_DIR'):
    os.environ[name]=str(allowed)
abi=shared.sandbox('raw-held',[allowed])
import torch,transformers,peft
from transformers.cache_utils import DynamicCache
from safetensors.torch import load_file
from kl import self_kl
assert not torch.cuda.is_initialized()
print('Landlock ABI',abi,'library imports passed; CUDA not initialized')
