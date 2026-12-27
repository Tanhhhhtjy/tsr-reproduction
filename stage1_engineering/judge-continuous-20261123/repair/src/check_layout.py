"""CPU preflight for every frozen training view and replay mask."""
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from runtime import MODEL,digest,messages
from common import read_rows
from transformers import AutoTokenizer

def main():
    isolate('layout')
    tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
    rows=read_rows();schedule=load(B/'schedule.json');order=schedule['train_pair_order']
    cv=load(OLD/'cache-verification.json');natural=cv['natural_positions_in_order']
    table={v['row']:v for v in load(B/'index.json')}
    assert len(order)==5108 and set(order).isdisjoint(schedule['validation_direct'])
    unique=set();seen=hashlib.sha256();tot=0;max_length=0
    for j in range(1277):
        step=load(PARENTS['L']/'steps'/f'{j+1:04d}.json')
        ids=order[4*j:4*j+4]
        assert [(v['row'],v['flip']) for v in step['views']]==[(i,f) for i in ids for f in (False,True)]
        for v in step['views']:
            i=v['row'];f=v['flip'];r=rows[i]
            _,p,_=messages(tok,r,'judge',f)
            assert table[i]['role']=='judge' and len(p)+2==table[i]['lengths'][int(f)]<=4096
            assert digest(p)==v['prefix_sha256'] and v['target_tokens']==2
            seen.update(bytes.fromhex(v['prefix_sha256']))
        pos=natural[j%1191]
        assert pos==step['replay']['position']
        file=OLD/'replay'/f'{pos:04d}.json';pin(file,cv['receipt_sha256_by_position'][pos]);v=load(file)
        p=messages(tok,rows[v['row']],'replay');ids=v['answer_ids']
        assert digest(p)==v['prefix_ids_sha256'] and digest(ids)==v['answer_ids_sha256']
        assert v['status']=='natural_stop' and 1<len(ids)<=512 and ids[-1]==tok.eos_token_id
        assert table[v['row']]['role']=='replay_pool' and tok.eos_token_id not in ids[:-1]
        n=len(p)+len(ids)
        assert len(p)>0 and n<=4096 and step['replay']['target_tokens']==len(ids)
        tot+=len(ids);max_length=max(max_length,n);unique.add(pos)
    assert len(unique)==1191
    put(OUT/'checks/layout.json',dict(passed=True,distinct_pairs=5108,original_order_prefixes=10216,
        historical='L committed step receipts (prefix and replay order only)',ordered_prefix_digest=seen.hexdigest(),
        replay_draws=1277,natural_unique=1191,repeated_first=86,assistant_tokens=tot,largest_replay_tokens=max_length,
        source=sha(Path(__file__)),external_calls=0,model_forwards=0))
if __name__=='__main__':main()
