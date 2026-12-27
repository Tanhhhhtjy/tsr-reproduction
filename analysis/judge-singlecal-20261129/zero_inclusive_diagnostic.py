"""Post-hoc 0..5 readout diagnostic from archived logits. Never a gate or qualification."""
import json, math, random, gzip
from pathlib import Path
import torch
from safetensors import safe_open

ROOT=Path('/mnt/kcl/tjy/projects/tsr')
BASE=ROOT/'engineering/judge-singlecal-20261129'
ARMS={
 'SingleCal_1to5_frozen': BASE/'amended/formal/stage1/SingleCal',
 'SingleCal_0to5_posthoc': BASE/'amended/formal/stage1/SingleCal',
 'B0_0to5_posthoc': BASE/'raw/B0',
}
DIGITS=list(range(15,21))  # native token IDs for strings '0','1',...,'5'
LENGTHS={}

def read_pair(directory):
    receipt=json.loads((directory/'receipt.json').read_bytes())
    scores=[];zs=[]
    with safe_open(str(directory/'last.safetensors'),framework='pt') as f:
        for i in range(2):
            full=f.get_tensor(str(i)).double()
            selected=full[DIGITS]
            p=(selected-selected.logsumexp(0)).exp()
            scores.append(float((p*torch.arange(6,dtype=p.dtype)).sum()))
            zs.append(float((selected.logsumexp(0)-full.logsumexp(0)).exp()))
    return receipt,scores,zs

def collect(directory,posthoc):
    rows=[]
    for p in sorted(directory.glob('public-*/receipt.json')):
        r=json.loads(p.read_bytes())
        if posthoc:r,s,z=read_pair(p.parent)
        else:s=r['scores'];z=r['Z']
        pred=0 if s[0]>s[1] else 1 if s[1]>s[0] else -1
        meta=json.loads((ARMS['SingleCal_1to5_frozen']/p.parent.name/'receipt.json').read_bytes())
        assert meta['row']==r['row'] and meta['winner']==r['winner']
        rows.append(dict(row=r['row'],winner=r['winner'],pred=pred,ok=int(pred==r['winner']),scores=s,Z=z,delta=meta['delta'],near=meta['near'],lengths=LENGTHS[r['row']]))
    return rows

def collect_mech(directory,posthoc):
    rows=[]
    for p in sorted(directory.glob('mechanical-*/receipt.json')):
        r=json.loads(p.read_bytes())
        if posthoc:r,s,z=read_pair(p.parent)
        else:s=r['scores'];z=r['Z']
        pred=0 if s[0]>s[1] else 1 if s[1]>s[0] else -1
        rows.append(dict(row=r['row'],winner=r['winner'],pred=pred,ok=int(pred==r['winner']),scores=s,Z=z,delta=0,near=True,lengths=[16,16]))
    return rows

def is_short(r):
    return r['lengths'][r['winner']]<r['lengths'][1-r['winner']]

def is_long(r):
    return r['lengths'][r['winner']]>r['lengths'][1-r['winner']]

def summarize(rows):
    return dict(n=len(rows),correct=sum(r['ok'] for r in rows),ties=sum(r['pred']<0 for r in rows),
        short=dict(n=sum(is_short(r) for r in rows),correct=sum(r['ok'] for r in rows if is_short(r))),
        long=dict(n=sum(is_long(r) for r in rows),correct=sum(r['ok'] for r in rows if is_long(r))),
        near=dict(n=sum(r['near'] for r in rows),correct=sum(r['ok'] for r in rows if r['near'])),
        minZ=min(z for r in rows for z in r['Z']),meanZ=sum(z for r in rows for z in r['Z'])/(2*len(rows)),
        low_Z_directions=sum(z<.5 for r in rows for z in r['Z']))

def boot(left,right):
    d=[b['ok']-a['ok'] for a,b in zip(left,right)];n=len(d);rng=random.Random(20261123)
    values=sorted(sum(rng.choices(d,k=n))/n for _ in range(1000))
    return dict(point=sum(d)/n,lo=values[24],hi=values[974])

def main():
    with gzip.open(ROOT/'engineering/judge-b1-20261123/sources/preference.jsonl.gz','rt') as f:
        for i,line in enumerate(f):
            r=json.loads(line);LENGTHS[i]=[len(r['response_1']),len(r['response_2'])]
    frozen=collect(ARMS['SingleCal_1to5_frozen'],False)
    zero=collect(ARMS['SingleCal_0to5_posthoc'],True)
    b0=collect(ARMS['B0_0to5_posthoc'],True)
    mech_frozen=collect_mech(ARMS['SingleCal_1to5_frozen'],False)
    mech_zero=collect_mech(ARMS['SingleCal_0to5_posthoc'],True)
    transitions={(a,b):0 for a in (0,1) for b in (0,1)}
    for a,b in zip(frozen,zero):transitions[(a['ok'],b['ok'])]+=1
    z=summarize(zero)
    gates=dict(mechanical=sum(r['ok'] for r in mech_zero)==4,
        short=z['short']['correct']>=65,near=z['near']['correct']>=49,long=z['long']['correct']>=146,
        minZ=z['minZ']>=.5,meanZ=z['meanZ']>=.9,gain=boot(b0,zero)['lo']>0)
    out=dict(warning='POST-HOC DIAGNOSTIC ONLY. The frozen 1..5 Stage1 failure remains unchanged. These values cannot qualify SingleCal, open HH400, or replace the original protocol.',
        rationale='Official score_validation.py accepts numeric scores in [0,5], while frozen J1 readout normalizes only 1..5. Native token15 is 0.',
        frozen_1to5=summarize(frozen),posthoc_0to5=z,B0_posthoc_0to5=summarize(b0),
        frozen_mechanical=summarize(mech_frozen),posthoc_mechanical=summarize(mech_zero),
        paired_gain_vs_B0_same_posthoc_readout=boot(b0,zero),descriptive_gates_not_qualification=gates,
        frozen_to_posthoc_transitions={f'frozen_{a}_to_zero_{b}':n for (a,b),n in transitions.items()},
        changed_decisions=[dict(row=a['row'],winner=a['winner'],frozen_pred=a['pred'],posthoc_pred=b['pred'],frozen_scores=a['scores'],posthoc_scores=b['scores'],posthoc_Z=b['Z']) for a,b in zip(frozen,zero) if a['pred']!=b['pred']],
        mechanical_details=mech_zero)
    path=ROOT/'analysis/judge-singlecal-20261129/posthoc-zero-inclusive.json'
    path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k not in ('changed_decisions','mechanical_details')},ensure_ascii=False,indent=2))
    print('changed decisions',len(out['changed_decisions']))
    print('mechanical',json.dumps(mech_zero,ensure_ascii=False))
if __name__=='__main__':main()
