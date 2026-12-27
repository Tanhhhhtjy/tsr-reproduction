"""Independent sensitivity audit of the sealed output. No model."""
from pathlib import Path
import sys,os,json,hashlib,math,itertools
from collections import Counter,defaultdict
import numpy as np
from scipy.special import softmax
from tokenizers import Tokenizer
assert __debug__ and sys.flags.isolated and os.environ.get('CUDA_VISIBLE_DEVICES','')==''
D=Path(__file__).resolve().parents[1]
H=lambda p:hashlib.sha256((D/p).read_bytes()).hexdigest()
get=lambda p:json.loads((D/p).read_bytes())
s=get('checks/channels.json')
assert H('checks/channels.json')=='c56b0a2f8449da185ad6efac97f7abf71c72f4bf7555d38c146f7a634ea65218'
assert H('src/channels.py')==s['program'] and H('checks/channels-by-query.json')==s['rows']
uc=get('checks/channels-by-query.json')
original=get('checks/units.json')['units']
mm=D.parent/'judge-stage1-20261119/rebuild/run/models/Mf1/tokenizer.json'
assert H(mm)==get('checks/assets.json')['data']['files']['Mf1/tokenizer.json'][0]
tk=Tokenizer.from_file(str(mm))
v=tk.decode_batch([[i]for i in range(128256)],skip_special_tokens=False)
tree=get('private/links.json')
kinds=s['kinds']
zeroes=[];masks={};cond={}
top={};tables=defaultdict(Counter);shape=defaultdict(Counter)
def mk(field,colors):
 cache=tuple(sorted(colors)) if field=='Color'else ()
 if cache not in masks:
  words=set(colors)if field=='Color'else {str(c)for c in range(1000)}
  raw={(' '+w if field=='Color'else w) for w in words}
  candidates=defaultdict(list)
  out=[]
  for i,text in enumerate(v):
   name=text.strip().lower()
   if name in words:candidates[name].append(i)
   if text in raw:k=1
   elif name in words:k=3
   elif field=='Color'and name in ('black','white','pink','brown','blue','gold','gray','green'):k=4
   elif not name:k=5
   elif '['in text:k=6
   elif any(c.isalnum()for c in text):k=8
   else:k=7
   out.append(k)
  masks[cache]=(np.asarray(out,dtype='i'),candidates)
 return masks[cache]
for m,n in zip('BTO',['M1','Mf1','M0']):
 for block,ids in enumerate(get('inputs/batches.json')):
  file='raw/'+n+'-'+str(block)+'.npy'
  assert H(file)==get('raw/closed.json')['keys'][file[4:]]
  data=np.load(D/file,allow_pickle=False)
  for q,a in tree.items():
   if a['first']not in ids:continue
   first=original[q]['state'][m][0]['answer']
   two=[a['first'],a['seconds'][str(first)]]
   for field,k in zip(a['order'],two):
    u=uc[q]['labels'][m][field]
    target=a['targets'][field]
    y=data[ids.index(k)]
    probs=softmax(y.astype('d'))
    lkp,alts=mk(field,a['colors']);f=lkp.copy()
    for j in alts[target]:
     if lkp[j]==1:
      assert j==u['right'];f[j]=0
     else:f[j]=2
    counts=np.bincount(f,weights=probs,minlength=9)
    assert max(abs(counts-np.asarray(u['probs'])))<1e-12
    t=int(y.argmax());idx=int(f[t]);assert idx==u['mx']
    assert abs(float(y[u['right']])-float(y[u['wrong']])-u['loggap'])<1e-10
    word=v[t]
    if idx==2:
     opt='case' if word.lower()==v[u['right']] else 'space' if word.strip()==target else 'case_and_space'
     shape[m,field][opt]+=1
    else:opt=kinds[idx]
    top[q,m,field]=opt
 cases=[sum(uc[q]['labels'][m][k]['probs'][:2])for q in tree for k in ('Count','Color')]
 assert all(0<x<1+1e-12 for x in cases)
