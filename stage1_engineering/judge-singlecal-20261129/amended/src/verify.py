"""Independent CPU reconstruction of every formal optimizer block before any gate."""
import sys,math,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
guard('verify')
import numpy as np
from safetensors import safe_open
from fractions import Fraction

def main():
    binding0=binding();fit=load(OUT/'formal/fit.json');assert fit['binding']==binding0
    plan=load(OUT/'audit/masked-schedule.json');source=load(PARENT/'locks/candidates.json')[:5108]
    seen=set();skipped=[];n=0;maxerr=0.;digit=load(PARENT/'preflight/assets.json')['digits']
    natural=load(SR/'inputs/replay.json');replay={v['position']:v for v in natural['natural']}
    for b in plan:
        step=b['step'];d=OUT/'formal/steps'/f'{step:04}';rec=load(d/'receipt.json')
        pos=b['replay_position'];assert rec['step']==step and rec['replay_position']==pos and rec['denominator']==4
        assert rec['replay_sha256']==replay[pos]['receipt_sha256'] and rec['replay_targets']==replay[pos]['answer_tokens'] and rec['preclip_norm']>=0 and math.isfinite(rec['preclip_norm'])
        assert sha(d/'last.safetensors')==rec['raw_last_sha256']
        total=0.;expected_keys=set()
        with safe_open(d/'last.safetensors',framework='pt') as raw:
            for j,(e,v) in enumerate(zip(b['pairs'],rec['rows'],strict=True)):
                assert all(e[k]==v[k] for k in ('row','position','mask','weight'))
                assert v['row'] not in seen;seen.add(v['row'])
                if not e['mask']:
                    assert v['forwards']==v['gradient_contribution']==0
                    skipped.append(v['row']);continue
                w=source[e['position']]['winner'];assert v['winner']==w and v['forwards']==2
                assert v['prompt_sha256']==[c['prompt_sha256'] for c in source[e['position']]['views']]
                for k in range(2):
                    key0=f'{j}-{k}';expected_keys.add(key0)
                    logits=raw.get_tensor(key0).double().numpy()
                    assert logits.shape==(128256,) and np.isfinite(logits).all()
                    zz=logits[digit];probs=np.exp(zz-zz.max());probs/=probs.sum()
                    mass=np.exp(zz-logits.max()).sum()/np.exp(logits-logits.max()).sum()
                    err=max(abs(mass-v['Z'][k]),abs(probs@np.arange(1,6)-v['scores'][k]))
                    assert err<1e-12 and zz.tolist()==v['digit_logits'][k];maxerr=max(maxerr,err);n+=1
                margin=v['scores'][w]-v['scores'][1-w]
                bt=math.log1p(math.exp(-margin));assert abs(bt-v['BT'])<1e-12
                term=.8*float(Fraction(*e['weight']))*bt/4;assert abs(term-v['total_loss_term'])<1e-12
                total+=term
            assert set(raw.keys())==expected_keys
        assert rec['forwards']==len(expected_keys) and rec['KL']>=-1e-12 and abs(total+.2*rec['KL']-rec['mixed_loss'])<1e-12
    assert len(seen)==5108 and sorted(skipped)==[2045,7637,8237] and n==10210
    req={1,1277,*range(64,1278,64)}
    cps=OUT/'formal/checkpoints'
    assert {int(p.name) for p in cps.glob('[0-9][0-9][0-9][0-9]')}==req
    for j in sorted(req):
        p=cps/f'{j:04}';c=load(p/'commit.json')
        assert c['step']==j and c['binding']==binding0 and all(sha(p/k)==v for k,v in c['files'].items())
    put('formal/independent-fit.json',dict(verified=True,binding=binding0,steps=1277,all_slots=5108,scored_directions=n,masked=sorted(skipped),
            checksums_complete=True,checkpoint_steps=sorted(req),max_float64_error=maxerr,adapter_sha256=fit['adapter_sha256']))
if __name__=='__main__':main()

