import collections,statistics,math,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from layout import *

def main():
    start=time.monotonic()
    hashes={}
    def pin(path,expected=None):
        h=sha(path)
        if expected is not None:assert h==expected,path
        hashes[str(path)]=h
    pin(F/'evidence-index.json','8450eeb3c100c35ef93313542a52ed8cb1f5217cef479111a17d55c9653f682b')
    index=read(F/'evidence-index.json')['hashes']
    for k in ['training.json','public.json','public-verification.json','cache-verification.json','B1/adapter_model.safetensors','B1/adapter_config.json','src/train.py','src/public.py','src/advance.py','src/judgment.py','src/retention.py','src/tsr.py']:
        pin(F/k,index[k])
    pins=read(F/'input-check.json')['verified']
    for p in [B/'schedule.json',B/'sources/preference.jsonl.gz',B/'config.json',B/'index.json',B/'src/common.py',B/'src/validation.py',B/'evaluation-plan.json',B/'model-integrity.json']:
        pin(p,pins[str(p)])
    for name,h in read(B/'model-integrity.json')['verified'].items():pin(MODEL/name,h)
    diag_check=read(D/'verification.json')
    assert diag_check['verified'] and diag_check['full_vocab_vectors_checked']==340
    pin(D/'results.json',diag_check['file_sha256']['results.json'])
    schedule=read(B/'schedule.json');rows=read_rows()
    cv=read(F/'cache-verification.json');valid=[]
    for pos,h in enumerate(cv['receipt_sha256_by_position']):
        p=F/'replay'/f'{pos:04}.json'
        assert sha(p)==h
        if read(p)['status']=='natural_stop':valid.append(pos)
    assert len(valid)==1191 and valid==cv['natural_positions_in_order']
    group={};dev=[];pref=read(F/'public-verification.json')['readout_sha256']
    for split,k in [('train','train_pair_order'),('dev','validation_direct')]:
        bins=collections.Counter(); lens=collections.Counter();bucket=collections.defaultdict(list)
        for i in schedule[k]:
            r=rows[i];w=1 if r['preference_strength']<0 else 2
            a,b=len(r['response_'+str(w)]),len(r['response_'+str(3-w)])
            tag='short' if a<b else 'long' if a>b else 'equal'
            bins[band(r)]+=1;lens[tag]+=1
            if split=='dev':
                for arm in ['B0','B1']:
                    p=F/'public'/arm/f'{i}.json';assert sha(p)==pref[arm][str(i)]
                    z=read(p);ok=int(z['prediction']==w)
                    bucket[arm+'_'+band(r)].append(ok)
                    if arm=='B1':
                        d0=z['orders'][0]['a']-z['orders'][0]['b'];d1=z['orders'][1]['a']-z['orders'][1]['b']
                        m=(d0-d1)/2;bpos=(d0+d1)/2
                        assert z['margin']==m and bool(z['agreement'])==(abs(m)>abs(bpos))
                        dev.append([ok, int(z['agreement']),abs(m)<math.log(3),tag,band(r),min(o['z_ab'] for o in z['orders'])])
        group[split]=dict(counts=dict(bins),human_winner_length=dict(lens),correct_over_total={k:[sum(v),len(v)] for k,v in bucket.items()})
    tr=group['train']['counts'];nf=tr['far_short']+tr['far_long']
    weight={k:(1 if k=='near' else nf/(2*v)) for k,v in tr.items()}
    assert abs(sum(tr[k]*weight[k] for k in tr)-5108)<1e-9
    bound=[r for r in dev if r[2]]; kept=[r for r in dev if not r[2]]
    pin(W.parents[1]/'analysis/judge-continuous-20261123/BRIEF.md')
    fit=read(F/'training.json');loops=[json.loads(l) for l in (F/'mixed-updates.jsonl').read_bytes().splitlines()]
    assert len(loops)==1277 and sha(F/'mixed-updates.jsonl')==fit['mixed_updates_sha256']
    save('static.json',dict(status='PASS',seconds=time.monotonic()-start,inputs=hashes,counts=group,weights=weight,mean_training_weight=sum(tr[k]*weight[k] for k in tr)/5108,verified_replay_receipts=len(cv['receipt_sha256_by_position']),natural_replay=len(valid),B1_boundary_descriptive=dict(threshold=math.log(3),below=len(bound),errors_below=sum(not r[0] for r in bound),disagree_below=sum(not r[1] for r in bound),kept=len(kept),kept_correct=sum(r[0] for r in kept),all_disagree=sum(not r[1] for r in dev),min_direction_mass=min(r[-1] for r in dev)),B1_train_s=fit['wall_s'],B1_update_s=sum(r['wall_s'] for r in loops),B1_peak_GiB=fit['peak_GiB'],position_summary={k:{g:[v[g]['combined_correct'],v[g]['consistent'],v[g]['n']] for g in ['all','failures','controls']} for k,v in read(D/'results.json')['by_scheme'].items()},new_model_forwards=0,tsr_label_receipts_read=0,new_api_calls=0))
if __name__=='__main__': main()
