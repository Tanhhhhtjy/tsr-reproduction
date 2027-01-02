"""Original training kernels for inspection only. No weights, examples, launches or entry point.
The caller supplies special symbols. The main width ceiling is a caller parameter
to expose the distinction between validation policy and sequence packing.
This module is not imported by the offline replay.
"""
import math
import random
import torch
import torch.nn as nn
import torch.nn.functional as fn
from torch.utils.checkpoint import checkpoint as ck
from transformers import get_cosine_schedule_with_warmup

TARGET=('q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj')
def pack(row, dev, pad, stop, max_width=1176):
    q = row['prompt']
    assert q
    a = [row['positive'], row['negative']]
    for v in a:
        assert len(v) > 1 and v[-1] in stop and (not set(stop) & set(v[:-1]))
    v = [q + t for t in a]
    width = max(map(len, v))
    assert width <= max_width
    x = torch.tensor([s + [pad] * (width - len(s)) for s in v], device=dev, dtype=torch.long)
    i = torch.arange(width, device=dev)[None, :]
    mask = i < torch.tensor(list(map(len, v)), device=dev)[:, None]
    return (x, mask, mask & (i >= len(q)))

class Additive(nn.Module):

    def __init__(self, original, rank=16):
        super().__init__()
        self.original = original
        assert not any((p.requires_grad for p in original.parameters()))
        args = dict(device=original.weight.device, dtype=torch.float32, bias=False)
        self.a = nn.Linear(original.in_features, rank, **args)
        self.b = nn.Linear(rank, original.out_features, **args)
        nn.init.zeros_(self.b.weight)

    @property
    def weight(self):
        return self.original.weight

    def forward(self, x):
        y = self.original(x)
        v = self.b(self.a(x.float())) * 2.0
        return y + v.to(y.dtype)

def sites(core):
    for (i, layer) in enumerate(core.model.layers):
        for k in TARGET:
            module = layer.self_attn if k in TARGET[:4] else layer.mlp
            yield (f'model.layers.{i}.' + ('self_attn.' if k in TARGET[:4] else 'mlp.') + k, module, k)

def attach(core, seed, learn=True, production=True):
    assert not any((p.requires_grad for p in core.parameters()))
    random.seed(seed)
    torch.manual_seed(seed)
    z = {}
    for (name, module, k) in sites(core):
        sub = getattr(module, k)
        assert not isinstance(sub, Additive)
        new = Additive(sub)
        setattr(module, k, new)
        z[name + '.lora_A.weight'] = new.a.weight
        z[name + '.lora_B.weight'] = new.b.weight
        assert new.b.weight.count_nonzero().item() == 0
    if production:
        assert len(z) == 672 and sum((p.numel() for p in z.values())) == 68812800
        assert all((p.is_cuda and p.dtype == torch.float32 for p in z.values()))
    if learn:
        core.config.use_cache = False
        core.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant': False})
        core.train()
        assert not getattr(core.config, 'attention_dropout', 0.0)
        assert {id(p) for p in core.parameters() if p.requires_grad} == {id(p) for p in z.values()}
    else:
        core.eval().requires_grad_(False)
    return z

def score(core, batch, chunk=128):
    (x, mask, lossmask) = batch
    h = core.model(input_ids=x, attention_mask=mask.long(), use_cache=False, return_dict=True).last_hidden_state
    pred = h[:, :-1][lossmask[:, 1:]]
    targets = x[lossmask]

    def head(z, w):
        return -fn.cross_entropy(core.lm_head(z).float(), w, reduction='none')
    vals = []
    for (z, w) in zip(pred.split(chunk), targets.split(chunk), strict=True):
        if z.requires_grad and torch.is_grad_enabled():
            vals.append(ck(head, z, w, use_reentrant=False, preserve_rng_state=False))
        else:
            vals.append(head(z, w))
    a = torch.cat(vals)
    assert a.dtype == torch.float32
    return torch.zeros_like(x, dtype=torch.float32).masked_scatter(lossmask, a).sum(1)

def objective(scores, ref):
    assert scores.shape == ref.shape == (2,) and (not ref.requires_grad)
    d = scores - ref
    gap = 0.1 * (d[0] - d[1])
    return (-fn.logsigmoid(gap), gap)

def initial(cur, ref):
    (v, m) = objective(cur, ref)
    assert torch.equal(cur.detach(), ref) and m.item() == 0.0 and (abs(v.item() - math.log(2)) < 0.0001), 'STOP_FIRST_IDENTITY'
    return (v, m)

def optimizer(z, n, fused=True):
    opt = torch.optim.AdamW(list(z.values()), lr=1e-05, betas=(0.9, 0.999), eps=1e-08, weight_decay=0.0, fused=fused)
    return (opt, get_cosine_schedule_with_warmup(opt, math.ceil(n * 0.1), n))
