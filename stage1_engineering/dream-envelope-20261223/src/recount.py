"""Second, byte-packed recount. Older slot marks and a separately reconstructed vote ledger.
Only aggregate outputs; no winning coefficients or choices are exported."""
from pathlib import Path
import sys,zlib,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
rows=inputs()
v=get('checks/bounds.json')
check(R/'checks/lock.json',v['selection_seal'])
assert get('checks/lock.json')['utc']<v['utc'] and get('checks/lock.json')['independently_confirmed']
items=old('history','rows.json');raw=old('roles','checks/recovered.json');j=old('roles','checks/linked.json')
audit=old('roles','checks/vote-audit.json')
assert audit['derived_hash']==sha(E/'dream-roles-20261222/checks/recovered.json')
keys=['Y','F','Fpossible','R','Rpossible','N','U'];baselines=['short','B','M1_body','M1_full','H']
def vals(g):
 i=g['i'];y=items[i];r=raw.get(i);lookup={t['answer']:t['mark']for t in y['slots']}
 assert not y['early_match']
 assert list(dict.fromkeys(t['answer']for t in y['slots']))==[h['answer']for h in g['items']]
 assert all(lookup[t['answer']]==t['mark']for t in y['slots'])
 a=[]
 for h in g['items']:
  id=h['answer'];z=lookup[id]
  yy=z=='YY';nn=z=='NN';u=not(yy or nn)
  if not r:a.append([yy,0,0,0,0,nn,u]);continue
  t=next(k for k,q in j[i]['ids'].items() if q==id)
  assert yy==(t in r['Y']) and nn==(t in r['N'])
  pair=t+'>R';rev='R>'+t
  f=yy and 'R'in r['N']and pair in r['wins']
  f2=f or yy and 'R'in r['N']and pair not in r['measured']
  b=nn and 'R'in r['Y']and rev in r['wins']
  b2=b or nn and 'R'in r['Y']and rev not in r['measured']
  assert not(f2 and b2)
  a.append([yy,f,f2,b,b2,nn,u])
 return a
flags=[vals(x)for x in rows]
n=len(flags)
num=np.zeros((n,14),dtype=np.uint64);hit=num.copy()
for i,g in enumerate(flags):
 for k,t in enumerate(g):
  num[i,k]=int.from_bytes(bytes(t),'little')
  hit[i,k]=int.from_bytes(bytes(int(bool(g[rows[i]['controls'][c]][0])and bool(t[0]))for c in baselines),'little')
# single-sided exact tails by addition of Pascal rows from the low end.
lim=np.full(n+1,2*n+1,dtype=int)
p=[1]
for d in range(n+1):
 for z,cumul in enumerate(itertools.accumulate(p)):
  if cumul*20<=1<<d:lim[d]=d-z
  else:break
 p=[1]+[a+b for a,b in zip(p,p[1:])]+[1]
def metrics(cnt):
 return dict(zip(keys,[int(cnt)>>(k*8)&255 for k in range(7)]))
def number(z):return int(np.count_nonzero(z))
def cells(x,col):
 # Each byte occupies its own integer radix. Number of topics <=138, no carries.
 z=np.zeros(len(x),dtype=np.uint64);h=z.copy();reach={}
 for t,i in enumerate(col):
  b=x[:,t]
  reach[i]=np.flatnonzero(np.bincount(b))
  z+=num[i,b];h+=hit[i,b]
 return [(z>>k*8&255).astype('i')for k in range(7)],[(h>>k*8&255).astype('i')for k in range(5)],reach
def possible(reach):
 return dict(zip(keys,[sum(any(flags[i][x][m]for x in ks)for i,ks in reach.items())for m in range(7)]))
