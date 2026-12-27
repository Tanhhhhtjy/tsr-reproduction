"""Leave both edges to the rejected draft entirely out."""
from pathlib import Path
import sys,itertools,collections,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from order import R,A,sha,store,json
assert sha(A/'BOTH.md')=='c79578e57340c574a0682cf151dc300b6db2c817048a368d744665db3b494e0e'
check=json.loads((R/'checks/independent.json').read_bytes())
assert sha(R/'summary.json')==check['summary']
pack=json.loads((R/'checks/dual.json').read_bytes())
assert sha(R/'checks/dual.json')==json.loads((R/'summary.json').read_bytes())['analysis']['dual']['rows']
def bysort(s,h):
 # One utility per candidate. T is the cutoff.
 matches=[]
 for order in itertools.permutations('BHRT'):
  if any(s[t]in 'YN'and(s[t]=='Y')!=(order.index(t)<order.index('T'))for t in 'BHR'):continue
  if h!='?'and min('BH',key=order.index)!=h:continue
  matches.append(order)
 pred={}
 for a in ('HR','BR'):
  possible={min(a,key=rank.index)for rank in matches}
  pred[a]=next(iter(possible))if len(possible)==1 else '?'if possible else '!'
 return pred
def bypath(s,h):
 # With only one direct pair comparison, propagate pass up, failure down.
 hi={v for v,r in s.items()if r=='Y'};lo={v for v,r in s.items()if r=='N'}
 if h!='?':
  l='BH'.replace(h,'')
  if l in hi:hi.add(h)
  if h in lo:lo.add(l)
 if hi&lo:return {'HR':'!','BR':'!'}
 return {v+'R': ('R'if 'R'in hi and v in lo else v if 'R'in lo and v in hi else '?')for v in 'HB'}
for s in itertools.product('YNU',repeat=3):
 for h in 'BH?':
  q=dict(zip('BHR',s))
  assert bysort(q,h)==bypath(q,h)
out={};acc=collections.defaultdict(collections.Counter);cross=collections.Counter()
for i,d in pack.items():
 z=d['winners']
 ans=bysort(d['singles'],z['BH'])
 assert ans==bypath(d['singles'],z['BH'])
 out[i]=ans
 revs=[k for k in ans if z[k]=='R']
 both=len(revs)==2
 state='reverse_both'if both else 'clear_and_split' if len(revs)==1 and all(z[k]!='?'for k in ans)else 'forward_both'if all(z[k]==k[0]for k in ans)else 'one_reverse'if revs else 'other'
 for sub in ['all',state]+(['reverse']if revs else []):
  c=acc[sub];c['n']+=1;c['reverse_count']+=len(revs)
  c['recovered']+=sum(ans[k]=='R'for k in revs)
  c['source_recovered']+=any(ans[k]=='R'for k in revs)
  c['all_recovered']+=bool(revs) and all(ans[k]=='R'for k in revs)
  c['both_known_matched']+=all(ans[k]==z[k]and z[k]!='?'for k in ans)
  c['incoherent']+=ans['HR']=='!'
 for k,v in ans.items():
  cross[k+'_'+z[k]+'_'+v]+=1
a=dict(protocol=sha(A/'BOTH.md'),inputs=sha(R/'checks/dual.json'),by_source=out,source_counts=acc,by_edge=cross,script=sha(Path(__file__)),all_fixtures=81)
assert sum(cross.values())==278 and acc['all']['reverse_count']==60 and acc['reverse_both']['n']==18
print(store('checks/hide-both.json',a));print(dict(cross))
for k,t in acc.items():print(k,*(t[i]for i in ('n','reverse_count','recovered','source_recovered','all_recovered','both_known_matched','incoherent')))
