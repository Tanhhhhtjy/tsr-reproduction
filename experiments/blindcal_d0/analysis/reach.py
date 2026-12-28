"""Exact unchanged-input lower bound on remaining errors, not a forecast for future weights."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
def run():
    clear_devices();verify_pin()
    p=read(PRIV/'program.json');w=read(D/'tables/primary-view.json')
    records=read(D/'seals/pair-index.json')
    q=read(D/'seals/text-analysis.json')['typed']
    scores=read(D/'tables/primary-scores.json')
    miss={};table={};patterns=defaultdict(Counter)
    for v,z in p.items():
        layout_match=[]
        for j in (0,1):
            nat,ctrl=[records[job_id(v,a,j)]['row']for a in ('native','control')]
            same=nat['layout']==ctrl['layout'];layout_match.append(same)
            if same:ensure(nat['ids']==ctrl['ids']and nat['logits_sha256']==ctrl['logits_sha256'])
        exact=q[job_id(v,'q',0)]['correct']
        ensure(layout_match==[exact,exact])
        a,b=w[v]['native'],w[v]['control']
        if exact:
            ensure(a==b)
        for arm,arm_score in (('native',a),('control',b)):
            if arm_score['flip']:patterns[arm+'/order']['AA'if arm_score['forward']>0 else 'BB']+=1
            if z['style'].startswith('dual'):
                ordering=z['claims'][::1 if z['positions'][0]=='first'else -1]
                for ix in [0,1]:
                    actual=scores[job_id(v,arm,ix)]['claims']['identified']or[]
                    s=''.join(str(ordering.index(t)+1)if t in ordering else '?'for t in actual)
                    patterns[arm+'/'+z['style']][s or 'NA']+=1
        miss[v]=dict(source=z['source'],family=z['family'],unchanged=exact,
                     native_miss=not a['correct'],control_miss=not b['correct'],
                     invalid=a['order']=='invalid',unchanged_failure=exact and not a['correct'])
    for t,scope in [('all',(*OLD,*PROXY)),('legacy',OLD),('proxy',PROXY),*((x,[x])for x in (*OLD,*PROXY))]:
        by=defaultdict(list);view=Counter();mx=Counter()
        for v,z in miss.items():
            if z['family']not in scope:continue
            by[z['source']].append(z)
            view.update({k:int(w)for k,w in z.items()if isinstance(w,bool)})
        for sid,rows in by.items():
            ensure(len(rows)==2)
            a=any(v['native_miss']for v in rows);b=any(v['control_miss']for v in rows)
            fixed=any(v['unchanged_failure']for v in rows)
            fix_valid=any(v['unchanged_failure']and not v['invalid']for v in rows)
            mx['n']+=1
            mx['at_least_one_changed_reference']+=not all(v['unchanged']for v in rows)
            mx['all_references_identical']+=all(v['unchanged']for v in rows)
            mx['fixed_failure']+=fixed;mx['fixed_failure_precluding_even_format_repair']+=fix_valid
            mx['neither']+=a and b
            mx['either_choice_by_view']+=not any(v['native_miss']and v['control_miss']for v in rows)
            mx['change_wrong_refs_only_ceiling']+=not fixed
            mx['plus_repair_unreadable_ceiling']+=not fix_valid
            mx['source_chooser']+=not a or not b
            mx['both']+=not a and not b
            mx['native_only']+=not a and b
            mx['control_only']+=a and not b
        table[t]=dict(views=view,sources=mx)
    write(D/'tables/reach.json',dict(by_group=table,selection_patterns=patterns,protocol=pin(),interpretation='Assumes no change to any comparison whose native reference is already correct. Selection by known outcomes is unattainable and for diagnosis only. No general model upper bound.'))
    put(D/'tables/reach.jsonl',''.join(compact(dict(k=k,**z))+'\n'for k,z in miss.items()),True)
    print(compact(table['all']))
if __name__=='__main__':run()
