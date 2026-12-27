"""Trusted packer. The new held labels are never accessed here or by generation workers."""
from paths import *
import numpy as np
sys.path.insert(0,str(REV/'src'));from restored_guard import Admission
from common import records
from transformers import AutoTokenizer
sys.path.insert(0,str(ENG/'judge-visibility-probe-20261129/src'));import interface
def main():
    g=Admission.from_seal(SAFETY_PIN);p=spec();tk=AutoTokenizer.from_pretrained(BASE,trust_remote_code=False,local_files_only=True)
    tail=p['interface']['chat_tail'];raw='Score only the target. Return exactly one line: Score: <integer from 0 to 5>.'
    enc=lambda x:tk.encode(x+tail,add_special_tokens=False)
    before=enc(raw);after=enc(p['interface']['instruction'])
    public=ENG/'judge-verify-then-score-20261206/public'
    held={r['key']:r['binding'] for r in read(V/'data/layout-bindings.json')['held']}
    archived={r['key']:r['new_layout'] for r in read(public/'layout-bindings.json')}
    archived.update({r['key']:r['new_layout'] for r in read(public.parent/'layout-bindings.json') if r['group']=='anchor'})
    # Group by the ORIGINAL visible Q/target hashes already bound by the certified capability.
    packages={n:{} for n in ['held-direct','held-free','public-bank','pool-bank']}
    for c in records(blind=True):
        cohort=c['cohort']
        if cohort not in ('sealed','public','pool','anchor'):continue
        for k in c['keys']:
            if k not in g.index:continue
            def add(key,q,t):
                x,m,pos=interface.layout(tk,dict(question=q,candidates=[t,''],peer_before_target=False,domain='closed' if cohort=='anchor' else 'open'),'D',0)
                assert x[-len(before):]==before and pos==list(range(len(x)))
                nx=x[:-len(before)]+after;nm=m[:-len(before)]+[1]*len(after)
                std=lambda x,m:hashbytes(np.asarray(x,'<i4').tobytes()+bytes(m)+np.arange(len(x),dtype='<i4').tobytes())
                if cohort=='sealed':
                    assert std(nx,nm)==held[k]
                    packages['held-direct'][k]=(x,m);packages['held-free'][k]=(nx,nm)
                else:
                    assert objhash([nx,nm,list(range(len(nx)))])==archived[k]
                    packages['pool-bank' if cohort=='pool' else 'public-bank'][k]=(nx,nm)
            g.dispatch('evaluate',k,c['id'],c['question'],c['targets'],add)
    assert [len(v) for v in packages.values()]==[768,768,552,105]
    for name,data in packages.items():
        d=RUN/'inputs'/name;d.mkdir(exist_ok=True)
        index={};offset=0
        with (d/'ids.bin').open('wb') as fi,(d/'mask.bin').open('wb') as fm:
            for key,(x,m) in sorted(data.items()):
                n=len(x);assert n+(10 if name=='held-direct' else 192)<=4096
                xb=np.asarray(x,'<i4').tobytes();mb=bytes(m);h=hashbytes(xb+mb+np.arange(n,dtype='<i4').tobytes())
                index[key]=dict(offset=offset,n=n,layout=h);offset+=n;fi.write(xb);fm.write(mb)
        save(d/'index.json',index)
        save(d/'seal.json',dict(protocol=PIN,stage=name,n=len(index),hashes={f:filehash(d/f) for f in ('ids.bin','mask.bin','index.json')},model=p['model']['base_manifest_sha256'],tokenizer=filehash(BASE/'tokenizer.json'),instruction=hashbytes((raw if name=='held-direct' else p['interface']['instruction']).encode())))
if __name__=='__main__':main()
