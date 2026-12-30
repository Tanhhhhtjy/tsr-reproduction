"""Post-decision descriptions only. Reads the current local decisions, not any underlying panel or new model."""
import sys, math
from pathlib import Path
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'src'))
import fit_common as c
import panel_archive as arch
from statistics import median
import check_train
def train_windows():
    s=c.RUN/'training/formal'
    tr=c.check_frozen(s.parent/'trainer.json',c.read(c.V5/'fit-admission.json')['trainer'])
    assert c.read(c.RUN/'evaluation/access.json')['source_arms']==['final-384']
    nn=sum(bool(t['q_obj_kl'])for t in tr['steps'])
    out=[]
    for start in range(0,384,96):
        accum=defaultdict(list);clips=0;grad=[];secs=[]
        for i in range(start+1,start+97):
            both=[c.read(s/'steps'/f'{i:03d}-{j}.json') for j in range(2)]
            b=tr['steps'][i-1]
            scalars,err=check_train.check_block(b,both,tr['program'],tr['people'],nn)
            for name,coef,term in scalars:accum[name].append((coef,term))
            stats=both[0]['stats']
            grad.append(stats['ratio_5']);clips+=int(stats['clip_factor']<1)
            secs.append(max(v['seconds'] for v in both))
        out.append(dict(interval=[start+1,start+96],count_clipped=clips,median_norm_ratio=median(grad),median_compute_s=median(secs),
            descriptive_only={name:dict(n=len(z),coefficient_weighted_mean=math.fsum(v for u,v in z)/math.fsum(u for u,v in z))for name,z in accum.items()}))
    assert sum(z['count_clipped']for z in out)==c.read(c.RUN/'independent-training.json')['clip_count']
    return out

def totals(rows):
    return dict(n=len(rows),calibrated=sum(x for x,y in rows),baseline=sum(y for x,y in rows),
                gained=sum(x and not y for x,y in rows),lost=sum(not x and y for x,y in rows))
def collect():
    c.clear_devices()
    d=c.RUN/'evaluation'
    approved=c.read(d/'decision.json')
    assert approved['complete']and approved['independent']['official_vs_frozen']=='agree'and approved['monitor']['verified']
    for filename,sha in approved['digests'].items():
        assert c.hashfile(d/filename)==sha
    frozen=c.read(d/'authorized-join.json')
    seal=c.read(d/'seals/outputs.json')
    assert frozen['seal']==c.idh(seal)
    r=c.read(d/'judgments.json');m=c.read(d/'panels.json')
    edges=c.read(d/'work.json')['pairs'];assert c.idh(edges)==seal['edges']
    base=frozen['archive']
    closed,public,anchors,pool,fg,slots,sv,ds=arch.rebuild(base,edges)
    by=defaultdict(list);vby=defaultdict(Counter)
    for z in closed:
        flags=[r[pid]['pass_view']for pid,_ in z['views']]
        label=base['labels'][z['views'][0][0]]
        for g in ('all','family/'+label['family'],'style/'+label['style']):
            by[g].append((all(flags),z['base']))
            for key,b in z['views']:
                v=r[key];vby[g].update(views=1,correct=int(v['pass_view']),objective=int(v['route']=='Reference'),
                                    opposite=int(v['order_class']=='opposite'),invalid=int(v['order_class']=='invalid'))
    cs={k:dict(**totals(v),view=dict(vby[k]))for k,v in sorted(by.items())}
    a=cs['all']
    assert (a['calibrated'],a['gained'],a['lost'],a['baseline'])==(m['closed'][0],*m['closed'][-2:],100)
    assert a['view']['correct']==approved['diagnostics']['closed_views_correct']
    ps={}
    for subset in ('all','short','near','long'):
        rr=[z for z in public if subset=='all' or z[subset]]
        ps[subset]={b:totals([(r[z['pid']]['pass_view'],z[b])for z in rr])for b in ('raw','cal','untrained')}
    assert ps['all']['raw']['calibrated']==m['public_correct']
    assert [ps[t]['raw']['calibrated']for t in ('short','near','long')]==m['public'][:3]
    by_kind=defaultdict(Counter)
    for v in r.values():
        by_kind[v['kind']].update({v['route']:1})
    assert sum(sum(v.values())for v in by_kind.values())==1276
    return dict(decision=c.hashfile(d/'decision.json'),terminal=seal['model'],unique_fit=True,
         route=approved['route'],closed_by_source=cs,public_by_pair=ps,edge_routes=by_kind,
         optimizer_quarters=train_windows(),scope='Descriptive only, fixed training windows are not validation sets. No change to any test or endpoint.')
if __name__=='__main__':
    result=collect()
    c.write(HERE/'fit_descriptives.json',result)
    print(c.compact(dict(route=result['route'],closed=result['closed_by_source']['all'],public=result['public_by_pair']['all'])))
