from pathlib import Path
import sys,math
from fractions import Fraction as Q
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from join import opened,note
from dispatch import tally
x=opened();alloc=x['allocations'];rows=x['rows'];marks=note();v=x['positions']
ids={a:j for j,a in enumerate(alloc)};oldname={'H':'h7t0','T':'h0t7','full':'h7t7'}
base=Counter();table={a:Counter()for a in alloc};rawkeys=['hg','hw','hj','hv','tg','tw','tj','tv']
costs={n:Counter()for n in ['both_all','both_early','H_early','T_early','one','block']}
roll=Counter();waves=defaultdict(Counter)
def cost(cnt,row,pos):
 cnt.update(dict(zip(rawkeys,tally(row,pos))))
def add(cnt):
 return dict(**cnt,g=cnt['hg']+cnt['tg'],j=cnt['hj']+cnt['tj'],out_g=cnt['hw']+cnt['tw'],out_j=cnt['hv']+cnt['tv'],out=cnt['hw']+cnt['tw']+cnt['hv']+cnt['tv'])
def label(d,k):return 'blank' if k<0 else marks.get(d[k]['id'],'?')
def grp(d,left):
 return next((k+1-left for k in range(left,left+7)if d[k]['s']==5),7)
for root,row in sorted(rows.items()):
 d=row['deck'];p=row['index'];full=row['top']
 assert p[ids['h7t7']]==full and len(d)==14
 ctrl={k:label(d,p[ids[o]]) for k,o in oldname.items()}
 assert '?'not in ctrl.values()
 for b,g in ctrl.items():base[b]+=int(g=='Y')
 ht=grp(d,7);tt=grp(d,0)
 hlist=list(range(7,7+ht));tlist=list(range(tt))
 for k,slots in [('both_all',range(14)),('one',range(row['one'])),('block',range(row['block'])),('H_early',hlist),('T_early',tlist),('both_early',hlist+tlist)]:cost(costs[k],d,slots)
 for q in ('one','block'):waves[q][row[q]]+=1
 if row['one']>7:
  roll['spill']+=1;roll['extra']+=row['one']-7;roll['saved_by_H']+=full>=7;roll['saved_Y']+=int(ctrl['full']=='Y')
 roll['both_can_submit']+=ctrl['H']!='blank'and ctrl['T']!='blank'
 roll['H_has']+=ctrl['H']!='blank';roll['T_has']+=ctrl['T']!='blank'
 roll['T_accepted']+=0<=full<7
 if full>=0:roll['full_T'if full<7 else 'full_H']+=1
 for nm,k in zip(alloc,p):
  c=table[nm];cost(c,d,v[nm]);grade=label(d,k)
  assert (k<0 or k in v[nm]) and (k<0 or d[k]['id']is not None)
  c.update([grade])
  c['answer_equal']+=int(k==full and full!=-1);c['both_blank']+=int(k==full==-1)
  c['lost_to_blank']+=int(k==-1 and full!=-1);c['draft_changed']+=int(k>=0 and k!=full)
  c['t_selected']+=int(0<=k<7);c['h_selected']+=int(k>=7)
  c['full_t_omitted']+=int(0<=full<7 and full not in v[nm])
  c['full_h_omitted']+=int(full>=7 and full not in v[nm])
  assert (full>=0 and full in v[nm])==(full>=0 and k==full)
  for b,g in ctrl.items():
   c[b+'_gain']+=g!='Y'and grade=='Y';c[b+'_gain_best']+=g!='Y'and grade in ('Y','?')
   c[b+'_loss']+=g=='Y'and grade!='Y';c[b+'_loss_best']+=g=='Y'and grade not in ('Y','?')
  y=any(label(d,z)=='Y'for z in v[nm]);u=any(label(d,z)=='?'for z in v[nm]if d[z]['s']is not None)
  c['pool_lo']+=y;c['pool_hi']+=y or u
assert base==dict(H=178,T=190,full=194)
@lru_cache(None)
def twosided(g,l):
 if l>g:return twosided(l,g)
 return min(1.,2*sum(math.comb(l+g,j)for j in range(l+1))/2**(l+g))
