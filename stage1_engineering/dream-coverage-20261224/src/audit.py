"""Separate joins from the original scores, blind codebooks and position-order lists. No imports from reach."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
from functools import cache
import sys,os,json,math,hashlib
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];F=R.parent/'dream-fresh-20261216';J=R.parent/'dream-peer-20261218'
def hh(v):return hashlib.sha256(v if type(v)==bytes else v.encode()).hexdigest()
def h(f):return hh(f.read_bytes())
def j(f):return json.loads(f.read_bytes())
def emit(f,v):
 b=(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 if f.exists():assert f.read_bytes()==b
 else:
  assert not(R/'SHA256SUMS').exists()
  with f.open('xb')as fd:fd.write(b)
 return hh(b)
sources={};ms={}
for folder,sig in [(F,'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'),(J,'29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9')]:
 f=folder/'SHA256SUMS';assert h(f)==sig
 ms[folder]={str(Path(s[66:])):s[:64]for s in f.read_text().splitlines()}
def old(folder,name):
 p=folder/name;code=ms[folder][name];assert h(p)==code;sources[str(p.relative_to(R.parent))]=code
 if p.suffix=='.json':return j(p)
 acc=''
 for s in p.read_text().splitlines():
  if s.strip():
   start,c=s.split(' ',1);assert len(acc)==int(start)
   acc+=c.replace(' ','').strip()
 return acc
z=j(R/'summary.json');t=j(R/'checks/depth.json')
assert h(R/'checks/depth.json')==z['detail']and h(R/'checks/units.json')==z['raw']
for name,signature in z['origins'].items():assert h(R.parent.parent/name)==signature
topics=old(F,'run/order.json');excluded=set(old(F,'checks/ballots.json')['all_risk']);keys=sorted(set(topics)-excluded)
assert len(keys)==459 and len(excluded)==21
votes=old(F,'run/votes.json');scores={x['key']:x['score']for x in old(F,'run/scores.json') if x['root']in keys}
walk=old(F,'run/walk.json')['visited']
allowed=defaultdict(list);keyset=set(keys)
for a in old(F,'run/slots.json'):
 if a['root']not in keyset or a['excluded']!=None:continue
 assert a['end']=='stop' and a['chars']<=2500 and a['key']in scores
 allowed[a['root'],a['arm']].append((a['slot'],a['key']))
assert sum(map(len,allowed.values()))==len(scores)==5592
gr=old(J,'checks/reason-hashes.json');tr=old(J,'checks/trace-hashes.json');c1=old(J,'checks/codes.txt');c2=old(J,'checks/trace-codes.txt')
assert len(gr)==len(c1)==216 and len(c2)==len(tr)==181
head=defaultdict(dict);trace={}
for ix,xx in enumerate(gr):
 assert xx['seq']==ix and xx['code']==c1[ix]and xx['key']==topics[xx['root']]['h']['first']
 assert xx['team'] not in head[xx['root']]
 head[xx['root']][xx['team']]=c1[ix]
for ix,xx in enumerate(tr):
 k=xx['root'];assert xx['seq']==ix and xx['tag']==c2[ix] and xx['first']==topics[k]['h']['first']
 assert walk[k]['h'][xx['position']]==xx['key']and votes[xx['key']]==[xx['grade']]*2
 if xx['grade']=='Y':
  assert xx['key']==walk[k]['h'][-1] and xx['top']and k not in trace
  trace[k]=c2[ix]
hb=set();tb=set();full={};sw=set()
for u in keys:
 pools={}
 for arm in ['h','b']:
  ids=[key for i,key in sorted(allowed[u,arm])]
  cur=topics[u][arm];seen=walk[u][arm];start=cur['first'];sortkey=lambda k:hh('dream-fresh-extra/'+arm+'/'+u+'/'+k)
  assert cur['order']==(([start]+sorted([k for k in ids if k!=start],key=sortkey))if ids else [])
  assert set(cur['order'])==set(ids)and seen==cur['order'][:len(seen)]
  assert all((kk in votes)==(kk in seen)for kk in cur['order'])
  assert len(seen)==len(ids)or votes[seen[-1]]==['Y','Y']
  assert not any(votes[n]==['Y','Y']for n in seen[:-1])
  pools[arm]=[kk for kk in cur['order']if scores[kk]==5]
  assert not ids or cur['first']==pools[arm][0]
 v=pools['h'];prior=(pools['b']or v)
 if prior and votes[prior[0]]==['Y','Y']:tb.add(u)
 if not v:continue
 if votes[v[0]]==['Y','Y']:
  hb.add(u)
  if len(v)>1:sw.add(u)
  continue
 quality=[votes.get(k)for k in v];opportunity=[(idx,g)for idx,g in enumerate(quality)if g in (['Y','Y'],None)]
 if not opportunity:continue
 m,annot=opportunity[0];assert 1<=m<=6
 first='N' if quality[0]==['N','N']else'U'
 if annot==None:kind='unknown'
 elif first=='U':kind='undecided'
 else:kind=head[u][0]+head[u][1]
 assert (kind=='FF')==(u in trace)
 full[u]=dict(kind=kind,root_sha=hh(u),first=first,unknown=annot==None,note=trace.get(u),depth=m,T=int(u in tb))
assert len(hb)==178 and len(tb)==194 and len(hb&tb)==135 and len(full)==131
assert len(sw)==175 and len(sw&tb)==133 and not set(full)&hb
assert {u['root_sha']:u for u in full.values()}=={r['root_sha']:r for r in j(R/'checks/units.json')}
@cache
def probe(i,j):
 # two tails via recurrence with exact integer numerators
 n=i+j;v=1;a=1
 for k in range(1,min(i,j)+1):v=v*(n-k+1)//k;a+=v
 pr=min(Fraction(a*2,1<<n),Fraction(1))
 return dict(w=i,l=j,p=float(pr),clear=i>j and pr<=Fraction(1,20))
def vs(s,o):return probe(len(s-o),len(o-s))
def judge(s):
 a=vs(s,hb);b=vs(s,tb)
 return dict(H=a,T=b,clear=a['clear']and b['clear'])
ff={u for u,r in full.items()if r['kind']=='FF'};cor={u for u,v in trace.items()if v=='C'}
known=set(head);mi={u for u in known if 'I' in head[u].values() or 'M'in head[u].values()}
branches={k:{u for u in known if k in head[u].values()}for k in 'MIF'}
branches.update(MI=mi,nonFF=known-ff,FF=ff,C=cor,MI_C=mi|cor,nonFF_C=(known-ff)|cor,any=known)
# Generate all candidate counts by reachable (relative gain vs H and T) pairs with minimal accumulated additional reading depth.
def search(group,locked=frozenset()):
 before=hb|set(locked);a0=len(before-tb);b0=len(tb-before)
 opt={(0,0):0}
 for n in group:
  cost=full[n]['depth'];is_t=int(n in tb)
  for (items,fix),val in list(opt.items()):
   key=(items+1,fix+is_t)
   opt[key]=min(opt.get(key,100000),val+cost)
 winners=Counter();seen=Counter();mincost=None
 for (num,fix),cost in opt.items():
  seen[num]+=1
  if probe(a0+num-fix,b0-fix)['clear'] and probe(num+len(locked),0)['clear']:
   winners[num]+=1;mincost=cost if mincost==None else min(mincost,cost)
 return min(winners,default=None),min((n for n in winners if seen[n]==winners[n]),default=None),mincost,len(opt)
@cache
def lose_table(t_with,t_without):
 # replace an actually mutable H success with failure; all mixes of losses are enumerated.
 first_fail=None;last_win=-1;count=0
 for x in range(43):
  for y in range(134):
   n=x+y;count+=1
   ok=probe(t_with+t_without,n)['clear'] and probe(43+t_without-x,59-t_with+y)['clear']
   if ok:last_win=max(last_win,n)
   elif first_fail==None or n<first_fail:first_fail=n
 return last_win,first_fail-1,count
states=0;losses=0;checked=0;probes=0;additional={}
for level,extra in [('coded',set()),('plus_undecided',{u for u in full if not full[u]['unknown']}-known),('plus_unseen',set(full)-known)]:
 for category,base in branches.items():
  pool=base|extra;early=None
  for depth in range(1,7):
   group={u for u in pool if full[u]['depth']<=depth};entry=t[level][category][depth-1];checked+=1
   assert len(group)==entry['n'] and sum(full[u]['depth']for u in group)==entry['skip_total']
   assert entry['both']==judge(hb|group) and entry['n_total']==len(hb|group) and len(group&tb)==entry['t_success']and len(group-tb)==entry['t_failure']
   x,y,c,n=search(group);states+=n
   assert (x,y,c)==(entry['need_favorable'],entry['need_any'],entry['skip_min'])
   if entry['both']['clear']:
    if early==None:early=depth
    i,jj,q=lose_table(len(group&tb),len(group-tb));losses+=q
    assert (i,jj)==(entry['lose_at_most_best'],entry['lose_at_most_worst'])
   else:assert entry['lose_at_most_best']==entry['lose_at_most_worst']==None
  assert z['scenario'][level][category]==dict(entry,min_depth=early)
 for key,tgt in [('need_FF_after_all_nonFF',ff),('need_FF_beyond_C',ff-cor),('need_if_only_MI',known-mi)]:
  locked=(known|extra)-tgt
  x,y,c,n=search(tgt,locked);states+=n
  assert dict(already=len(locked),remaining=len(tgt),min_add=x,min_regardless=y)==z['residual'][level][key]
uncertain={u for u in full if full[u]['unknown']};decided=set(full)-uncertain
for name,fix,target in [('known_to_corr',mi,cor),('coded_MI_to_uncoded',mi,decided-known),('MI_and_U_to_missing',mi|decided-known,uncertain),('MI_and_U_to_corr',mi|decided-known,cor)]:
 i,j,c,n=search(target,fix);states+=n
 additional[name]=dict(initial=len(fix),available=len(target),min_added=i,regardless=j,conditional_extra_depth=c)
assert len(t)==3 and len(branches)==10 and checked==180
result=dict(ok=True,sets=checked,distinct_cost_states_over_scenarios=states,loss_combinations_over_scenarios=losses,opportunities=131,unseen=9,observed=122,reason_links=216,trace_links=181,extra=additional,checksums=sources,code=h(Path(__file__)),summary=h(R/'summary.json'))
print(emit(R/'checks/independent.json',result),checked,states,losses,additional)

