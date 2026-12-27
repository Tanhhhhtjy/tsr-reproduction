import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
env();decision()
from tokenizers import Tokenizer
from trie import build
import numpy as np
tok=Tokenizer.from_file(str(M/'M0/tokenizer.json'))
def as_text(v):
 return tok.decode(v,skip_special_tokens=False)
def value(c):
 numeric=re.findall('[0-9]+',c)
 a,b=map(int,numeric);assert len(numeric)==2
 return str(a-b if 'sold' in c else a+b)
def label(x):
 if 'point chart' in x:
  cases=[(int(a),int(b),c)for a,b,c in re.findall(r'(\d+) to (\d+) means (\w+)',x)]
  probe=int(x.split('with ')[1].split()[0])
  vv=[k for a,b,k in cases if a<=probe<=b]
  assert len(vv)==1 and len(cases)==4 and [i for start,stop,c in cases for i in range(start,stop+1)]==list(range(100))
  return vv[0],sorted(k for _,_,k in cases)
 pairs=dict(re.findall(r'(\w+) uses (\w+)',x));assert len(pairs)==4
 return pairs[x.split('does ')[1].split(' ')[0]],sorted(pairs.values())
old=earlier('S','inputs/jobs.json')
assert len(old)==256
raw=read('inputs/jobs.json');keys=read('private/links.json');terms=read('inputs/terms.json')
assert set(terms['Count'])==set(map(str,range(1000)))
for type1,vals in terms.items():
 for s,t in vals.items():
  assert as_text([t])==(' ' if type1=='Color'else '')+s
oldkeys=set();physical=set();rows={};families={};tagged={}
for h,z in keys.items():
 ids=old[h]['ids']
 decoded=as_text(ids)
 assert decoded.endswith('<|assistant|>\n')
 fields=[t for t in decoded.splitlines() if t.startswith('Count:') or t.startswith('Color:')]
 assert len(fields)==2 and [t.split(':')[0]for t in fields]==z['order']
 count,col=sorted(fields,reverse=True)
 assert count.startswith('Count:') and col.startswith('Color:')
 ok,options=label(col)
 correct={'Color':ok,'Count':value(count)}
 assert correct==z['targets'] and options==z['colors']
 assert z['kind']==('band'if 'point chart' in col else 'lookup')
 assert z['calc']==('subtraction' if 'sold' in count else 'addition')
 a,b=z['order']
 oldkeys.add(h)
 stem=raw[z['first']]
 assert stem[:len(ids)]==ids
 assert as_text(stem)==decoded+a+' ='+(' 'if a=='Count' else '')
 assert len(z['seconds'])==2 and z['first'] not in physical
 physical.add(z['first']);slot=[]
 for u,k in z['seconds'].items():
  seq=raw[k];target=as_text([int(u)]).strip()
  assert seq[:len(stem)]==stem and seq[len(stem)]==int(u)
  assert as_text(seq)==decoded+f'{a} = {target}\n{b} ='+(' 'if b=='Count' else '')
  assert int(u)==terms[a][target] and k not in physical
  for nxt in z['pool'][b]:
   assert as_text(seq+[terms[b][nxt]])==decoded+f'{a} = {target}\n{b} = {nxt}'
  physical.add(k);slot.append(target)
 assert sorted(slot)==z['pool'][a] and len(z['pool'][b])==2
 families.setdefault(z['orig'],[]).append((count,col,tuple(correct[t]for t in ('Count','Color')),z))
for s,r in families.items():
 assert len(r)==4
 x={z['Count'] for z in (l['targets'] for _,_,_,l in r)}
 y={z['Color'] for z in (l['targets'] for _,_,_,l in r)}
 assert len(x)==len(y)==2 and {v for _,_,v,_ in r}==set(itertools.product(x,y))
 assert len(set((c,g)for c,g,_,_ in r))==4
 assert len(set(c for c,g,_,_ in r))==len(set(g for c,g,_,_ in r))==2
 for _,_,_,z in r:assert z['pool']==dict(Count=sorted(x),Color=sorted(y))
assert len(families)==32 and len(oldkeys)==128 and physical==set(raw) and len(physical)==384
batches=read('inputs/batches.json')
assert len(set(itertools.chain.from_iterable(batches)))==sum(map(len,batches))==384
sizes=[];n=0;mx=0
for i,jobs in enumerate(batches):
 t,p,r,end=build(jobs,raw)
 # Re-express the admissible paths using full prefix tuples.
 inv={};node={}
 for k in jobs:
  v=tuple(raw[k])
  for h in range(1,len(v)+1):inv.setdefault(v[:h],len(inv))
 assert len(inv)==len(t)
 for key,idx in inv.items():
  want={inv[key[:d]]for d in range(1,len(key)+1)}
  assert p[idx]==len(key)-1 and t[idx]==key[-1]
  assert want==set(np.nonzero(r[idx])[0])
  n+=1;mx=max(mx,len(key))
 assert end==[inv[tuple(raw[s])]for s in jobs]
 sizes.append(len(inv))
# Each model validates one different second step plus its parent row.
checks=[]
for batch in (0,4,7):
 subset=batches[batch]
 k=max((k for s,z in keys.items() for k in z['seconds'].values() if k in subset),key=lambda k:(len(raw[k]),k))
 z=next(z for z in keys.values() if k in z['seconds'].values())
 assert z['first'] in subset and raw[z['first']]==raw[k][:len(raw[z['first']])]
 checks.append(dict(batch=batch,steps=[z['first'],k]))
rec=dict(code=sha(Path(__file__)),pairs=len(keys),groups=len(families),edges=n,stack=sizes,largest=mx,
          truth='recomputed_all',checks=checks,rows=384,ordinary=sum(len(raw[t['steps'][1]])for t in checks),allowed_inputs_only=True)
print(save('checks/verified-layouts.json',rec));print({k:v for k,v in rec.items() if k not in ('code','checks')})