def summarize(a,c):
 n=459
 sides={}
 for b in base:
  g1,g2,l1,l2=(c[b+'_'+k]for k in ('gain','gain_best','loss','loss_best'))
  lo,hi=g1-l1,g2-l2
  assert lo==c['Y']-base[b] and hi==lo+c['?']
  ps=[twosided(g1,l1),twosided(g2,l2)]
  # Best possible support in the positive direction is the all-yes completion.
  sides[b]=dict(gain=[g1,g2],loss=[l2,l1],delta=[lo,hi],p_at_endpoints=ps,
   p_range=[min(ps),1. if lo<=0<=hi else max(ps)],
   can_exceed_with_p05=hi>0 and ps[1]<=.05,robust_exceed_with_p05=lo>0 and ps[0]<=.05)
 assert sum(c[u]for u in ['Y','U','N','?','blank'])==n
 assert c['lost_to_blank']+c['draft_changed']==c['full_t_omitted']+c['full_h_omitted']
 assert c['answer_equal']+c['both_blank']+c['lost_to_blank']+c['draft_changed']==n
 return dict(name=a,h=sum(k>=7 for k in v[a]),t=sum(k<7 for k in v[a]),different_seeds=len({k%7 for k in v[a]}),
     answers={k:c[k]for k in ('Y','U','N','?','blank','t_selected','h_selected')},
     reproduction={k:c[k]for k in ('answer_equal','both_blank','lost_to_blank','draft_changed','full_t_omitted','full_h_omitted')},
     selected=[c['Y'],c['Y']+c['?']],potential=[c['pool_lo'],c['pool_hi']],compared=sides,cost=add(Counter({k:c[k] for k in rawkeys})))
m={name:summarize(name,c)for name,c in table.items()}
assert m['h7t7']['potential']==[334]*2 and m['h7t0']['potential']==[311]*2 and m['h0t7']['potential']==[290]*2
def flat(y):
 return {'same':y['reproduction']['answer_equal'],'changed':y['reproduction']['draft_changed'],'dropped':y['reproduction']['lost_to_blank'],
   'out':y['cost']['out'],'chosen_min':y['selected'][0],'chosen_max':y['selected'][1],'pool_min':y['potential'][0],'pool_max':y['potential'][1],
   'miss':y['answers']['?'],'selected_t':y['answers']['t_selected'],'selected_h':y['answers']['h_selected']}
def group(q):
 g=[flat(y)for y in q];d={}
 for nm in g[0]:
  v=[p[nm]for p in g]
  d[nm]=dict(range=[min(v),max(v)],uniform=str(Q(sum(v),len(q))))
 dif={}
 for b in base:
  z=[p['compared'][b]for p in q]
  dif[b]=dict(positive_p05_best=sum(u['can_exceed_with_p05']for u in z),positive_p05_worst=sum(u['robust_exceed_with_p05']for u in z),
              minimum_p_if_gain=min([u['p_at_endpoints'][1] for u in z if u['delta'][1]>0]or [1]),
              gain=[str(Q(sum(u['gain'][j]for u in z),len(z)))for j in (0,1)],loss=[str(Q(sum(u['loss'][j]for u in z),len(z)))for j in (0,1)])
 return dict(n=len(q),bounds=d,versus=dif)
r={}
for k in range(15):r['prefix_total'+str(k)]=group([row for a,row in m.items()if a[0]=='h'and row['t']+row['h']==k])
for k in range(8):r['separate_t'+str(k)]=group([row for a,row in m.items()if a[0]=='s'and row['t']==k])
for b,k in [('prefix','h'),('separate','s')]:
 for n,L in [('balanced',(3,4)),('mixed',range(1,7)),('all',range(8))]:
  q=[row for a,row in m.items()if a[0]==k and row['t']+row['h']==7 and row['t']in L]
  r[b+'_'+n]=group(q)
assert r['prefix_balanced']['n']==2 and r['separate_balanced']['n']==70
z=save('checks/grid.json',m);book={k:add(v)for k,v in costs.items()}
h=record('checks/results.json',dict(lock=sha(R/'checks/lock.json'),inputs=used,groups=r,grid=z,controls=base,stop=dict(breakdown=roll,histogram=waves,work=book)))
print('sealed',h)
for t in range(8):
 y=m['h%dt%d'%(7-t,t)]
 print('prefix T',t,y['reproduction'],y['selected'],y['potential'],y['compared']['H'])
print('disjoint',r['separate_balanced'])
print('budget',roll,waves,book)
