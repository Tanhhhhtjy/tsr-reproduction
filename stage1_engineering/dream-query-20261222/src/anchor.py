"""Supplement. Tie breaking through the same rejected text, using old ballots only."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
assert hfile(A/'ANCHOR.md')=='2fb3b76f75f03553da272e50c1c7f40b8ee2281234f161009f3cb302d69b730d'
manifest[O]='9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3'
x=old(O,'rows.json')
assert len(x)==140
def verdict(z):
 if not z:return 'absent'
 if None in z:return 'U'
 if min(z)>0:return 'left'
 if max(z)<0:return 'right'
 if z==[0,0]:return 'tie'
 if 0 in z:return 'one_tie'
 return 'split'
def comp(b,h):
 if not b or not h:return 'absent',None,None
 br=verdict(b);hr=verdict(h)
 link={('left','left'):'both_above',('right','right'):'both_below',
       ('left','right'):'B_R_H',('right','left'):'H_R_B'}
 state=link.get((br,hr),'ambiguous')
 strict=state[0] if state in ('B_R_H','H_R_B') else None
 order=None
 if None not in b+h:
  order='B' if min(b)>max(h) else 'H' if max(b)<min(h) else None
 assert strict is None or strict==order
 return state,strict,order
def qual(s):return {'YY':'Y','NN':'N',None:None}.get(s,'U')
rows={}
for k,z in x.items():
 edges={s:z['directions'].get(s) for s in ('BH','BR','HR')}
 assert edges['BH'] and bool(edges['BR'])==bool(edges['HR'])
 state,strict,order=comp(edges['BR'],edges['HR'])
 detail=verdict(edges['BH'])
 direct={'left':'B','right':'H'}.get(detail)
 accept={p:qual(z['votes'].get(p)) for p in 'BHR'}
 rows[k]=dict(edges=edges,accept=accept,state=state,strict=strict,ordinal=order,detail=detail,direct=direct,
              delivery='B' if accept['B']=='Y' and accept['H']!='Y' else 'H' if accept['H']=='Y' and accept['B']!='Y' else None)
def count(z):
 d=list(z)
 return dict(n=len(d),direct=dict(sorted(Counter(r['detail'] for r in d).items())),
   decisive=sum(bool(r['direct'])for r in d),BH_Y=dict(sorted(Counter(r['accept']['B']+r['accept']['H'] for r in d).items())),
   one_accepted=sum(bool(r['delivery'])for r in d),
   decisive_without_accepted=sum(bool(r['direct']) and 'Y' not in (r['accept']['B'],r['accept']['H'])for r in d))
def method(d,m):
 yes=lambda r,c:r['accept'][c]=='Y'
 group=[r for r in d if r[m]]
 dirs=[r for r in d if r['direct']]
 n=[r for r in d if r['delivery']]
 both=[r for r in d if r['accept']['B']==r['accept']['H']=='N']
 f=[r for r in d if r[m]=='H']
 res=dict(total=len(d),direct=len(dirs),has_order=len(group),
    direct_agree=sum(r[m]==r['direct'] for r in dirs),
    direct_contradict=sum(bool(r[m])and r[m]!=r['direct']for r in dirs),
    direct_unknown=sum(r['direct']==None for r in group),
    direct_missed=sum(r[m] is None for r in dirs),
    one_accepted=len(n),found=sum(r[m]==r['delivery']for r in n),
    misled=sum(bool(r[m]) and r[m]!=r['delivery'] for r in n),
    one_accepted_missed=sum(not r[m] for r in n),
    both_no_ordered=sum(bool(r[m]) for r in both),both_no=len(both),
    switched=len(f),switched_direct=dict(Counter(r['direct'] or '?' for r in f)),
    original=sum(yes(r,'B')for r in d),after=sum(yes(r,r[m] or 'B')for r in d),
    rescue=sum(r['delivery']=='H'for r in f),loss=sum(r['delivery']=='B' for r in f),
    possible_rescue=sum(r['delivery']=='H'for r in n),
    possible_loss=sum(r['delivery']=='B'for r in n),
    B={} ,H={})
 for t in ('B','H'):res[t]=count(r for r in group if r[m]==t)
 assert res['direct_agree']+res['direct_contradict']+res['direct_unknown']==res['has_order']
 assert res['after']==res['original']+res['rescue']-res['loss']
 return res
z=list(rows.values());d=[r for r in z if r['state']!='absent'];assert len(d)==139
extra=[r for r in d if not r['strict'] and r['ordinal']]
def why(r):
 z=r['edges']['BR']+r['edges']['HR']
 if 0 in z:return 'uses_tie'
 return 'uses_strength'
out={'sources':pins,'decision':hfile(A/'ANCHOR.md'),'all':count(z),'complete':count(d),
     'classes':{s:count(r for r in z if r['state']==s) for s in sorted({r['state'] for r in z})},
     'strict':method(d,'strict'),'ordinal':method(d,'ordinal'),
     'extra':{s:method([r for r in extra if why(r)==s],'ordinal')for s in ('uses_tie','uses_strength')},
     'extra_classes':dict(Counter(r['state'] for r in extra)),
     'same_side_decisive':sum(bool(r['direct']) and r['state'].startswith('both_') for r in d)}
out['rows_sha256']=write('checks/anchor-rows.json',rows)
write('checks/anchor.json',out)
print(canon({s:{k:v for k,v in out[s].items() if k not in ('B','H')}for s in ['strict','ordinal']}))
