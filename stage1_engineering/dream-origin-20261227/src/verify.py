"""Separate path from archived layout, FP32 columns, prior single vote recovery, direct edges."""
from pathlib import Path
from fractions import Fraction
import hashlib,collections,sys,os,json,bisect
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
import numpy as np
os.umask(0o077)
root=Path(__file__).resolve().parents[1];parent=root.parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads((root/path).read_bytes())
keys={}
def prior(folder,lock,name):
 d=parent/folder
 if folder not in keys:
  p=d/'SHA256SUMS';assert sha(p)==lock
  keys[folder]={str(Path(s[66:])):s[:64]for s in p.read_text().splitlines()}
 p=d/name;assert sha(p)==keys[folder][name]
 return read(p)if name.endswith('.json')else p
def old(name):return prior('dream-history-read-20261216','801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28',name)
def roles(name):return prior('dream-roles-20261222','d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26','checks/'+name+'.json')
def fr(x):return Fraction(x)
sum0=read('summary.json');seal=read('checks/trace-seal.json');direct=read('checks/direct.json')
contents=read('checks/topic.json');traces=read('checks/trace.json')
assert seal['traces']==sha(root/'checks/trace.json')==sum0['input_trace']and sum0['pair_records']==sha(root/'checks/topic.json')
for dd in [seal['source'],sum0['pins'],direct['pins']]:
 for filename,h in dd.items():assert sha(parent.parent/filename)==h
layout=old('inputs/layouts.json');allvotes=old('rows.json')
recovered=roles('recovered');links=roles('linked')
assert old('summary.json')['rows']==sha(parent/'dream-history-read-20261216/rows.json')
assert roles('vote-audit')['derived_hash']==sha(parent/'dream-roles-20261222/checks/recovered.json')
qual={i:x for i,x in allvotes.items()if not (x['cut']or x['early_match'])}
assert set(qual)==set(traces)and set(qual)&set(recovered)==set(direct['items'])
# Triangulate marks and interval ends without importing the scoring program.
comparisons={'Q_H':('HY','HN'),'Q_B':('BY','BN'),'S_no':('BN','HN'),'S_yes':('BY','HY'),'concord':('BY','HN'),'conflict':('BN','HY')}
amount=collections.Counter();cnt=collections.Counter()
for i,w in qual.items():
 positions=layout[i]['candidates']
 arcs=[]
 for k in ('Mf1','M1'):
  with np.load(old('raw/'+k+'/'+i+'.npz'),allow_pickle=False) as f:arcs.append(f['log'][:,2].astype('d'))
 delta=arcs[0]-arcs[1]
 slots=w['slots'];groups=collections.defaultdict(list)
 for s in slots:groups[s['answer']].append(s)
 reverse={v:k for k,v in links[i]['ids'].items()} if i in recovered else {}
 evidence={};start=0
 for v in positions:
  h=v['answer'];suffs=v['suffix'];votes=groups[h]
  assert suffs[:5]==[27,91,78191,91,397] and suffs[-3:]==[128001,198,128001]
  boundary=start+len(suffs)-3
  body=delta[start+5:boundary];prefix=np.cumsum(body)
  stop=prefix[-1]+delta[boundary]
  start=boundary+3
  source=''.join(sorted(set(r['a']for r in votes)))
  mark,=set(r['mark'] for r in votes)
  g=mark[0]if mark in ['YY','NN']else'U'
  if i in recovered:
   k=reverse[h];assert (k in recovered[i]['Y'])==(g=='Y') and (k in recovered[i]['N'])==(g=='N')
  used=any(r['seen_negative']or r['seen_positive'] for r in votes)
  entry=traces[i]['answers'][h];scale=traces[i]['scale']
  assert source==entry['author'] and len(body)==entry['n'] and entry['used']==used and entry['chars']==v['L']
  for off,z in entry['change'].items():assert abs(prefix[int(off)-1]-z/scale)<1e-10
  assert abs(stop-entry['stop']/scale)<1e-10
  evidence[h]=(source+g,used,prefix,stop,v['L'])
  amount['candidates']+=1;amount['prefix_sums']+=len(entry['change'])
 assert len(delta)==start
 for condition,a in contents.items():
  # Enumerate unordered answer pairs, reconstruct the directed comparisons.
  bins=collections.defaultdict(list)
  for h,(c,used,t,st,l)in evidence.items():
   if len(c)>2 or (used and condition!='with_D1')or (len(t)<32 and condition!='with_short'):continue
   if c[-1]=='U':continue
   bins[c].append((t,st,l))
   if condition=='t32':cnt[c]+=1
  out=a[i];val={}
  for j,(first,second)in comparisons.items():
   win=draw=loss=0
   for x,s,l in bins[first]:
    for y,r,b in bins[second]:
     if condition=='matched_length'and min(l,b)/max(l,b)<.9:continue
     if condition=='natural':u,v=s,r
     elif condition=='body':u,v=x[-1],y[-1]
     else:
      cut=min(len(x),len(y),dict(t1=1,t8=8,shorter=10**9).get(condition,32))
      u=x[cut-1];v=y[cut-1]
     if u>v:win+=1
     elif u<v:loss+=1
     else:draw+=1
   n=win+loss+draw
   amount['pair_evaluations']+=n
   assert out['counts'][j]==dict(wins=win,loss=loss,tied=draw,n=n)
   if n:val[j]=Fraction(win*2+draw,n*2)
  for col,c0,c1 in [('Q','Q_H','Q_B'),('S','S_no','S_yes')]:
   if c0 in val and c1 in val:val[col]=(val[c0]+val[c1])/2
  if 'S'in val and 'Q'in val:val['gap']=val['S']-val['Q']
  assert val=={k:fr(v) for k,v in out['values'].items()}
 if i in recovered:
  winset=recovered[i]['wins']
  side='H'if 'H>B'in winset else'B' if 'B>H'in winset else'undecided'
  assert 'B>H'in recovered[i]['measured'] and 'H>B'in recovered[i]['measured']
  u,v=[evidence[w['pick'][k]][2] for k in ['B','H']]
  sign=lambda a,b:'H' if b>a else'B' if a>b else 'equal'
  info=dict(first32=sign(u[31],v[31]) if min(len(u),len(v))>=32 else None,body=sign(u[-1],v[-1]),votes=side)
  assert direct['items'][i]==info
  amount['linked']+=1
