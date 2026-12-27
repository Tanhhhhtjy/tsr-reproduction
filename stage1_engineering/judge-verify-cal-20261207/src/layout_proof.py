"""CPU physical binding and predeclared batch witness, without writing any token cache."""
import hashlib
import numpy as np
from transformers import AutoTokenizer
from rules import HOME,OLD,PUBLIC,read,save,sha
from data_audit import bind_pairs
from study import BASE
from contract import d_layout

def digest(x,m):
    h=hashlib.sha256()
    h.update(np.asarray(x,dtype='<i4').tobytes())
    h.update(bytes(m))
    h.update(np.arange(len(x),dtype='<i4').tobytes())
    return h.hexdigest()

def witness(rows):
    ranked=sorted(rows,key=lambda r:(r["n"],r["key"]))
    out=[]
    for i in range(128):
        cell=ranked[i*len(ranked)//128:(i+1)*len(ranked)//128]
        out.append(max(cell,key=lambda r:r["n"]) if i==127 else
                   min(cell,key=lambda r:hashlib.sha256(("VerifyCal/BATCH/20261207/"+r["key"]).encode()).digest()))
    assert len({r["key"] for r in out})==128
    return out

def main():
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    config=read(PUBLIC/'protocol-draft.json');tail=config["chat_tail"]
    old=tok.encode("Score only the target. Return exactly one line: Score: <integer from 0 to 5>."+tail,add_special_tokens=False)
    new=tok.encode(config["instruction"]+tail,add_special_tokens=False)
    entities={}
    def bind(key,x,m,domain):
        if x[-len(old):]!=old or m[-len(old):]!=[1]*len(old) or m.count(0)!=1184:raise ValueError("physical suffix/mask")
        xv=x[:-len(old)]+new;mv=m[:-len(old)]+[1]*len(new)
        assert len(xv)+192<=(4096 if domain=='held' else 8192)
        return dict(key=key,n=len(xv),binding=digest(xv,mv))
    a=OLD/'resume/run/inputs';ids=np.memmap(a/'ids.bin','<i4','r');mask=np.memmap(a/'mask.bin','u1','r')
    human=[]
    for k,r in read(a/'bt.json').items():
        i,n=r['offset'],r['n']
        human.append(bind(k,ids[i:i+n].tolist(),mask[i:i+n].tolist(),'human'))
    program=[]
    for r in read(HOME/'data/train-directions.json'):
        x,m,pos=d_layout(tok,r['question'],r['target'])
        assert pos==list(range(len(x)))
        program.append(bind(r['key'],x,m,'program'))
    held=[]
    held_pairs,blind=bind_pairs(read(HOME/'data/new-held-sources.json'))
    for record in blind:
        assert set(record)=={'key','question','target'}
        x,m,pos=d_layout(tok,record['question'],record['target'])
        held.append(bind(record['key'],x,m,'held'))
    save("data/blind-directions.json",blind);save("data/held-mapping.json",held_pairs)
    assert (len(human),len(program),len(held))==(10210,2304,768)
    packets={k:sorted(v,key=lambda r:r["key"]) for k,v in [('human',human),('program',program),('held',held)]}
    save("data/layout-bindings.json",packets)
    public=read(PUBLIC/'layout-bindings.json')
    save("data/batch-witness.json",dict(human=witness(human),program=witness(program)))
    save("checks/layout.json",dict(n={k:len(v) for k,v in packets.items()},binding="sha256(ids<int32LE> || mask<uint8> || arange(n)<int32LE>)",
        max_with_192={**{k:max(r["n"] for r in v)+192 for k,v in packets.items()},"original_public_pool":max(r['new_length'] for r in public)+192},
        batch_rows=256,len_strata_per_domain=128,train_capacity=8192,eval_capacity=4096,blind_scores_exist=False))
if __name__=="__main__":main()
