from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
from itertools import permutations,combinations
from collections import Counter,defaultdict
from tokenizers import Tokenizer
expected='4ec6680a3ee8563ae80cbf3c941e087b92e36092319818b34dc0a1feb6175bba'
pin(A/'CHANNELS.md',expected)
pin(R/'summary.json','cdceca1041ee57608e1ddc541ea34eace1d1f379f7816cc451e2c79569ea62a3')
pin(R/'checks/independent.json','36c1d944eb87757faf301535c458906101e802d8f9da4ac7a9781fdc38dd43f9')
doc=current()
s=read('summary.json')
pin(R/'checks/units.json',s['units'])
pin(R/'raw/closed.json',s['sealed'])
closed=read('raw/closed.json')
table=read('checks/units.json')['units']
links=read('private/links.json')
tok=M/'M1'/'tokenizer.json'
pin(tok,read('checks/assets.json')['data']['files']['M1/tokenizer.json'][0])
t=Tokenizer.from_file(str(tok))
vocab=[t.decode([i],skip_special_tokens=False) for i in range(128256)]
terms=read('inputs/terms.json')
for k,d in terms.items():
 for v,i in d.items():assert vocab[i]==(' 'if k=='Color'else '')+v
actors={'B':'M1','T':'Mf1','O':'M0'}
buckets=['true','other_in_set','same_word_true','same_word_wrong','other_palette','whitespace','bracket','punct','other']
def simple(x):
 if not x.strip():return 5
 if '['in x:return 6
 if not any(ch.isalnum() for ch in x):return 7
 return 8
basic=np.fromiter(map(simple,vocab),dtype=np.int16)
anyword=defaultdict(list)
for i,v in enumerate(vocab):
 k=v.lower().strip()
 if k in terms['Color'] or k in terms['Count']:anyword[k].append(i)
def classify(k,fields):
 arr=basic.copy()
 if k=='Color':
  for word in terms['Color']:arr[anyword[word]]=4
 for word in fields:arr[anyword[word]]=3
 arr[[terms[k][w]for w in fields]]=1
 return arr
g={}
def base_mask(k,colors):
 key=k if k=='Count' else tuple(sorted(colors))
 if key not in g:g[key]=classify(k,terms['Count']if k=='Count' else colors)
 return g[key]
def detail(a,lt,rt,k,logits):
 txt=vocab[lt].strip().lower()
 c=a.copy();c[anyword[txt]]=2;c[lt]=0
 mass=logits.astype('d');mass=np.exp(mass-mass.max());mass/=mass.sum()
 p=np.bincount(c,weights=mass,minlength=len(buckets));assert abs(p.sum()-1)<1e-12
 return dict(probs=p.tolist(),mx=int(c[logits.argmax()]),rank=int((logits>logits[lt]).sum()+1),
    loggap=float(logits[lt])-float(logits[rt]),right=lt,wrong=rt)
def decomp(x,y):
 F=[math.prod(x[:2]),math.prod(x[2:])];G=[math.prod(y[:2]),math.prod(y[2:])]
 c=[(G[j]-F[j])*(G[1-j]+F[1-j])*.5 for j in [0,1]]
 ran=[0.]*4
 for order in permutations(range(4)):
  z=x.copy()
  for j in order:
   w=math.prod(z);z[j]=y[j];ran[j]+=(math.prod(z)-w)/24
 alt=[0.]*4
 for d in range(1,5):
  for subset in combinations(range(4),d):
   piece=math.prod(y[i]-x[i] if i in subset else x[i] for i in range(4))/d
   for i in subset:alt[i]+=piece
 assert max(abs(a-b)for a,b in zip(ran,alt))<1e-12
 assert abs(sum(c)-sum(alt))<1e-12 and abs(sum(c)-math.prod(y)+math.prod(x))<1e-12
 return dict(two=c,four=ran)
rows={i:dict(labels={})for i in table}
for lab,nn in actors.items():
 for j,items in enumerate(read('inputs/batches.json')):
  name=nn+'-'+str(j)+'.npy'
  x=np.load(pin(R/'raw'/name,closed['keys'][name]),allow_pickle=False)
  for i,u in table.items():
   v=links[i];a,b=v['order']
   if v['first'] not in items:continue
   fields={};a1=v['seconds'][str(u['state'][lab][0]['answer'])]
   for l,(tag,field)in enumerate(zip([v['first'],a1],[a,b])):
    loc=u['state'][lab][l]
    m=detail(base_mask(field,v['colors']),loc['answer'],loc['foil'],field,x[items.index(tag)])
    p=m['probs'];assert abs(p[0]-loc['p'])<1e-12 and abs(p[0]+p[1]-loc['legal'])<1e-12
    m['conditional']=p[0]/(p[0]+p[1]);m['any']=p[0]+p[1]
    fields[field]=m
   rows[i]['labels'][lab]=fields
for i,d in rows.items():
 v=table[i]
 def factors(side):
  y=d['labels'][side]
  return [y[k][m]for m in ('any','conditional')for k in ('Count','Color')]
 d['parts']=decomp(factors('B'),factors('T'))
 assert abs(sum(d['parts']['two'])-v['effect']['whole'])<1e-12
def group(keys):
 d=dict(decomp={},n=len(keys),factors={})
 for name in ('two','four'):
  d['decomp'][name]=list(map(float,np.mean([rows[i]['parts'][name]for i in keys],0)))
 for m,k in itertools.product(actors,('Count','Color')):
  f=[rows[i]['labels'][m][k]for i in keys]
  ps=list(map(float,np.mean([r['probs']for r in f],0)))
  mix=defaultdict(list)
  for i,r in zip(keys,f):
   other='Count'if k=='Color'else'Color'
   mix[table[i]['source'],rows[i]['labels'][m][other]['right']].append(r)
  edges=[];counts=Counter()
  for a,b in mix.values():
   assert a['right']==b['wrong'] and a['wrong']==b['right']
   x,y=a['loggap'],b['loggap']
   edges.append((x+y)*.5)
   t='tie'if x==0 or y==0 else 'both'if x>0 and y>0 else 'reversed'if x<0 and y<0 else 'fixed'
   counts[t]+=1
  assert len(edges)*2==len(keys)
  d['factors'][m+'_'+k]=dict(probs=dict(zip(buckets,ps)),top_counts=dict(Counter(buckets[q['mx']]for q in f)),
   flip=dict(counts),n_flips=len(edges),avg_gap=math.fsum(edges)/len(edges),conditional=math.fsum(r['conditional']for r in f)/len(f),
   valid=math.fsum(r['any']for r in f)/len(f))
 return d
groups={n:group([i for i,u in table.items()if n in ('all',u['leading'],u['rule'],u['op'])])
 for n in ('all','Count','Color','band','lookup','addition','subtraction')}
z=s['stats']['all']['choice']
margins={k:dict(reverse=v['opposite'],pairs=v['any_strict'],reverse_share=v['opposite']/v['any_strict'],
 goal_share=v['correct_wrong1']/v['any_strict'],goal=v['correct_wrong1'],rejected_good=v['correct_rejected'])for k,v in z.items()}
file=save('checks/channels-by-query.json',rows)
print(save('checks/channels.json',dict(analysis='after scientific readout',protocol=expected,raw=s['sealed'],program=sha(Path(__file__)),
 summary=sha(R/'summary.json'),kinds=buckets,stats=groups,mirror=margins,rows=file)))
