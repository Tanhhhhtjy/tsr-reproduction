"""Verify exported rows, aggregate transitions and source SHA-256 without model dependencies."""
import hashlib,json
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import groupby
from statistics import median
D=Path(__file__).resolve().parent
ROOT=D.parents[2]
load=lambda p:json.loads(p.read_bytes())
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(4<<20),b''):h.update(chunk)
    return h.hexdigest()
def main():
    pin=load(D/'input-hashes.json')
    paths={**pin['metadata_sha256'],**pin['sealed_tensor_hashes_from_signed_indexes']}
    def verified(item):
        p,h=item;path=ROOT/p
        assert digest(path)==h,p
        return path.stat().st_size
    with ThreadPoolExecutor(max_workers=4) as pool: size=sum(pool.map(verified,paths.items()))
    sub=load(D/'results.json');qs=load(D/'public-questions.json');ss=load(D/'closed-sources.json');ds=load(D/'pool-candidates.json')
    formal=D.parent/'numerical-run';final=load(formal/'summary.json');assert final['route']=='STOP_SCIENTIFIC' and final['formal_steps']==1277
    for name,pred in [('all',lambda r:True),('long',lambda r:r['delta_chars']>=0),('open',lambda r:r['bin']=='open'),('closed',lambda r:r['bin']=='closed'),('mixed',lambda r:r['bin']=='mixed')]:
        for m in ('Cal_D','raw_D','raw_verify'):
            table=Counter()
            for r in filter(pred,qs):
                def ok(model):
                    pair=r['score'][model];w=r['winner'];return None not in pair and pair[w]>pair[1-w]
                table[(ok(m),ok('scorecal'))]+=1
            s=sub['public'][name][m];assert (s['gain'],s['loss'],s['both'],s['neither'])==(table[False,True],table[True,False],table[True,True],table[False,False])
    def cwin(src,m):
        return all(v[m]['u_true']>v[m]['u_false'] for v in src['views'])
    cm=Counter((cwin(x,'raw_verify'),cwin(x,'scorecal')) for x in ss)
    assert cm[False,True]==31 and cm[True,False]==26 and sum(cm.values())==192
    group_table=load(D/'pool-groups.json')
    for m in group_table:
        for i,t in enumerate(('1','3')):
            n=0
            for gid,items in groupby(sorted(ds,key=lambda r:r['group']),key=lambda r:r['group']):
                g=list(items);margins=[a['readout'][m][i]-b['readout'][m][i] for a in g for b in g];maximum=max(margins)
                legal=any(a['chars']<=2500 and a['text_sha']!=b['text_sha'] and maximum>0 and a['readout'][m][i]==max(x['readout'][m][i] for x in g) and b['readout'][m][i]==min(x['readout'][m][i] for x in g) for a in g for b in g)
                scored=group_table[m][t][gid];assert legal==(scored['legal_pair'] is not None) and abs(maximum-scored['spread'])<1e-14
                n+=legal
            assert sub['pool'][m][t]['legal']==n
    support=load(D/'score-support.json')
    for model in ('scorecal','raw_D','raw_verify'):
        rows=sub['pool'][model]['3']; sup=support['pool'][model]
        assert sum(sup['numeric_digit_hist'].values())==rows['distribution']['n']==105
        assert sup['pair_counts']['pairs']==315
        highs=sum(sum(r['readout'][model][1]>=4.99 for r in v)*(sum(r['readout'][model][1]>=4.99 for r in v)-1)//2
                  for v in ([x for x in ds if x['group']==gid] for gid in set(row['group'] for row in ds)))
        assert highs==sup['pair_counts']['both_u_ge_499']
    assert all(support['raw_training_active'][k]['n']==sub['training_base_digits'][k]['n'] for k in ('human','program'))
    out=dict(verified=True,input_files_checked=len(paths),sha256_bytes_checked=size,public=272,closed_sources=192,pool_directions=105,route=final['route'],gpu_seconds=0,api_calls=0,
             output_sha256={name:digest(D/name) for name in ('results.json','pool-groups.json','pool-candidates.json','public-questions.json','closed-sources.json','input-hashes.json','score-support.json','recompute.py','secondary.py','verify.py','make_report.py')})
    (D/'verification.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
