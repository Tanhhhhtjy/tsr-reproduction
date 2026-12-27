"""Only link a specifically archived, directly judged comparator. Do not infer an unasked ballot."""
from pathlib import Path
import sys,math,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
take(A/'DIRECT_CONTROL.md','493475aa2cafd4a0c2f7b8d85a135c9d9403ee94393c7415e780a3c97ea2e000')
O=old('opportunity','rows.json');Z=old('opportunity','private/links.json')
info=old('supply','rows.json');m=old('pair-shift','inputs/mapping.json');M=load('comparison')
links=load('contrast');p=load('peers');cases=load('evidence-rows');ratio=load('contrast-rows')
look={(u['i'],u['identity']):u for u in p}
def signs(d):
    if any(w is None for w in d):return '?'
    return '+' if min(d)>0 else '-'if max(d)<0 else '?'
records=[];no=collections.Counter()
for x in cases:
    n=x['i'];i=str(n)
    if x['grade']!='N'or 'Y'not in x['contrasts']:continue
    v=O[i];t=Z[i];z=v['alternate']
    assert t['q']==m[i]['q'] and t['tags']['H']==m[i]['H']and t['tags']['R']==m[i]['R']
    assert signs(v['directions']['HR'])==x['role'] and v['votes']['H']=='NN'
    if not z:no['no_preselected_A']+=1;continue
    if z['source']!='H':no['prior_A_other_model']+=1;continue
    candidate=next(s for s in info[i]['H']if s['slot']==z['slot'])
    assert candidate['answer']==t['tags']['A']!=t['tags']['H'] and candidate['votes']=='YY' and candidate['score']==5
    key=n,t['tags']['A']
    if key not in look:no['not_unused']+=1;continue
    a=look[key];H=look[n,t['tags']['H']]
    assert a['slot']==z['slot']and a['mark']=='YY' and not a['selected']
    sg={k:signs(v['directions'][k]) for k in ['HR','BR','AR','AB']}
    for code,r in sg.items():assert v['counts'][code]['win']==int(r=='+') and v['counts'][code]['loss']==int(r=='-')
    def delta(t,k):return t['after'][k]-t['before'][k]
    changes={}
    for k in ['live','unscaled','full','body']:
        gap=ratio[i]['Y'][k]['D'];rel=delta(H,k)-delta(a,k);separated=gap-rel
        direct=delta(a,k)-ratio[i]['Y'][k]['R']
        assert abs(separated-direct-ratio[i]['Y'][k]['batch'])<1e-9
        changes[k]=dict(D=gap,S=rel,T=separated,direct=direct,A_change=delta(a,k),H_change=delta(H,k))
    records.append(dict(i=n,source=x['source'],slot=z['slot'],ballot=sg,delta=changes,R_individual=x['R'],B_individual=v['votes']['B']))
assert len(records)+sum(no.values())==M['primary']['n']
def summarize(z):
    return dict(n=len(z),wins={k:sum(x['ballot'][k]=='+'for x in z)for k in ['HR','BR','AR','AB']},
     measures={m:dict(count_positive={k:sum(x['delta'][m][k]>0 for x in z)for k in ['D','S','T','direct','A_change','H_change']},
         T_leads_Dpos=sum(y['delta'][m]['T']>y['delta'][m]['S'] and y['delta'][m]['D']>0 for y in z))for m in ['live','unscaled','full','body']})
out=dict(n=28,unavailable=no,rows=records,all=summarize(records),support=summarize([x for x in records if x['ballot']['AR']=='+']),
    transitions=collections.Counter(''.join(x['ballot'][k]for k in ['HR','BR','AR','AB'])for x in records),
    pins=files,source=scripts('explicit.py'))
make('explicit',out)
print(no,out['transitions'])
for g in ('all','support'):print(g,out[g]['wins'],out[g]['measures']['live'])

