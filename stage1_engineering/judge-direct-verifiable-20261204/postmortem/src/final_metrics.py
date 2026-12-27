from pathlib import Path
from collections import Counter,defaultdict
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from metrics import *
def main():
    plan=read(P/'plan.json');ids=set(plan['sources']);end={}
    for j in ('fitseen-0','fitseen-1'):
        v=read(P/'verified'/(j+'.json'))['values'];assert not end.keys()&v.keys();end.update(v)
    assert len(end)==1536
    rt=make_views('train',archive('prefix'));et=make_views('train',end)
    rh=make_views('held',archive('raw-held'));eh=make_views('held',archive('terminal-held'))
    t={
        'raw':analyze(rt),'terminal':analyze(et),'paired':compare(et,rt),
        'family_gains':{f:compare([r for r in et if r['family']==f],[r for r in rt if r['family']==f]) for f in sorted({r['family'] for r in rt})}}
    for key,v in [('raw',rt),('terminal',et)]:write(P/('train-'+key+'-views.json'),v)
    write(P/'train-performance.json',t)
    hist={0:[r for r in rh if r['source'] in ids],1277:[r for r in eh if r['source'] in ids]}
    for step in (256,512,768,1024):
        v=read(P/'verified'/f'path-{step:04}.json')['values'];assert len(v)==192
        hist[step]=make_views('held',v,ids)
    stats={str(k):analyze(v) for k,v in sorted(hist.items())}
    paired={str(k):compare(hist[k],hist[1277]) for k in (256,512,768,1024)}
    order=sorted(paired,key=lambda k:paired[k]['paired_two_sided_p']);adj=0.
    for i,k in enumerate(order):
        adj=max(adj,min(1.,(4-i)*paired[k]['paired_two_sided_p']));paired[k]['holm_p']=adj
    f=[{'source':s,**{str(step):flagdict(rows)[s] for step,rows in hist.items()}} for s in sorted(ids)]
    write(P/'trajectory.json',dict(step_stats=stats,earlier_minus_terminal=paired,source_correct_view_counts=f,frozen_plan=sha(P/'plan.json'),endpoints_reused=[0,1277]))
    # Native probabilities of raw and terminal plus the actual training-time conditional utility contrast.
    progrows=list(csv.DictReader((P/'loss-events.csv').open()));idx={r['view']:r for r in progrows if r['kind']=='program'}
    tr_by={r['view']:r for r in et}
    details={}
    for fam in sorted({r['family'] for r in et}):
        rs=[r for r in et if r['family']==fam]
        details[fam]=dict(online_preupdate_mean=mean(float(idx[r['view']]['loss']) for r in rs),terminal_fresh_mean=mean(math.log1p(math.exp(-r['margin'])) for r in rs if r['margin'] is not None),online_preupdate_correct=sum(idx[r['view']]['right']=='True' for r in rs),terminal_fresh_correct=sum(r['correct'] for r in rs))
    t=json.loads((P/'train-performance.json').read_bytes());t['online_vs_terminal']=details;write(P/'train-performance.json',t)
if __name__=='__main__':main()
