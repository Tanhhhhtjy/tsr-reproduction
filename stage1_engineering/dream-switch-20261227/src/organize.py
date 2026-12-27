import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
env();decision()
assert not list((R/'raw').iterdir()) and not (R/'freeze.json').exists()
old=earlier('S','inputs/jobs.json')
groups=earlier('S','private/cross.json')
templates=earlier('S','inputs/template.json')
older=earlier('A','inputs/jobs.json')
seen=set(old)|set(older)
assert len(groups)==32 and not(set(old)&set(older))
from tokenizers import Tokenizer
enc=Tokenizer.from_file(str(M/'M1/tokenizer.json'))
def tok(s):return enc.encode(s,add_special_tokens=False).ids
def single(s):
 v=tok(s);assert len(v)==1 and enc.decode(v)==s
 return v[0]
names=['Count','Color']
common='blue green black pink brown gray gold white'.split()
classes={a:single(' '+a)for a in common}
nums={str(v):single(str(v))for v in range(1000)}
assert len(set(classes.values())|set(nums.values()))==1008
labels={'Color':classes,'Count':nums}
jobs={};link={};qcodes=[]
def parse(f):return tok('Count = 'if f=='Count'else 'Color =')
def add(seq):
 key=digest(encode(seq))
 assert key not in jobs and key not in seen
 jobs[key]=seq
 return key
for group in groups:
 order=group['order'];a,b=order
 assert sorted(order)==sorted(names)
 alpha={s:sorted(set(v[s]for v in group['candidates']))for s in names}
 assert all(len(t)==2 for t in alpha.values())
 assert set(itertools.product(alpha[a],alpha[b]))==set((v[a],v[b])for v in group['candidates'])
 assert set(itertools.product(alpha[a],alpha[b]))==set((w['truth'][a],w['truth'][b])for w in group['worlds'])
 for w in group['worlds']:
  name=w['combined'];j=old[name];ids=j['ids']
  assert j['cap']==128 and digest(encode(ids))==name
  text=templates['instruction']+'\n'+'\n'.join(templates['layout'][c]for c in order)+'\n\n'+'\n'.join(w['lines'][c]for c in order)
  raw='<|begin_of_text|><|system|>\n'+templates['system']+'<|end_of_text|>\n<|user|>\n'+text+'<|end_of_text|>\n<|assistant|>\n'
  assert enc.decode(ids,skip_special_tokens=False)==raw
  first=ids+parse(a);key=add(first)
  colors=sorted(set(w['lines']['Color'].replace(',',' ').replace('.',' ').split())&set(common))
  assert len(colors)==4
  follow={}
  for v in alpha[a]:
   after=first+[labels[a][v]]+tok('\n')+parse(b)
   for y in alpha[b]:
    asst=f'{a} = {v}\n{b} = {y}'
    assert after+[labels[b][y]]==ids+tok(asst)
    assert enc.decode(after+[labels[b][y]],skip_special_tokens=False)==raw+asst
   follow[str(labels[a][v])]=add(after)
  link[name]=dict(orig=group['source'],order=order,kind=group['rule'],calc=group['op'],colors=colors,
   pool=alpha,first=key,seconds=follow,targets=w['truth'])
  qcodes.append([key]+list(follow.values()))
assert len(jobs)==384 and len(link)==128
ks=sorted(qcodes,key=lambda z:jobs[z[0]])
batches=[list(k for j in ks[i:i+16]for k in j) for i in range(0,len(ks),16)]
assert all(len(v)==48 for v in batches)
flat=sum(map(len,jobs.values()))
save('inputs/jobs.json',jobs);save('inputs/batches.json',batches)
save('private/links.json',link);save('inputs/terms.json',labels)
print(save('checks/prepared.json',dict(records=len(jobs),old_inputs=len(seen),q=len(link),flat=flat,source=pins,code=sha(Path(__file__)))))