def verify(ct,col,bag,record,detail):
 view=np.frombuffer(b''.join(bag),dtype='u1').reshape(-1,len(col))
 a,shared,reach=cells(view,col)
 y,f,p,r,s,nn,uu=a
 assert ((y+nn+uu)==len(col)).all()
 flag=np.zeros(len(view),dtype='i');members={};nominal={}
 for k,h in zip(baselines,shared):
  gain=y-h;loss=ct[k]['Y']-h
  passed=(gain>=lim[gain+loss])
  assert (gain>=0).all() and (loss>=0).all()
  members[k]=(gain,loss)
  nominal[k]=number(passed)
  flag+=passed
 better=(y>max(ct[c]['Y']for c in baselines))
 optimistic=(p>ct['H']['F'])&(r<=ct['H']['R'])
 conservative=(f>ct['H']['F'])&(s<=ct['H']['R'])
 def mx(what,where):
  m=what[where]
  return int(max(m))if len(m)else None
 all5=flag==len(baselines)
 assert np.all(~all5|better)
 rebuilt=dict(vectors=len(bag),seen_candidates=sum(map(len,reach.values())),per_question=possible(reach),
 joint_max={k:int(t.max())for k,t in zip(keys,a)},better_all_Y=number(better),nominal_vs=nominal,
 nominal_all=number(all5),most_nominal_checks=int(flag.max()),optimistic_F_with_Rcap=number(optimistic),
 pessimistic_F_with_Rcap=number(conservative),plus_Y_optimistic=number(better&optimistic),plus_Y_pessimistic=number(better&conservative),
 nominal_all_plus_F_optimistic=number(all5&optimistic),max_Fpossible_when_Y_and_Rcap=mx(p,better&(r<=ct['H']['R'])),
 max_F_when_Y_and_Rpossiblecap=mx(f,better&(s<=ct['H']['R'])),max_Y_when_F_and_R_optimistic=mx(y,optimistic),
 max_Y_when_F_and_R_pessimistic=mx(y,conservative))
 assert rebuilt==record,[(k,v,record.get(k))for k,v in rebuilt.items()if v!=record.get(k)]
 if not detail:return
 out={}
 # Characterize aggregate uncertainty. No identities of old, outcome-selected cells.
 for kind,mask in [('all_nominal',all5),('upper_Y',y==y.max())]:
  if not mask.any():continue
  def span(t):
   z=t[mask];return [int(z.min()),int(z.max())]
  gain,loss=members['M1_body']
  choices=view[mask];label_masks=set();cut_contrib=[];counts=Counter();trim=Counter()
  for pick in choices:
   ye=[int(flags[i][j][0]) for i,j in zip(col,pick)]
   truth=[int(flags[i][rows[i]['controls']['M1_body']][0]) for i in col]
   label_masks.add(bytes(ye))
   ga=sum(b>a for a,b in zip(truth,ye));lo=sum(b<a for a,b in zip(truth,ye))
   counts[str(ga)+'/'+str(lo)]+=1
   k1=sum(b>a for a,b,i in zip(truth,ye,col)if rows[i]['uncut']);k2=sum(b<a for a,b,i in zip(truth,ye,col)if rows[i]['uncut'])
   trim[str(k1)+'/'+str(k2)]+=1;cut_contrib.append(ga-lo-(k1-k2))
  out[kind]=dict(n=number(mask),ranges={k:span(t)for k,t in zip(keys,a)},distinct_Y_patterns=len(label_masks),
     transitions_vs_body=counts,uncut_transitions_vs_body=trim,net_from_cut_rows=[min(cut_contrib),max(cut_contrib)],
     unmeasured_F=span(p-f),extra_F_needed_vs_H=span(ct['H']['F']+1-f))
 return out
all_facts={};test=0
for label,r in v['results'].items():
 ids=[i for i,g in enumerate(rows) if label=='primary'or g['uncut']]
 assert r['topics']==len(ids) and r['paired']==sum(rows[i]['i']in raw for i in ids)
 assert r['inventory']==possible({i:range(len(flags[i]))for i in ids})
 controls={k:metrics(sum(int(num[i,rows[i]['controls'][k]])for i in ids))for k in baselines}
 assert controls==r['control']
 for cl in classes:
  all_units=set()
  for name in units:
   fn=R/'checks'/(name+'-'+cl+'.z')
   bb=zlib.decompress(fn.read_bytes())
   assert hashlib.sha256(bb).hexdigest()==get('checks/lock.json')['outputs'][name][cl]['sorted_selector_sha']
   arr=np.frombuffer(bb,dtype='u1').reshape(-1,n)
   tv=np.ascontiguousarray(arr[:,ids]).view('V'+str(len(ids))).ravel()
   bag={k.tobytes()for k in tv}
   all_units.update(bag)
   verify(controls,ids,bag,r['by'][name][cl],False)
   test+=1
  additional=verify(controls,ids,all_units,r['by']['union'][cl],cl=='any')
  test+=1;print(label,cl,len(all_units),'verified',flush=True)
  if additional:all_facts[label]=additional
assert test==24
record('checks/recount.json',dict(input=sha(R/'checks/bounds.json'),verified=True,files=used,exact_checks=test,legacy_sensitivity=all_facts))
print(all_facts)