for k,v in cnt.items():assert sum0['totals'][k]==v
for mode,table in direct['matrices'].items():
 for verdict,t in table.items():
  for pick,x in t.items():
   assert x==sum(1 for y in direct['items'].values()if y['votes']==verdict and (mode=='body_all'or y['first32']) and y['first32' if mode=='first32' else 'body']==pick)
sets={}
def ci(x):
 n=len(x)
 if n not in sets:
  repeats=np.random.Generator(np.random.PCG64(20261227)).integers(0,n,size=(20000,n))
  sets[n]=np.array([np.bincount(z,minlength=n)for z in repeats],dtype='d')
 return np.quantile(sets[n]@np.array(x,dtype='d')/n,[.025,.975])
for mode,t in contents.items():
 for subgroup,axes in sum0['breakdown'][mode].items():
  for key,value in axes.items():
   ts=[t[i]['values']for i in sorted(t,key=int)if subgroup=='available'or'gap'in t[i]['values']]
   vals=[fr(h[key])for h in ts if key in h]
   if not vals:assert value==None;continue
   assert len(vals)==value['topics']and sum(vals)/len(vals)==fr(value['exact'])
   assert max(abs(ci(vals)-value['ci95']))<1e-12
   amount['intervals']+=1
p=sum0['breakdown']['t32']['four'];flag=p['gap']['topics']>=20 and p['gap']['ci95'][0]>0 and p['S']['ci95'][0]>.5
assert flag==sum0['conditions']['source_stronger']
z=dict(verified=True,checked=amount,primary=cnt,dominant_source=flag,topics=len(qual),inputs={n:sha(root/n)for n in ['summary.json','checks/trace.json','checks/topic.json','checks/direct.json']})
h=root/'checks/independent.json';encoded=(json.dumps(z,sort_keys=True,indent=1)+'\n').encode()
if h.exists():assert encoded==h.read_bytes()
else:
 with h.open('xb')as f:f.write(encoded)
print(z)
