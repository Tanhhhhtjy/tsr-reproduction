"""Only read the 64 selected training replay directions. Do not decode their bodies to logs."""
import hashlib,json,re
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parents[1]
R=D.parent/'accepted-run'
ENG=D.parent.parent
BASE=ENG/'judge-visibility-probe-20261129/assets/qwen'
def load(path):
    return json.loads(Path(path).read_bytes())
def write(path,value):
    path=Path(path)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,sort_keys=True,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
    tmp.replace(path)
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def obj(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def main():
    import torch
    from safetensors.torch import load_file
    from tokenizers import Tokenizer
    torch.set_num_threads(1)
    tokenizer=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    table=load(R/'fit-inputs/original.json')
    seal=load(R/'checks/cache-rows.json')
    historical=load(R/'training/kernelcheck/teacher-force64.json')
    history={a['key']:a for a in historical}
    staged={};checked=[]
    pairs=[p['keys'] for p in table['replay']]
    assert len(pairs)==32 and len(history)==64
    packs={}
    for name in ['witness','bank']:
        p=R/'inputs'/name
        packs[name]=(load(p/'index.json'),np.memmap(p/'ids.bin','<i4','r'),np.memmap(p/'mask.bin','u1','r'))
    for pair in pairs:
        for k in pair:
            r=table['rows'][k];f=Path(r['rowfile']);s=seal[k]
            idx,allx,allm=packs[r['package']]
            meta=idx[k];n=meta['n'];off=meta['offset'];x=allx[off:off+n];m=allm[off:off+n]
            layout=hashlib.sha256(x.tobytes()+m.tobytes()+np.arange(n,dtype='<i4').tobytes()).hexdigest()
            receipt=load(f.parent/'receipt.json'); record=receipt['record'];online=load(f.parent/'online.json')
            assert sha(f)==s['score_sha256'] and sha(f.parent/'receipt.json')==s['file_sha256'] and sha(f.parent/'online.json')==s['online']
            assert record['binding']['batch']==1 and record['binding']['key']==k
            assert layout==meta['layout']==record['binding']['layout']==online['layout']
            assert record['ids']==r['ids'] and obj(r['ids'])==online['token_sha']
            assert obj(record)==receipt['sha256']==s['receipt']==online['sha256']
            ids=r['ids']; decode=lambda a:tokenizer.decode(a,skip_special_tokens=False)
            j=next(i for i,t in enumerate(ids) if 15<=t<=20 and re.search(r'Score:\s*\Z',decode(ids[:i])))
            assert j==record['coords']['mark']==online['coords']['mark']==r['coords']['mark'] and r['coords']['score']==ids[j]-15
            row=load_file(str(f))['row']
            digest=hashlib.sha256(f'{row.dtype}/{tuple(row.shape)}/'.encode()+row.contiguous().view(torch.uint8).numpy().tobytes()).hexdigest()
            assert digest==s['row_sha256']==record['score_row']==online['row'] and row.argmax().item()==ids[j]
            traced={'key':k,'n':n,'j':j,'logit_position':n+j-1,'digit_position':n+j,'digit_id':ids[j],'prefix_tail_ids':ids[max(0,j-3):j],'layout_hash':layout,'prefix_hash':obj([x.tolist()+ids[:j],m.tolist()+[1]*j,list(range(n+j))]),'masked_slots':int((m==0).sum()),'score_row_hash':digest,'receipt_path':str(f),'pass_old':history[k]['pass_row'],'old_diff':history[k]['diff'],'record_online_file_sha':s['online']}
            checked.append(traced)
            staged[k]={'x':x.tolist(),'mask':m.tolist(),'prefix':ids[:j],'digit':ids[j],'failed':not history[k]['pass_row']}
    assert len(staged)==64 and sum(z['failed'] for z in staged.values())==18
    write(D/'checks/coordinates.json',checked);write(D/'checks/pairs.json',pairs)
    write(D/'checks/replay-inputs.json',staged)
    write(D/'checks/input-hashes.json',{str(p):sha(p) for p in (R/'fit-inputs/original.json',R/'checks/cache-rows.json',R/'training/kernelcheck/teacher-force64.json',R/'src/training.py',R/'src/generate.py',BASE/'config.json',BASE/'tokenizer.json')})
if __name__=='__main__':main()
