"""Freeze an in-cap long real example separately from the four optimization-smoke pairs."""
import sys,gzip,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import D,fetch,texts,render,canonical,h
from workspace import OUT,REBUILD,load,dump
from transformers import AutoTokenizer
import re
def main():
    frozen=load(D/'withheld/freeze.json')['balanced']
    key,=[k for k in frozen if k.startswith('262419055d63')]
    meta=load(D/'withheld/eligible.json')[key]
    pref=fetch('preference',{meta['pref_i']})[meta['pref_i']]
    fb=fetch('feedback',{meta['feedback_i']})[meta['feedback_i']]
    c,b,w=texts(pref,fb,meta,re.compile(load(D/'metadata/lock.json')['prefix_regex']))
    tok=AutoTokenizer.from_pretrained(str(REBUILD/'run/models/M1'),local_files_only=True)
    with gzip.open(OUT/'raw/views.jsonl.gz','rt') as f:
        rec=next(v for v in map(json.loads,f) if v['pair']==key and v['order']=='AB')
    text='Review A: '+b[0]+'\nReview B: '+b[1]+'\nAnswer: '+'AB'[w]
    p=render(tok,pref['context'],*c)
    ids=tok.encode(p+text);prefix=tok.encode(p);target=ids[len(prefix):]+[tok.eos_token_id]
    assert ids[:len(prefix)]==prefix and h(canonical(prefix))==rec['prefix_ids_sha256'] and h(canonical(target))==rec['target_ids_sha256']
    assert len(ids)+1==rec['tokens'] and 4080<=rec['tokens']<=4096
    dump(OUT/'inputs/stress.json',dict(pair=key,row=meta['pref_i'],view=dict(rendered=p,target=text,target_ids=target,tokens=rec['tokens'])))
if __name__=='__main__':main()
