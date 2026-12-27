import argparse
from hashlib import sha256
import os
from pathlib import Path
from statistics import mean, median
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from pool import W, OLD, RUN, frozen, lc, near, j1, replay, put, read, sha
import torch
import transformers


def main(mode, rank, size):
    h,pin=frozen()
    m=RUN/'models/M1';manifest=m/'.done.json'
    if sha(manifest)!=h['m1_manifest']:raise ValueError('model manifest mismatch')
    actual=j1.checkpoint(m)
    if any(v!=read(manifest)['files'][k] for k,v in actual.items()):raise ValueError('model or tokenizer changed')
    out=W/('dev' if mode=='dev' else 'j1')
    put(out/'provenance.json',dict(pin=pin,run_id=h['run_id'],m1_manifest=h['m1_manifest'],weights=actual,
        torch=torch.__version__,transformers=transformers.__version__,j1_source=sha(OLD/'j1.py'),
        rubric_source=sha(j1.UP),readout_source=sha(Path(__file__)),old_development_only=mode=='dev'))
    if mode=='dev':
        rows=replay.dev_sample()
        assert [r['row'] for r in rows]==[5,12]
        rows=[dict(r,candidates=lc(r)) for r in rows]
    else:
        if not read(W/'dev-precheck.json')['passed']:raise ValueError('real preflight incomplete')
        rows=h['rows'][rank::size]
    if not os.environ['CUDA_VISIBLE_DEVICES'].startswith('GPU-') or torch.cuda.device_count()!=1:raise ValueError('one bound GPU required')
    tok=transformers.AutoTokenizer.from_pretrained(m,local_files_only=True,trust_remote_code=False)
    torch.manual_seed(42);torch.use_deterministic_algorithms(True)
    model=transformers.AutoModelForCausalLM.from_pretrained(m,local_files_only=True,torch_dtype=torch.bfloat16,
              attn_implementation='eager',trust_remote_code=False).eval().to('cuda:0')
    for r in rows:
        target=out/f"{r['row']}.json"
        if target.exists():
            saved=read(target)
            if saved['pin']!=pin or [e['id'] for e in saved['entries']]!=[c['id'] for c in r['candidates']]:
                raise ValueError('existing readout mismatch')
            continue
        entries=[]
        for c in r['candidates']:
            text=j1.prompt_text(tok,r['prompt'],c['text']);ids,digits=j1.input_ids(tok,text)
            with torch.inference_mode():
                t=torch.tensor([ids],device='cuda:0')
                def forward():return j1.read_logits(model(input_ids=t,use_cache=False).logits[0,-1],digits)
                record=forward()
                if mode=='dev':
                    repeat=forward()
                    if repeat!=record:raise ValueError('development forwards differ')
                    record.update(repeat=repeat,prompt=text)
            if digits!=[16,17,18,19,20] or abs(sum(record['prob'])-1)>1e-9:raise ValueError('score token format')
            entries.append(dict(id=c['id'],digit_ids=digits,n_tokens=len(ids),prompt_sha256=sha256(text.encode()).hexdigest(),**record))
        val=dict(row=r['row'],pin=pin,entries=entries,j1=j1.select(entries)['id'],default=r['default'],near=near(r['candidates'])['id'])
        put(target,val)
        print('row',r['row'],'slots',len(entries),'J1-LC',val['j1'],flush=True)
    if mode=='dev':
        results=[read(out/f"{r['row']}.json") for r in rows]
        masses=[e['Z'] for r in results for e in r['entries']]
        ok=all(median(e['Z'] for e in r['entries'])>.5 and all(e['repeat']=={k:e[k] for k in ('Z','prob','entropy','expected')} for e in r['entries']) for r in results)
        put(W/'dev-precheck.json',dict(passed=ok,holdout_pin=pin,provenance=sha(out/'provenance.json'),cross_chain_development_only=True,
            min_Z=min(masses),mean_Z=mean(masses),max_Z=max(masses),identical_repeat=True,
            rows=[dict(row=r['row'],n=len(r['entries']),chosen=r['j1'],sha256=sha(out/f"{r['row']}.json")) for r in results]))
        if not ok:raise ValueError('development Z or repeat failure')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['dev','formal']);p.add_argument('rank',type=int);p.add_argument('size',type=int)
    a=p.parse_args();main(a.mode,a.rank,a.size)
