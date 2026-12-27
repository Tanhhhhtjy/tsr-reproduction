"""Explanatory decomposition only. Missing votes under the archived stop stay unobserved."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,A,F,read,save,d,h,pin,seen,Counter,Fr
def part(rows):
    hit=[x for x in rows if x['case']=='miss']
    possible=[x for x in rows if x['case']=='possible']
    flag=[x for x in hit if x['flag']]
    amb=[x for x in possible if x['flag']]
    lossy=[x for x in rows if x['case']=='head' and x['flag']]
    first=sum(x['case']=='head' for x in rows)
    return dict(n=len(rows),opened=first,
        head_counts=Counter(x['case'] for x in rows),
        marked_counts=Counter(x['case'] for x in rows if x['flag']),
        known_missed=len(hit),unknown_missed=len(possible),known_marked_missed=len(flag),
        unknown_marked_missed=len(amb),marked_good=len(lossy),
        possible_new_Y_if_oracle=[len(flag),len(flag)+len(amb)],
        unmarked_miss_lower=len(hit)-len(flag),unmarked_miss_upper=len(hit)+len(possible)-len(flag)-len(amb),
        missed_marked_fraction_min=len(flag)/(len(hit)+len(possible)-len(amb)),
        missed_marked_fraction_max=(len(flag)+len(amb))/(len(hit)+len(amb)),
        among_marked_known_misses=Counter(x['fallback'] for x in flag),
        among_marked_known_negatives=Counter(x['case'] for x in rows if x['head']=='N' and x['flag']),
        marked_bad_meets_direct_replacement_limit=len([x for x in flag+amb if x['head']=='N']))
def matched(rows,restrict):
    scores=[]
    for x in rows:
        if x['head']!='N' or x['case']!='miss':continue
        pairs=[y for y in x['comparisons'] if not restrict or y['near']]
        if pairs:scores.append((sum(y['win'] for y in pairs)/len(pairs),sum(y['least'] for y in pairs)/len(pairs),x['flag']))
    n=len(scores)
    return dict(n=n,better=sum(a>.5 for a,b,f in scores),tied=sum(a==.5 for a,b,f in scores),
                worse=sum(a<.5 for a,b,f in scores),Y_avg_win=sum(a for a,b,f in scores)/n,
                mean_Y_least=sum(b for a,b,f in scores)/n,flag=sum(f for a,b,f in scores))
def decomposition(rows,stats):
    d={r['root']:r for r in rows}
    def extract(z):
        expect=sum(Fr(q['N'],q['N']+q['Y']) for q in z)
        obs=sum(q['outlier_N'] for q in z)
        return dict(n=len(z),observed=obs,mean=float(expect),excess=obs-float(expect),
                    mixed=sum(q['N']*q['Y']>0 for q in z))
    return {name:extract([t for t in stats if d[t['root']]['flag']==flag]) for name,flag in [('first',True),('other',False)]}
def main():
    pin(Path(__file__).resolve());pin(A/'ATTRIBUTION.md')
    rows=read(R/'checks/joined.json')
    orders=read(F/'run/order.json')
    visits=read(F/'run/walk.json')['visited']
    tab=[]
    for r in rows:
        i=r['root'];a=r['arm'];top=r['top']
        if a.startswith('fresh'):
            key=a[-1];order=orders[i][key]['order']
            visit=visits[i][key]
            assert order[:len(visit)]==visit and order[1:]==sorted(order[1:],key=lambda k:h('dream-fresh-extra/'+key+'/'+i+'/'+k))
            assert all((x['key'] in visit)==(x['grade']!='unread') for x in top)
            assert sum(x['grade']=='Y' for x in top)<=1
            assert all(x['key']==visit[-1] for x in top if x['grade']=='Y')
        better=[(j,x) for j,x in enumerate(top) if j!=0 and x['grade']=='Y']
        case=('empty' if not top else 'head' if r['head']=='Y' else 'miss' if better else 'possible' if any(x['grade']=='unread' for x in top) else 'exhausted_top')
        pairs=[]
        if case=='miss':
            for j,x in better:
                delta=Fr(x['support'])-Fr(top[0]['support'])
                pairs.append(dict(index=j,win=float(delta>0)+0.5*int(delta==0),least=(j==r['least']),near=abs(x['chars']-top[0]['chars'])<=100))
        tab.append(dict(arm=a,root=i,head=r['head'],k=r['k'],flag=r['flag'],fallback=r['fallback'],case=case,comparisons=pairs))
    res={}
    for a in ('fresh_h','old_h','fresh_b'):
        rr=[x for x in tab if x['arm']==a]
        x=part(rr);x['known_N_to_Y']=matched(rr,False);x['known_N_to_Y_near']=matched(rr,True)
        if a=='old_h':x['decomposition']=decomposition(rr,read(R/'checks/old-exact.json'))
        res[a]=x
        print(a,x)
    assert [x['known_missed'] for x in res.values()]==[122,33,94]
    save('checks/attribution-rows.json',tab)
    save('checks/attribution.json',dict(pins=seen,results=res))
if __name__=='__main__':main()
