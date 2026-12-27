"""Compare the actual B0 replay logits to the sealed original short-context witness."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT,load,pin,dump
from safetensors import safe_open
import torch
prev=OUT.parent/'preflight'
a=prev/'raw/replay-step.safetensors'
b=OUT/'raw/replay.safetensors'
pin(a,load(prev/'summary.json')['evidence']['raw/replay-step.safetensors'])
pin(b,load(OUT/'checks/smoke-step.json')['raw_sha256'][b.name])
with safe_open(a,framework='pt') as fa,safe_open(b,framework='pt') as fb:
    aa=fa.get_slice('bare_B0');bb=fb.get_slice('reference')
    assert aa.get_shape()==bb.get_shape()==[210,128256]
    for i in range(0,210,8):assert torch.equal(aa[i:i+8],bb[i:i+8])
dump(OUT/'checks/teacher-identity.json',dict(passed=True,prior_B0_logits_bitwise_equal=True,
    replay_positions=210,vocab=128256,prior=str(a),current=str(b)))
