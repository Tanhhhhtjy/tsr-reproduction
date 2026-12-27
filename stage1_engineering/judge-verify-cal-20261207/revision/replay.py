"""CPU reproduction, using only TRAIN pilot rows. Votes are joined after all decisions are complete."""
import hashlib
import json
import statistics
import sys
from collections import Counter,defaultdict
from pathlib import Path
from tokenizers import Tokenizer

HERE=Path(__file__).resolve().parent
P=HERE.parent
sys.path[:0]=[str(P/'src'),str(P/'runtime')]
from io_util import BASE,hash_file,read,put,bind_filter_snapshot
from selection import seed
from program_data import solve
from claim_filter import candidate_claim,legacy
from trace_checks import assess
from rules import marks

def main():
    assert hash_file(P/'protocol.json')=='2ca348bd752de86f37f666570763b2739428c242361e53d276dca10603f05d1b'
    bind_filter_snapshot()
    d=P/'pilot'
    raw=read(d/'raw-manifest.json'); coverage=read(d/'verification.json')
    assert hash_file(d/'raw-manifest.json')==coverage['manifest_sha']
    tk=Tokenizer.from_file(str(BASE/'tokenizer.json'));decode=lambda xs:tk.decode(xs,skip_special_tokens=False)
    set_ids=set(read(P/'data/pilot.json'))
    source={s['source']:s for s in read(P/'data/train-sources.json') if s['source'] in set_ids}
    inputs={r['key']:r for r in read(d/'inputs.json')}
    sealed=read(d/'input-seal.json')
    assert hash_file(d/'inputs.json')==sealed['inputs_sha']
    rows=[]; samples={}; counts=defaultdict(Counter); k8=defaultdict(list); selected={}
    for pair in read(P/'data/train-pairs.json'):
        if pair['source'] not in source:continue
        s=source[pair['source']]; idx=pair['variant']; q=s['rows'][idx];gold=q['value'];foil=s['rows'][1-idx]['value']
        for j,key in enumerate(pair['keys']):
            target=q['slots'][j]
            good,claimed,style=solve(q['question'],target);claim=candidate_claim(target)
            assert (good,claimed,style)==(j==pair['winner_slot'],claim.value,s['style'])
            assert (claim.value==gold)==good
            for draw in range(8):
                ref=d/'raw'/key/f'{draw}.json'; record=read(ref); digest=hash_file(ref)
                assert raw[key+'/'+str(draw)]['receipt_sha']==digest
                assert (record['key'],record['seed'],record['draw'],record['binding'])==(key,seed(key,draw),draw,inputs[key]['binding'])
                ids=record['output_ids']
                logit=ref.with_suffix('.safetensors')
                assert record['score_sha']==hash_file(logit)
                first=marks(ids,decode)[0];assert record['first']==first
                span,old=assess(ids,record['stop'],decode,s['family'],q['question'],gold,foil,good)
                assert old==raw[key+'/'+str(draw)]['decision']
                add=legacy(span['body'],s['family'],q['question'],claim,gold,foil) if old=='OK' else None
                ok=add=='OK'
                r=dict(key=key,source=s['source'],view=pair['id'],family=s['family'],style=s['style'],positive=good,draw=draw,n_tokens=len(ids),receipt_sha=digest,old=old,new_clause_check=add,retained=ok)
                rows.append(r);samples[digest]=r;k8[key].append(r)
                if ok:selected.setdefault((s['family'],s['style']),[]).append(len(ids))
    assert len(rows)==len(samples)==2304 and len(k8)==288 and all(len(rs)==8 for rs in k8.values())
    assert sum(r['old']=='OK' for r in rows)==621
    median={cell:statistics.median(v) for cell,v in selected.items()};byview=defaultdict(list)
    chosen=[]
    for key,rs in k8.items():
        r=rs[0]; new=[v for v in rs if v['retained']];old=[v for v in rs if v['old']=='OK']
        if new:
            m=median[r['family'],r['style']];select=min(new,key=lambda x:(abs(x['n_tokens']-m),x['draw']))
            chosen.append({'key':key,'draw':select['draw'],'receipt_sha':select['receipt_sha']})
        byview[r['view']].append((bool(old),bool(new),r))
        for g in ['all','family/'+r['family'],'style/'+r['style'],'cell/'+r['family']+'/'+r['style'],'polarity/'+str(r['positive'])]:
            counts[g].update(directions=1,draws=8,old_directions=bool(old),new_directions=bool(new),old_draws=len(old),new_draws=len(new))
    for sides in byview.values():
        assert len(sides)==2
        r=sides[0][-1]
        for g in ['all','family/'+r['family'],'style/'+r['style'],'cell/'+r['family']+'/'+r['style']]:
            counts[g].update(views=1,old_both=all(v[0] for v in sides),new_both=all(v[1] for v in sides))
    assert len(byview)==144 and counts['all']['old_directions']==205 and counts['all']['old_both']==74
    # Post-hoc join to the frozen blind truth. The filter never receives these fields.
    joined=[]
    for v in read(d/'blind/final-join.json')['rows']:
        r=samples[v['trace_sha']]
        assert r['key']==v['key'] and r['old']=='OK'
        joined.append(dict(key=r['key'],draw=r['draw'],sha=v['trace_sha'],adjudicated=v['final_verdict'],blind_category=v['final_category'],filter_result=r['new_clause_check'],survived=r['retained']))
    assert len(joined)==32 and sum(r['adjudicated']=='CRITICAL' for r in joined)==7
    rowfile=HERE/'draw-decisions.jsonl'
    rowfile.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in sorted(rows,key=lambda x:(x['key'],x['draw']))))
    put(HERE/'selected.json',chosen)
    bind=[P/'protocol.json',P/'data/train-sources.json',P/'data/train-pairs.json',P/'data/pilot.json',d/'input-seal.json',d/'raw-manifest.json',d/'verification.json',d/'blind/final-join.json',d/'frozen/FILTER_SPEC.md',P/'src/trace_checks.py',P/'src/filtering.py',BASE/'tokenizer.json',HERE/'claim_filter.py',Path(__file__)]
    put(HERE/'replay.json',dict(status='DEVELOPMENT_REPLAY',gpu_seconds=0,new_generations=0,protocol_unchanged=True,inputs_and_code_sha={str(f.relative_to(P.parent)) if f.is_relative_to(P.parent) else str(f):hash_file(f) for f in bind},decisions_sha=hash_file(rowfile),selected_sha=hash_file(HERE/'selected.json'),slices=counts,median_tokens={'/'.join(k):v for k,v in median.items()},reasons_on_old_accepts=Counter(r['new_clause_check'] for r in rows if r['old']=='OK'),review32=joined,review_matrix=Counter(r['adjudicated']+'/'+('kept' if r['survived'] else 'rejected') for r in joined)))
if __name__=='__main__':
    main()
