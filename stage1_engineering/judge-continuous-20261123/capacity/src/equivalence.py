"""Check original PL vs PL-Cap over every vocabulary logit at real input positions."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from capacity_adapter import attach_capacity,pl
from runtime import base,messages,digest,frozen
from distill import prefix,letters,grouped,loss
from common import read_rows
import torch
from safetensors.torch import save_file
def probe_logits(model,ids):
    return model(input_ids=torch.tensor([ids],device='cuda'),use_cache=False,num_logits_to_keep=2).logits[0].float().cpu().contiguous()
def run():
    isolate('equivalence');frozen()
    c=load(OUT/'checks/construction.json');assert c['passed']
    for n,h in c['initial_files'].items():pin(INIT/n,h)
    for n,h in c['source_PL'].items():pin(TEACHER/n,h)
    tc=load(OUT/'checks/teacher.json');cache=TEACHER_CACHE/'0001.json';pin(cache,tc['blocks'][cache.name]);views=load(cache)['views']
    rows=read_rows();model,tok=base();ab=letters(tok);probes={}
    for v in views:
        pref=prefix(tok,rows[v['row']],v['flip'])
        assert digest(pref)==v['prefix_sha256']
        probes[f"row-{v['row']}-flip-{int(v['flip'])}"]=pref+[v['letter_id']]
    cv=load(OLD/'cache-verification.json');pos=cv['natural_positions_in_order'][0];pp=OLD/'replay'/f'{pos:04d}.json'
    pin(pp,cv['receipt_sha256_by_position'][pos]);r=load(pp);pref=messages(tok,rows[r['row']],'replay')
    assert digest(pref)==r['prefix_ids_sha256']
    probes['replay-assistant']=pref+r['answer_ids'][:-1]
    teacher=pl.attach_soup(model,TEACHER)
    with torch.inference_mode():refs={name:probe_logits(teacher,x) for name,x in probes.items()}
    # Remove the original adapter without merging before loading the isolated expanded copy.
    model=teacher.unload();del teacher
    model=attach_capacity(model,INIT)
    eps=torch.finfo(torch.bfloat16).eps
    details={};readouts={};kls=[]
    with torch.inference_mode():
        for j,(name,x) in enumerate(probes.items()):
            actual=probe_logits(model,x);ref=refs[name];diff=actual.double()-ref.double()
            assert actual.shape==ref.shape==(2,model.config.vocab_size) and torch.isfinite(actual).all()
            delta=diff.abs().max().item();rel=(diff.norm()/ref.double().norm()).item()
            assert rel<=eps and delta<=2*eps*max(1.,ref.abs().max().item())
            details[name]=dict(shape=list(actual.shape),prefix_sha256=digest(x),max_abs=delta,relative_l2=rel,bitwise_equal=torch.equal(actual,ref))
            readouts[name+'.PL']=ref;readouts[name+'.PL-Cap']=actual
            if j<len(views):
                val=loss((grouped(actual[0],ab),grouped(actual[1],[tok.eos_token_id])),views[j]).item()
                # GPU and CPU group reductions can differ; full logits are compared above.
                kls.append(val);assert abs(val)<=eps
    vec=OUT/'checks/initial-full-logits.safetensors';save_file(readouts,str(vec))
    put(OUT/'checks/equivalence.json',dict(passed=True,full_vocab_probes=len(probes),positions_per_probe=2,full_vocab=model.config.vocab_size,
        details=details,bitwise_all=all(r['bitwise_equal'] for r in details.values()),max_abs=max(r['max_abs'] for r in details.values()),
        cached_kl_cpu=kls,tolerance={'relative_l2':eps,'max_abs_over_peak':2*eps},optimizer_steps=0,source=sha(Path(__file__)),
        logits_sha256=sha(vec),serving_sha256=sha(SRC/'capacity_adapter.py'),original_serving_sha256=sha(REPAIR/'src/adapter.py')))
if __name__=='__main__':run()
