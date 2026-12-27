"""Trusted CPU-side dispatcher. Export approved physical inputs only."""
from paths import *
import shutil,numpy as np
sys.path.insert(0,str(REV/'src'))
from restored_guard import Admission
from corpus import case, PREF, BLOCKS
import gzip
def training_cases():
    # Restrict the trusted CPU source reader to training files.
    blocks=read(BLOCKS)
    with gzip.open(PREF,'rt') as stream:
        human=[json.loads(line) for line in stream]
    for block in blocks:
        for slot in block['human']:
            if slot['safety_mask']:
                row=human[slot['row']];keys=[f"{slot['position']:04d}-{i}" for i in (0,1)]
                yield case('human',slot['row'],row['prompt'],[row['response_1'],row['response_2']],keys)
    directions={r['key']:r for r in read(V/'data/train-directions.json')}
    for pair in read(V/'data/train-pairs.json'):
        a,b=[directions[k] for k in pair['keys']]
        assert a['question']==b['question']
        yield case('program',pair['id'],a['question'],[a['target'],b['target']],pair['keys'])
def prepare(stage):
    p=spec()
    assert PIN==read(RUN/'checks/launch-freeze.json')['final_protocol']
    g=Admission.from_seal(PIN)
    original=read(V/'data/layout-bindings.json'); all_binds={r['key']:r for domain in ('human','program') for r in original[domain]}
    batch=read(V2/'batch-witness.json')
    witness={r['key'] for vals in batch.values() for r in vals}
    assert len(witness)==256 and witness<=g.index.keys()
    training={k for k,(r,_) in g.index.items() if r['cohort'] in ('human','program')}
    assert len(training)==11850
    wanted=witness if stage=='witness' else training-witness
    assert not wanted.intersection(read(REV/'exclusions.json')['excluded_direction_ids'])
    from transformers import AutoTokenizer
    sys.path.insert(0,str(ENG/'judge-visibility-probe-20261129/src'));import interface
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    tail=p['interface']['chat_tail']
    old=tok.encode('Score only the target. Return exactly one line: Score: <integer from 0 to 5>.'+tail,add_special_tokens=False)
    new=tok.encode(p['interface']['instruction']+tail,add_special_tokens=False)
    d=DIRECT/'resume/run/inputs';bt=read(d/'bt.json');ids=np.memmap(d/'ids.bin','<i4','r');mask=np.memmap(d/'mask.bin','u1','r')
    dest=RUN/'inputs'/stage
    tmp=RUN/'inputs'/(stage+'.partial');tmp.mkdir(exist_ok=True);index={};offset=0
    with (tmp/'ids.bin').open('wb') as xi,(tmp/'mask.bin').open('wb') as mi:
        def add(key,q,t):
            nonlocal offset
            if key in bt:
                h=bt[key];o=h['offset'];n=h['n'];x=ids[o:o+n].tolist();m=mask[o:o+n].tolist()
            else:
                x,m,_=interface.layout(tok,dict(question=q,candidates=[t,''],domain='open',peer_before_target=False),'D',0)
            assert x[-len(old):]==old and all(m[-len(old):])
            x=x[:-len(old)]+new;m=m[:-len(old)]+[1]*len(new)
            n=len(x);xb=np.asarray(x,'<i4').tobytes();mb=bytes(m);layout=hashbytes(xb+mb+np.arange(n,dtype='<i4').tobytes())
            assert n+192<=8192 and all_binds[key]['binding']==layout and n==all_binds[key]['n']
            assert key not in index
            index[key]=dict(offset=offset,n=n,layout=layout,target_hash=hashbytes(t.encode()),question_hash=hashbytes(q.encode()))
            offset+=n;xi.write(xb);mi.write(mb)
        for c in training_cases():
            for k in c['keys']:
                if k in wanted:g.dispatch('batch_witness' if stage=='witness' else 'cache',k,c['id'],c['question'],c['targets'],add)
    assert index.keys()==wanted
    save(tmp/'index.json',index)
    seal=dict(protocol=PIN,n=len(index),stage=stage,hashes={f:filehash(tmp/f) for f in ('ids.bin','mask.bin','index.json')},safety_seal=filehash(REV/'exclusions.json'),model=p['model']['base_manifest_sha256'],tokenizer=filehash(BASE/'tokenizer.json'),instruction=hashbytes(p['interface']['instruction'].encode()),created=utc())
    if dest.exists():
        assert read(dest/'seal.json')['hashes']==seal['hashes'];shutil.rmtree(tmp)
    else:save(tmp/'seal.json',seal);tmp.rename(dest)
if __name__=='__main__':prepare(sys.argv[1])
