"""Independent pressure calculation. Uses anonymous labels and order-statistic roots."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify import *
from itertools import combinations
def check():
 pre=load(root/'checks/sensitivity.json')
 cr,b,grades,pairs,ranks,j,stats=rebuild()
 allids=set(cr)
 base=load(P/'tsr-diag-20261109/out/ours_sample.json')
 nvals=0;sweeps=0
 for key,rows in [('all',allids),('added',{i for i in cr if cr[i]=='added'})]:
  selected=rows&(set(ranks)|j)
  n=len(rows);s=len(rows&j);m=len(selected)-s
  for name,free in [('review_rule',False),('all_uncertain_free',True)]:
   values=pre['data'][key][name]
   for axis in ('H','HB'):
    tab=Counter()
    for i in selected:
     agree=grades.get(i,{})
     pos={agree[role]for role in axis if role in agree}
     neg=agree.get('R')
     pp='+'if 'YY'in pos else '?'if not pos or (free and pos!={'NN'})else '-'
     rr='+'if neg=='NN'else'?'if neg is None or (free and neg!='YY')else '-'
     tab[pp+rr]+=1
    q=values[axis]
    assert all(tab[k]==q['cross'][k] for k in q['cross'])and sum(tab.values())==len(selected)
    assert q['max_if_only_R_changes']==q['sample']-sum(tab['-'+s0]for s0 in '-+?')
    assert q['max_if_only_exemplar_changes']==q['sample']-sum(tab[s0+'-']for s0 in '-+?')
    assert q['max_known_roles']==sum(tab[x+y]for x in '+?'for y in '+?')
    nvals+=1
   def cap(x,y):return n-x-crossing(n-s-43,m,y,400)
   for mode,value in values['both']['views'].items():
    active=selected.copy()
    if mode=='direct_topics_alone':active&=set(pairs)
    if mode=='remove_first100':active-=set(base['S100'])
    labels={} if mode=='single_no_direct'else pairs
    fails={i for i in active if expand(i,grades,labels,b,free)['joint_best']=='f'}
    x=len(fails&j);y=len(fails)-x
    assert value==dict(strict_negative=x,random_negative=y,upper=cap(x,y),known_only_upper=n-len(fails),observed_max=len(selected)-len(fails))
    if mode=='all':
     path=values['both']['first_to_half']
     for l,h in enumerate(path):
      possible=[(cap(x-c,y-l+c),c)for c in range(x+1)if c<=l<=c+y]
      assert max(possible)==(h['upper'],h['from_census'])and l==h['from_census']+h['from_random']==h['removed']
      assert (l==len(path)-1)==(2*h['upper']>=n)
      sweeps+=1
     assert len(path)-1==values['both']['least_to_half']
 return dict(verified=True,matrices=nvals,pressure_steps=sweeps,views=16,inputs=sig(root/'checks/sensitivity.json'),script=sig(Path(__file__)),verify=sig(root/'src/verify.py'))
if __name__=='__main__':
 x=check();print(x);print(write(root/'checks/independent-pressure.json',x))
