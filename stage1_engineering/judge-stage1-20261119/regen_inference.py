"""Phase B contingency. Reconstruct only iter1 inference from the original M0/M1/Mf1."""
import argparse
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
from assets import HERE, QA, QA_HASH, RUN_NAME, SNAP, SOURCE, sha, qa_rows
from j1 import checkpoint
from replay import write_once

OUT=HERE/'regen'
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trial',type=Path,required=True);p.add_argument('--upstream',type=Path,required=True)
    p.add_argument('--gpu',type=int,required=True,help='one available physical card, eight logical RNG shards')
    a=p.parse_args()
    if a.trial.name!='trial' or a.trial.parent.name!=RUN_NAME: raise ValueError('source must be the original run trial')
    for cmd in ('self_generate_vllm_all_generate.py','self_generate_vllm_all_iterJudge.py'):
        src=a.upstream/'tsr'/cmd
        if sha(src)!=SOURCE['third_party/TSR/tsr/'+cmd]:raise ValueError('unexpected upstream source')
    models={name:a.trial/'models'/name for name in ('M0','M1','Mf1')}
    m={name:checkpoint(path) for name,path in models.items()}
    engine=SNAP/'tsr_shard.py'
    if sha(engine)!=SOURCE['src/tsr_shard.py']:raise ValueError('unexpected inference code')
    qa_rows()
    out=OUT/'data/iter1';out.mkdir(exist_ok=True,parents=True)
    q=OUT/'qa2.jsonl'
    if not q.exists():q.write_bytes(gzip.decompress(QA.read_bytes()))
    if sha(q)!=QA_HASH:raise ValueError('qa2 does not match')
    import importlib.metadata as md
    env=dict(os.environ,TSR_DIR=str(a.upstream.resolve()),TSR_DROP_INVALID_SCORES='1',
             TSR_SELF_JUDGE_TEMPERATURE='0',TSR_PERFORMANCE_PROFILE='h200-fast',
             TSR_VLLM_MAX_BATCHED_TOKENS='16384',TSR_VLLM_MAX_SEQS='512',
             VLLM_CACHE_ROOT=str(OUT/'vllm-cache'),TRITON_CACHE_DIR=str(OUT/'triton-cache'),
             TORCHINDUCTOR_CACHE_DIR=str(OUT/'inductor-cache'),XDG_CONFIG_HOME=str(OUT/'config'))
    write_once(OUT/'bindings.json',dict(version='PR1-inference-resample-v1',run=RUN_NAME,
        weights=m,qa=QA_HASH,engine=sha(engine),shards=8,vllm=md.version('vllm'),torch=md.version('torch')))
    def stage(mode,model,inp,name,extra=None):
        dest=out/(name+'.json')
        parts=[];extras=[]
        for i in range(8):
            part=out/f'{name}.part{i}';parts.append(part)
            more=[]
            if extra:
                other=out/f'1_rejected_judgement.part{i}';extras.append(other)
                more=['--extra-judge-input',str(extra),'--extra-judge-out',str(other)]
            if part.exists() and Path(str(part)+'.metrics.json').exists() and (not extra or other.exists()):continue
            rows=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.used,utilization.gpu','--format=csv,noheader,nounits'],text=True)
            info=next(line.split(', ') for line in rows.splitlines() if int(line.split(',')[0])==a.gpu)
            if int(info[2])>64 or int(info[3])!=0:raise RuntimeError('selected GPU is occupied')
            cmd=[sys.executable,'-B',str(engine),mode,'--model',str(models[model]),'--input',str(inp),'--out',str(part),
                 '--shard',str(i),'--nshards','8','--seed','42','--vllm_seed',str(42+i),*more]
            subprocess.run(cmd,env=dict(env,CUDA_VISIBLE_DEVICES=info[1]),check=True)
        def merge(shards,path):
            rows=[]
            for idx,file in enumerate(shards):
                group=json.loads(file.read_bytes())
                if len(group)!=625:raise ValueError(f'incomplete shard {idx}')
                rows.extend(group)
            if [r['prompt'] for r in rows]!=qa_rows():raise ValueError('merge misaligned')
            write_once(path,rows)
        merge(parts,dest)
        if extra:merge(extras,out/'1_rejected_judgement.json')
        return dest
    past=stage('gen','M0',q,'1_rejected_response')
    stage('genjudge','M1',q,'1_chosen_judgement',extra=past)
    future=stage('gen','Mf1',q,'1_future_response')
    stage('judge','M1',future,'1_future_judgement')
    # Canonical CPU pairing only. The invoked script has no model or train entry.
    pairs=OUT/'data/iter1_future_tie_charcap_distinct/D2'
    subprocess.run([sys.executable,'-B',str(SNAP/'build_pairs.py'),'future','--chosen',str(out/'1_chosen_judgement.json'),
        '--rejected',str(out/'1_rejected_judgement.json'),'--future',str(out/'1_future_judgement.json'),
        '--out',str(pairs),'--filter','--rej_tie','mi','--different-text','--max-chosen-characters','2500',
        '--drop-invalid-scores'],check=True)
    write_once(OUT/'digests.json',{'bindings':sha(OUT/'bindings.json'),'pools':{n:sha(out/f'1_{n}_judgement.json') for n in ('chosen','rejected','future')},
               'd2':sha(pairs/'train.json')})
if __name__=='__main__':main()