def polynomial(a,b):
 d=[];x=[]
 for j in range(len(a)):
  jj=[k for k in range(len(a))if k!=j]
  w=0
  for mask in itertools.product([0,1],repeat=len(jj)):
   deg=sum(mask)
   coef=math.factorial(deg)*math.factorial(len(jj)-deg)/math.factorial(len(a))
   w+=(b[j]-a[j])*coef*math.prod((a,b)[bit][axis]for bit,axis in zip(mask,jj))
  d.append(w)
 return d
trans=Counter()
for q,r in uc.items():
 parts=[]
 for m in 'BT':
  z=r['labels'][m]
  parts.append([z[k][key]for key in ('any','conditional')for k in ('Count','Color')])
 for n in ('four','two'):
  vals=parts if n=='four' else [[math.prod(r[:2]),math.prod(r[2:])]for r in parts]
  assert max(np.abs(np.asarray(polynomial(*vals))-r['parts'][n]))<2e-14
 for m in 'BTO':
  exact=all(top[q,m,k]=='true'for k in ('Count','Color'))
  assert exact==original[q]['methods'][m+m]['both_single']
 f=lambda m:original[q]['methods'][m+m]['both_single']
 trans[str(f('B'))+str(f('T'))]+=1
 if f('B')!=f('T'):
  l='gained' if f('T')else 'lost';k='B' if f('T')else 'T'
  tables[l][(original[q]['leading'],top[q,k,'Count'],top[q,k,'Color'])]+=1
for label,d in s['stats'].items():
 subset={i for i in uc if label in ('all',original[i]['op'],original[i]['rule'],original[i]['leading'])}
 assert len(subset)==d['n']
 for fkey,b in d['factors'].items():
  m,k=fkey.split('_')
  h=[uc[i]['labels'][m][k] for i in sorted(subset)]
  assert max(abs(np.mean([p['probs']for p in h],0)-[b['probs'][t]for t in kinds]))<1e-12
  assert Counter(kinds[p['mx']]for p in h)==b['top_counts']
  for what in ('any','conditional'):
   assert abs(np.mean([p[what] for p in h])-b['valid'if what=='any'else what])<1e-12
  combos=Counter()
  for i,j in itertools.combinations(sorted(subset),2):
   if original[i]['source']!=original[j]['source']:continue
   other='Color'if k=='Count'else'Count'
   if tree[i]['targets'][other]!=tree[j]['targets'][other]:continue
   gaps=[uc[q]['labels'][m][k]['loggap']for q in(i,j)]
   case='tie'if not all(gaps)else 'both' if min(gaps)>0 else 'reversed' if max(gaps)<0 else 'fixed'
   combos[case]+=1
  assert dict(combos)==b['flip']
 for k in ['two','four']:
  assert np.max(abs(np.mean([uc[i]['parts'][k]for i in subset],axis=0)-d['decomp'][k]))<1e-12
for name,y in s['mirror'].items():
 ann=[q['choice'][name] for q in original.values()]
 assert abs(sum(p['opposite']for p in ann)/sum(p['any_strict']for p in ann)-y['reverse_share'])<1e-12
 assert abs(sum(p['correct_wrong1']for p in ann)/sum(p['any_strict']for p in ann)-y['goal_share'])<1e-12
report=dict(source=H('checks/channels.json'),code=H('src/audit_channels.py'),positions=len(top),ok=True,forms={'_'.join(k):dict(w) for k,w in shape.items()},
 greedy=dict(trans),table={l:[dict(first=i,num=j,color=k,n=n)for (i,j,k),n in sorted(col.items())]for l,col in tables.items()})
d=D/'checks/audited-channels.json'
if d.exists():assert json.loads(d.read_text())==report
else:d.write_text(json.dumps(report,indent=1,sort_keys=True)+'\n')
print(report)
