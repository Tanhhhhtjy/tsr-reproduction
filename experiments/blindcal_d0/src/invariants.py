"""Cross-path synthetic CPU assertions; no model, no persistent outputs except test counts."""
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from jobs import interface,blind_indices,pair_indices
import score,replay,infer,tests,truth,layout,native,solver
import numpy as np,random
def fixtures():
    clear_devices()
    from safetensors.torch import save_file
    import torch
    ensure(not torch.cuda.is_initialized())
    p=read(PRIV/'program.json');hh=read(PRIV/'human.json')
    ui=interface()
    checks=Counter()
    idx=replay.call_maps(p,hh)
    ensure(set(idx[B])==set(pair_indices(p))and (set(idx[S])|set(idx[Q]))==set(blind_indices(p,hh)))
    ensure(len(set().union(*[set(k)for k in idx.values()]))==1568)
    gen=np.random.default_rng(20261228)
    for dtype in (torch.float32,torch.bfloat16):
        matrix=torch.tensor(gen.standard_normal((12,152064)),dtype=dtype)
        for j in range(12):matrix[j,j%6+15]=10+j/8
        with tempfile.TemporaryDirectory(dir=D/'work') as name:
            path=Path(name)/'digits.safetensors'
            save_file({'logits':matrix},str(path))
            out=replay.matrix(path)
        ensure(np.array_equal(out,matrix.float().numpy()))
        for l in out:
            t=int(l.argmax());a=replay.alt(l,t);b=layout.entry(t,l)
            ensure(max(abs(a[k]-b[k])for k in a)<1e-12)
            checks['digit_T1_T3_Z']+=1
        replay.verify_generation(out.argmax(1).tolist(),out,None)
        for seed in (2**51-17,20261228):
            rng=random.Random(seed)
            ids=[infer.draw_row(l,rng.random())for l in out]
            ensure(replay.verify_generation(ids,out,seed)>0)
            checks['sampled_tokens']+=len(ids)
    marks=['Score A: 1\nScore B: 2','Score A: 5\tScore B: 2','Score A: 5.0\nScore B: 4','A Score B: 1','Score A: 3\nScore A: 2\nScore B: 5','Score A: 0\nScore B: 6','Score A: 0; Score B: 3.']
    for s in marks:
        x=ui.enc(s)+[151645]
        ensure(replay.offsets(ui,x)==(list(native.read_marks(x))if native.read_marks(x)else None))
        checks['independent_digit_positions']+=1
    for k,r in p.items():
        ex=tests.example(truth.parse(r['question']))
        z=ui.enc(ex)+[151645]
        block=layout.terminal(ui,z)
        ensure(replay.independently_extract(ui,z)==block['ids'])
        checks['independent_slices']+=1
    # Synthetic pass/fail statistics. They never leave this process as study values.
    marks=[dict(u3=d,u1=d,digit=d)for d in range(6)]
    cs=dict(faithful=True,claims_ok=True,reason='ok')
    a={}
    for uid,(k,arm,j)in pair_indices(p).items():
        win=p[k]['winner']^j
        a[uid]=dict(marks=([marks[5],marks[0]][::1-2*win]),claims=cs)
    stats=score.summarize(a,p)
    ensure(all(row[e]['correct']and not row[e]['miss_or_flip']for row in stats.values()for e in score.ARMS))
    aud=dict(n=32,critical=0)
    temp=dict(typed={key:dict(checked=True,correct=True,valid_block=True,work='ok',reason='ok') for key in idx[Q]|idx[S]},
        human={k:dict(ok=True,route=True,boxed=False,missing=[],marker='Focus',classification=v['type'])for k,v in hh.items()},chosen=dict.fromkeys(p))
    val=score.score_terms(stats,p,temp,aud)
    ensure(val['G1']['passed']and val['G2']['passed']and val['route']=='STOP_G3_INSUFFICIENT')
    trouble=set(sorted(p)[:18])
    for uid,(k,arm,j)in pair_indices(p).items():
        if k in trouble and arm=='native':a[uid]['marks'].reverse()
    val=score.score_terms(score.summarize(a,p),p,temp,aud)
    ensure(val['route']=='REVIEW_NEXT_STAGE_ONLY' and val['G3']['retained']==18)
    ensure(json.loads(compact(val))['G2']['count']==72)
    checks['paired_decision_paths']=2
    ensure(not torch.cuda.is_initialized())
    report=dict(cpu_tests=checks,synthetic_only=True,initialized_cuda=False)
    save(D/'checks/invariants.json',report)
    print(compact(report))
if __name__=='__main__':fixtures()
