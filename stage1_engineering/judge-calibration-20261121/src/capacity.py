"""CPU-only accounting after the data stop. No feature extraction or test outcomes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from collections import Counter
import os
os.environ.update(HF_HOME=str(OUT/'local-cache'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
from transformers import AutoTokenizer
import j1

def main():
    check_pins()
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True)
    model_limit=read(MODEL/'config.json')['max_position_embeddings']
    w=read(OUT/'smoke/witness.json');s=w['bins'];cold=w['load_seconds']
    train=read(OUT/'train-pairs.json');val=read(OUT/'validation-pairs.json')
    def synth(ps):
        lens={}
        for r in ps:
            for k in ('positive','negative'):
                key=(r['prompt'],r[k])
                if key not in lens:
                    lens[key]=len(tok.encode(j1.prompt_text(tok,*key),add_special_tokens=True))
        return list(lens.values())
    slots=[];distinct={};pins={}
    for r in read(S1H)['rows']:
        path=S1/('formal/j1/%s.json'%r['row'])
        d=read(path);pins[path.name]=filehash(path)
        assert d['pin']==PINS[S1H] and d['row']==r['row']
        for c,e in zip(r['candidates'],d['entries'],strict=True):
            assert c['id']==e['id']
            n=e['n_tokens'];key=(r['prompt'],c['text'])
            assert n==distinct.setdefault(key,n)
            slots.append(n)
    def span(low,high):
        return dict(warm_low=low,warm_high=high,cold_low=low+cold,cold_high=high+cold)
    def estimate(ls):
        h=Counter(bucket(n) for n in ls)
        def total(k):return sum(s[str(i)][k]*n for i,n in h.items())
        return dict(forwards=len(ls),token_bins=dict(h),token_range=[min(ls),max(ls)] if ls else [],warm_median_seconds=total('median_seconds'),seconds=span(total('min_seconds'),total('max_seconds')) if ls else dict(warm_low=0,warm_high=0,cold_low=0,cold_high=0))
    tr=estimate(synth(train));va=estimate(synth(val));sv=estimate(slots);su=estimate(list(distinct.values()))
    low=min(v['min_seconds'] for v in s.values());high=max(v['max_seconds'] for v in s.values())
    per=[w['peak_allocated'] for w in w['timings']]
    test_seconds=span(64*low,64*high)
    save('capacity.json',dict(method='Per-bin minimum / median / maximum observed duration of BS1 extraction (template + token validation + H2D + frozen backbone + FP64 normalization + D2H). Empirical interval conditional on measured load and length coverage, not a statistical CI. No checkpoint I/O for writing vectors, no sharding or fitting included.',actual_model_context=model_limit,
          tokenizer_advertised_max=tok.model_max_length,maximum_witness_tokens=max(t['n'] for t in w['timings']),actual_model_context_sufficient=max(slots)<=model_limit,
          training_distinct=tr,stage1_synthetic=va,stage1_all_slots=sv,stage1_exact_prompt_answer_dedup=su,
          real_32=dict(forwards=64,seconds=test_seconds,basis='two distinct candidate slots per locked fork x 32; range uses all observed timing bins, no test membership/labels or forwards required for this estimate'),
          empirical_total_cold_seconds=dict(low=cold+tr['seconds']['warm_low']+sv['seconds']['warm_low']+test_seconds['warm_low'],high=cold+tr['seconds']['warm_high']+sv['seconds']['warm_high']+test_seconds['warm_high']),
          peak_GiB=dict(allocated=max(per)/2**30,reserved=max(z['peak_reserved'] for z in w['timings'])/2**30),load_seconds=cold,observed_bins=w['bins'],
          devices_to_allocate_now=0,conditional_recommendation=dict(gpus=1,device='A800 40GB',microbatch=1,reason='one full replica fits; preserves archived single-example numerics'),
          max_cpu_feature_cache_bytes_fp64=(tr['forwards']+su['forwards']+64)*4096*8,
          archive_J1_8B_hashes=pins,paid_calls=0))
    print('PASS, CPU-only accounting, no R2 data read')
if __name__=='__main__':main()
