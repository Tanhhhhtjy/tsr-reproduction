"""Actual bf16 compute + all_reduce through eight independent CUDA ranks."""
import os
import torch
import torch.distributed as dist
rank=int(os.environ['LOCAL_RANK']);torch.cuda.set_device(rank)
dist.init_process_group('nccl')
g=torch.Generator(device='cuda').manual_seed(42)
a=torch.randn(64,64,generator=g,device='cuda',dtype=torch.bfloat16)
res=(a@a.T).float().sum()
own=res.clone();dist.all_reduce(res)
if dist.get_world_size()!=8 or not torch.isclose(res,8*own,rtol=.00002):raise RuntimeError('all-reduce witness failed')
print('GPU_WITNESS',rank,torch.cuda.get_device_name(rank),float(own),float(res),flush=True)
dist.destroy_process_group()
