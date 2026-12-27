from pathlib import Path
from collections import Counter,defaultdict
import sys,math,csv,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import numpy as np
def avg(v):return statistics.mean(v) if v else None
def stats(rows):
    if not rows:return {'n':0}
    losses=[r['loss'] for r in rows]
    result=dict(n=len(rows),mean=avg(losses),median=float(np.median(losses)),p90=float(np.quantile(losses,.9)),mean_weighted_contribution=avg([r['term'] for r in rows]))
    if 'right' in rows[0]:result.update(correct=sum(r['right'] for r in rows),loss_on_wrong=avg([r['loss'] for r in rows if not r['right']]),loss_on_right=avg([r['loss'] for r in rows if r['right']]))
    if 'raw_loss' in rows[0]:
        result.update(raw_same_pairs=avg([r['raw_loss'] for r in rows]),raw_correct=sum(r['raw_right'] for r in rows),live_minus_raw=avg([r['loss']-r['raw_loss'] for r in rows]))
    return result
def cluster_interval(prog):
    # Both counterfactual variants stay together. Equal weight per source,
    # stratified by family. Compute ratio means at each resampled half.
    families=sorted({r['family'] for r in prog});rng=np.random.default_rng(20261206)
    arrays=[];nboot=4000
    for family in families:
        by=defaultdict(lambda:np.zeros((2,3)))
        for r in prog:
            if r['family']!=family:continue
            h=int(r['program_event']>384)
            by[r['source']][h,:]+=[r['loss'],r['raw_loss'],1]
        arr=np.stack([by[k] for k in sorted(by)])
        samples=rng.integers(0,len(arr),(nboot,len(arr)))
        arrays.append(arr[samples].sum(1))
    totals=sum(arrays);means=totals[:,:,:2]/totals[:,:,2:]
    dif=means[:,1,:]-means[:,0,:]
    return {'late_minus_early_CI95':np.quantile(dif[:,0],[.025,.975]).tolist(),'raw_adjusted_late_minus_early_CI95':np.quantile(dif[:,0]-dif[:,1],[.025,.975]).tolist(),'resamples':nboot,'unit':'source, stratified by family'}
def main():
    prog_map={r['id']:r for r in read(S/'private/train-pairs.json')};base=read(RUN/'checks/prefix-values.json')
    audited=read(RUN/'checks/step-audit.json');streams=defaultdict(list);flat=[];ev=0
    for step in range(1,1278):
        f=RUN/f'steps/{step:04}/receipt.json';assert sha(f)==audited['steps'][str(step)]
        rec=read(f);assert rec['updated'] and rec['step']==step
        terms=rec['terms'];assert abs(math.fsum(x['term'] for x in terms)-rec['loss'])<1e-10
        for x in terms:
            k=x['kind']
            if k=='human' and not x['mask']:
                assert x['forwards']==0;continue
            a=dict(step=step,kind=k,loss=x['loss'],term=x['term'],coefficient=x['coefficient'])
            assert abs(a['term']-a['loss']*a['coefficient'])<1e-10
            if k in ('program','human'):
                w=x['winner'];v=x['u'];d=v[w]-v[1-w];a.update(margin=d,right=d>0)
                assert abs(a['loss']-math.log1p(math.exp(-d)))<1e-12
            if k=='program':
                obj=prog_map[x['id']];ev+=1;assert x['keys']==obj['keys'] and w==obj['winner_slot']
                u=[base[k]['u'] for k in x['keys']];gap=u[w]-u[1-w]
                a.update(program_event=ev,family=obj['family'],source=obj['source'],view=obj['id'],variant=obj['variant'],raw_loss=math.log1p(math.exp(-gap)),raw_right=gap>0)
            if k in ('score','dialogue'):a.update(anchor=x['id'],tokens=x['rows'])
            streams[k].append(a);flat.append(a)
    assert {k:len(v) for k,v in streams.items()}==audited['observed']
    def halves(rows,field,last):
        return {key:stats([r for r in rows if cond(r[field])]) for key,cond in [('first',lambda x:x<=last),('last',lambda x:x>last)]}
    p=streams['program'];families=sorted({r['family'] for r in p})
    halves_by={k:halves(v,'program_event' if k=='program' else 'step',384 if k=='program' else 638) for k,v in streams.items()}
    families_out={}
    for family in families:
        rows=[a for a in p if a['family']==family]
        families_out[family]={'all':stats(rows),'global_event_half':halves(rows,'program_event',384),'within_family_equal_half':[stats(rows[:64]),stats(rows[64:])]}
    bins=[stats(p[i:i+64]) for i in range(0,768,64)]
    first=next((j for j in range(1,11) if bins[j]['mean']<bins[0]['mean'] and bins[j+1]['mean']<bins[0]['mean']),None)
    stepbins={}
    for k,rs in streams.items():
        stepbins[k]=[stats([r for r in rs if i*1277//12<r['step']<=(i+1)*1277//12]) for i in range(12)]
    keys=sorted({k for r in flat for k in r})
    with (P/'loss-events.csv').open('w') as f:
        wr=csv.DictWriter(f,fieldnames=keys);wr.writeheader();wr.writerows(flat)
    weights={k:sum(x['term'] for x in rs)/1277 for k,rs in streams.items()}
    out=dict(steps=1277,events=ev,all={k:stats(v) for k,v in streams.items()},halves=halves_by,families=families_out,program_64event_bins=bins,other_stream_step_bins=stepbins,program_onset_first_event=None if first is None else 64*first+1,program_onset_step=None if first is None else p[first*64]['step'],family_equal_half_means={h:avg([families_out[f]['global_event_half'][h]['mean'] for f in families]) for h in ('first','last')},cluster_interval=cluster_interval(p),per_step_weighted_mass_loss=weights)
    write(P/'losses.json',out)
if __name__=='__main__':main()
