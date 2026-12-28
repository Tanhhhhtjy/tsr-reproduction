"""Exploratory tabulation only. Uses sealed rows after both primary implementations agree."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import jobs
def audit():
    clear_devices();verify_pin()
    d=D/'tables';assert read(d/'verification.json')['success']
    views=read(d/'views.json');directions=read(d/'directions.json');mixed=read(d/'mixed.json')
    gold=read(PRIV/'witness-program.json')
    left=Counter();failures=[];duals={};markers={}
    for stage in ('control','post'):
        front=[v[stage] for v in views.values()if v['style']=='dual_front']
        assert len(front)==24
        two=[tuple(int(t['claim']['both'])for t in row['orders'])for row in front]
        exact=Counter(sum(p)for p in two)
        duals[stage]=dict(two=exact[2],one=exact[1],neither=exact[0],
             empirical_extraction_by_order=list(map(sum,zip(*two))),exact_prefix=sum(v['prefix']for v in front),
             strict_same=sum(v['order']=='same'for v in front),both_orders_right=sum(v['both_orders']for v in front))
    for k,v in views.items():
        arm=v['control']
        if not arm['extraction']:continue
        outs=[]
        for order in arm['orders']:
            txt=directions[order['k']]['text']
            m=re.search(r'(?m)^Reference is ([A-Za-z0-9]+);',txt)
            outs.append(m[1] if m else None)
        t=gold[k];truth=t['gold']
        rewritten=sum(x is not None and x!=truth for x in outs)
        left['%s/wrong_quoted_%d/missing_%d'%('right'if arm['correct'] else 'wrong',rewritten,outs.count(None))]+=1
        if not arm['correct']:
            failures.append(dict(hash=k[:10],family=v['family'],style=v['style'],given=truth,AB_claims=t['claims'],
                stated_AB_BA=outs,order=arm['order'],gap=arm['gap'],other_value_quoted=sum(x==t['claims'][1-t['winner']]for x in outs)))
    _,mh,_,_=jobs.corpus()
    for a,pair in [('base',B),('post',U)]:
        bad=[k for k,t in mixed.items() if t[a]['intrusion']]
        template_lines=0
        for k in bad:
            for j in (0,1):
                tt=directions[jobs.bid(k,'human',j,pair)]['text']
                template_lines+=int(bool(re.search(r'(?i)\bA claims\b.*\bB claims\b',tt) and re.search(r'(?i)Reference is .*; A is',tt)))
        total=sum(len(t['verbatim'])for t in mh.values())
        markers[a]=dict(hard_constraints=total,kept=total-sum(len(t[a]['missing'])for t in mixed.values()),
           intrusion_questions=len(bad),both_lines_present_directions=template_lines,with_valid_focus=sum(mixed[k][a]['route']for k in bad))
    count=read(d/'metrics.json')['overall']['control']
    assert sum(left.values())==count['aligned'] and len(failures)==count['aligned']-count['aligned_correct']
    return dict(protocol=pin(),label='post-hoc only. No changes to frozen classification.',views=hashfile(d/'views.json'),
         when_both_claims_right=left,failures=failures,dual_front=duals,open_audit=markers)
if __name__=='__main__':
    v=audit()
    p=D/'tables'/'diagnostic.json'
    if '--record' in sys.argv:write(p,v)
    assert read(p)==v
    print(compact({k:v[k] for k in ['when_both_claims_right','dual_front','open_audit']}))
