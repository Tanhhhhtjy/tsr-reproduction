from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
import statistics as st
pin='3d4d7375e3c1731539f7c0ee5292c774f27c04ec485ceea8cbe0726bb7739336'
def qtile(v):
 # min, empirical inverse-CDF order statistics at 5%,25%, median (usual mean),75%,95%, max
 arr=sorted(v);n=len(arr)
 return dict(n=n,mean=st.fmean(arr),med=st.median(arr),min=arr[0],max=arr[-1],**{'p'+str(k):arr[(n*k-1)//100]for k in (5,25,75,95)})
def count(v,fn):return sum(bool(fn(d))for d in v)
def panel(L):
 t={k:qtile([v[k]for v in L])for k in ['change','loss','fork_change','shared','log10_odds_min','log10_full_min','log10_factor','classes','h0','h1','r0','r1']}
 for j in 'hr':
  for i in (0,1):t[j+'7_'+str(i)]=qtile([r[j+'7'][i]for r in L])
 ot={k:qtile([r['observed'][k]for r in L])for k in ('one','split','eight','thirtytwo','all')}
 for k in ('one','split','eight','thirtytwo'):
  ot[k]['mean_GapToFull']=st.fmean(r['observed']['all']-r['observed'][k]for r in L)
  ot[k]['at_least_half']=count(L,lambda v:2*v['observed'][k]>=v['observed']['all'])
 change=Counter()
 for r in L:
  assert r['h1']!=r['h0'] and r['r1']!=r['r0']
  change['both_up'if r['h_up']and not r['r_down'] else 'both_down'if not r['h_up'] and r['r_down']else 'H_up_R_down'if r['h_up']else 'H_down_R_up']+=1
 C=dict(up=count(L,lambda v:v['change']>0),first_up=count(L,lambda v:v['fork_change']>0),first_equal=count(L,lambda v:v['fork_change']==0),
  full_up_fork_not=count(L,lambda v:v['change']>0>=v['fork_change']),
  full_up_H_opening_down=count(L,lambda v:v['change']>0 and not v['h_up']),
  first_up_H_opening_down=count(L,lambda v:v['fork_change']>0 and not v['h_up']),
  H_opening_up=count(L,lambda v:v['h_up']),R_opening_down=count(L,lambda v:v['r_down']),
  at_first=count(L,lambda v:v['shared']==0),end_at_split=count(L,lambda v:v['split_is_end']),
  odds_tiny=count(L,lambda v:v['log10_odds_min']<=-3),both_tiny=count(L,lambda v:v['log10_full_min']<=-3),
  tv_large=count(L,lambda v:v['observed']['all']>.01),
  tv_early=count(L,lambda v:v['observed']['eight']>.01),
  both_tiny_tv_large=count(L,lambda v:v['log10_full_min']<=-3 and v['observed']['all']>.01))
 B=dict()
 for y in ('R','H','split'):
  V=[u for u in L if u['vote']==y]
  if V:B[y]=dict(denom=len(V),first_up=sum(r['fork_change']>0 for r in V),full_up=sum(r['change']>0 for r in V),H_up=sum(v['h_up']for v in V),R_down=sum(v['r_down']for v in V))
 return dict(n=len(L),directions=C,at_fork=change,stat=t,observed=ot,opinions=B)
if __name__=='__main__':
 z=dct(record(R/'checks/input.json',pin))
 for k,h in z['pins'].items():record(P/k,h)
 record(R/'src/paths.py',z['program'])
 u=list(dct(record(R/'checks/paths.json',z['rows'])).values())
 out={}
 for k in ('primary','full139'):
  l=[v for v in u if v['scope']==k or k=='full139']
  out[k]={m:panel([v for v in l if m in ('all',v['source'],v['vote'],('first'if not v['shared']else 'longer'))])for m in ['all','H','R','split','M0','Mi','first','longer']}
 print(write('summary.json',dict(evidence=pin,rows=z['rows'],program=sha(Path(__file__)),n=z['n'],samples=out)))
 main=out['primary']['all'];print(main['directions']);print(main['at_fork'])
 print({k:(round(t['mean'],6),t.get('at_least_half',0))for k,t in main['observed'].items()})
