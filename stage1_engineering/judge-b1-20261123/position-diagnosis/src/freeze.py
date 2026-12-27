import collections,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from local import *
from transformers import AutoTokenizer

def main():
    assert sha(PROTO)==PROTO_SHA and sha(F/'evidence-index.json')==FORMAL_INDEX_SHA
    fpin=read(F/'evidence-index.json')['hashes']
    vpin=read(F/'input-check.json')['verified']
    paths={}
    def checked(p,h):
        assert sha(p)==h,p
        paths[str(p)]=h
    for name in ('public-verification.json','public.json','training.json','training-verification.json','B1/adapter_model.safetensors','B1/adapter_config.json','src/judgment.py','src/runtime.py','src/public.py'):
        checked(F/name,fpin[name])
    fp=read(F/'public-verification.json')
    assert fp['verified'] and fp['passed'] is False and fp['result_sha256']==sha(F/'public.json')
    for p in (E/'schedule.json',E/'index.json',E/'model-integrity.json',E/'src/common.py',E/'sources/preference.jsonl.gz'):
        checked(p,vpin[str(p)])
    model=read(E/'model-integrity.json')
    for name,h in model['verified'].items():checked(MODEL/name,h)
    assert sha(MODEL/'.done.json')==model['marker_sha256']
    tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
    ids={ch:tok.encode(ch,add_special_tokens=False) for ch in 'ABXY'}
    assert all(len(v)==1 and tok.decode(v)==k for k,v in ids.items()) and len(set(x[0] for x in ids.values()))==4
    rows=read_rows();candidates=collections.defaultdict(list);fail=[]; lookup={}
    order=read(E/'schedule.json')['validation_direct']
    assert len(order)==len(set(order))==290
    for row in order:
        p=historical(row);checked(p,fp['readout_sha256']['B1'][str(row)])
        orig=read(p);item=rows[row];x,y,z,t=orig['logits']
        a= x-y; b=z-t
        w=1 if item['preference_strength']<0 else 2
        assert orig['row']==row and orig['winner']==w and orig['prompt_sha256']==key(item['prompt'])
        ll=[len(item['response_1']),len(item['response_2'])]
        wl='longer' if ll[w-1]>ll[2-w] else 'shorter'
        assert ll[0]!=ll[1] and orig['winner_length']==wl
        if a*b<0:
            if (1 if a>0 else 2)!=w:continue
            typ='control';candidates[w,wl].append(row)
        else:
            typ='A/A' if min(a,b)>0 else 'B/B' if max(a,b)<0 else 'one_tie'
            if typ=='one_tie':assert (a==0)!=(b==0)
            fail.append(row)
        lookup[row]=dict(row=row,case_type=typ,winner=w,winner_length=wl,preference_strength=item['preference_strength'],lengths=ll,prompt_sha256=key(item['prompt']),response_sha256=[key(item['response_1']),key(item['response_2'])],historical_sha256=sha(p))
    counts=collections.Counter(lookup[i]['case_type'] for i in fail)
    assert dict(counts)=={'A/A':52,'B/B':5,'one_tie':8}
    assert len(candidates)==4 and all(len(g)>=5 for g in candidates.values())
    cells={f'{w}_{l}':dict(eligible=len(rs),selected=sorted(rs,key=lambda i:(rank(i),i))[:5]) for (w,l),rs in candidates.items()}
    selected=sorted(fail+[i for c in cells.values() for i in c['selected']])
    assert len(selected)==len(set(selected))==85
    prefixes={}
    for row in selected:
        for letters in ('AB','XY'):
            for swap in (False,True):
                ids_here,prompt_sha=render(tok,rows[row],letters,swap)
                if letters=='AB':assert digest(ids_here)==read(historical(row))['orders'][int(swap)]['prefix_sha256']
                prefixes[view_id(row,letters,swap)]=dict(ids=ids_here,prefix_sha256=digest(ids_here),rendered_text_sha256=prompt_sha)
    (W/'protocol.json').write_bytes(PROTO.read_bytes())
    save('input-pins.json',paths)
    save('prefixes.json',prefixes)
    save('sample.json',dict(protocol_sha256=sha(PROTO),input_pins_sha256=sha(W/'input-pins.json'),prefixes_sha256=sha(W/'prefixes.json'),base_marker_sha256=model['marker_sha256'],token_ids={k:v[0] for k,v in ids.items()},single_token_at_all_340_assistant_boundaries=True,case_type_counts=dict(counts,control=20),sampling='5 per canonical human winner slot x winner-length cell, ascending sha256(UTF-8 decimal seed + colon + zero-based source row), row number breaks hash ties',hash_seed=SEED,control_cells=cells,cases=[lookup[i] for i in selected]))
    save('freeze-receipt.json',dict(sample_sha256=sha(W/'sample.json'),protocol_sha256=PROTO_SHA,index_sha256=FORMAL_INDEX_SHA,prefix_count=len(prefixes),frozen_unix=time.time(),model_forwards=0))
    print('frozen',sha(W/'sample.json'),ids,cells,flush=True)

if __name__=='__main__':main()
