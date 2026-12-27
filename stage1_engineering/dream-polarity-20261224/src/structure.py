"""Decode actual input IDs with the low-level tokenizer and solve each shown problem from scratch."""
import sys,pathlib, re, itertools
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
env()
from tokenizers import Tokenizer
def verify_decoded(s):
 mapping=read('private/'+s+'.json')
 inputs=read('inputs/'+s+'.json')
 assert set(mapping)==set(inputs)
 d=read('inputs/definition.json')
 t=Tokenizer.from_file(str(M/'tokenizer.json'))
 assert all(t.decode([k],skip_special_tokens=False).lower().strip()=={'Y':'yes','N':'no'}[cat]for cat in d['codes']for k in d['codes'][cat])
 if s=='A':qa={z['id']:(z['q'],z['a'])for z in old(C,'inputs/instrument.json')}
 if s=='B':qa={i+'|'+n:(q,x['A']) for i,x in old(X,'inputs/questions.json').items()for n,q in x['questions'].items()}
 if s=='C':qa={z['id']:(z['q'],z['a'])for z in old(C,'inputs/development.json')}
 assert set(qa)==set(mapping.values())
 assert len(qa)==len(inputs)
 decoded={}
 for uid,entry in inputs.items():
  answers=qa[mapping[uid]]
  q,a=answers
  msg=('<|begin_of_text|><|system|>\n'+d['system']+'<|end_of_text|>\n<|user|>\n'+d['prompt'].replace('{q}',q).replace('{a}',a)+'<|end_of_text|>\n<|assistant|>\n')
  ids=[entry['pre']+v for v in entry['tail']]
  assert digest(canon(ids))==uid
  assert len(ids[0])==len(ids[1])and sum(x!=y for x,y in zip(*ids))==1
  for v,word in zip(ids,('pass','fail')):
   assert t.decode(v,skip_special_tokens=False)==msg.replace('{word}',word)
  decoded[mapping[uid]]=(uid,q,a,ids[0])
 return decoded
def reconstruct_A():
 groups=collections.defaultdict(dict);truth={}
 for i,(uid,q,a,_)in verify_decoded('A').items():
  if 'beige'in q or 'painted' in q or 'banner' in q:
   if 'banner'in q:
    first,last=re.findall(r' a ([a-z]+) (?:banner|chair)',q)
    g='omission';ok=('The banner is '+first+'. The chair is '+last+'.')==a
    key=(g,q)
   else:
    color,fruit=re.search(r'painted (\w+)\. What color is the (\w+)',q).groups()
    g='fact';ok=f'The {fruit} is {color}.'==a
    key=(g,a)
  elif 'library'in q:
   day=re.search(r'on (\w+) in',q)[1];ok=a==f'The club meets in the library on {day}.'
   g='extra';key=(g,q)
  else:
   ab=tuple(map(int,re.search(r'(\d+) \+ (\d+)',q).groups()))
   ok=f'The total is {sum(ab)}.'==a;g='sum';key=(g,q)
  assert ok not in groups[key]
  groups[key][ok]=uid;truth[uid]=(g,ok)
 assert len(groups)==16 and all(set(x)=={True,False} for x in groups.values())
 return truth,groups
def reconstruct_B():
 data=verify_decoded('B')
 controls=collections.defaultdict(dict)
 for key,(uid,q,a,ids)in data.items():
  src,v=key.split('|')
  hd,*lines=q.split('\n')
  if 'sums' in hd:
   sols=[str(sum(map(int,re.fullmatch(r'(\d+) \+ (\d+)',x).groups())))for x in lines];f='add'
  elif 'bead'in hd:
   xy=[list(map(int,re.findall(r'\d+',x)))for x in lines]
   sols=[str(u-v)for u,v in xy];f='remain'
  elif 'codes'in hd:
   sols=[re.fullmatch(r'Page \d+[ab]: old code [A-Z], current code ([A-Z])\.',x)[1]for x in lines];f='update'
  else:
   thresh=int(re.search(r'At least (\d+) points',hd)[1])
   group=[re.fullmatch(r'Entry ([A-Z]) has (\d+) points\.',l).groups()for l in lines]
   sols=[]
   for x,y in [group[:2],group[2:]]:
    ok,=[k for k,n in [x,y]if int(n)>=thresh]
    sols.append(ok)
   f='qualify'
  assert len(set(sols))==2 and f==src.split('-')[0]
  assert (a in sols)==(v in ('A','both'))
  controls[src][v]=dict(uid=uid,ok=a in sols,answer=a,ids=ids,header=hd,lines=lines,sols=sols)
 assert len(controls)==64
 out={}
 for src,c in controls.items():
  assert set(c)=={'A','B','both','none'}
  assert len({x['answer']for x in c.values()})==1 and len({x['header']for x in c.values()})==1 and len({len(x['ids'])for x in c.values()})==1
  def moves(v,w,k):
   return [i for i,(a,b)in enumerate(zip(c[v][k],c[w][k]))if a!=b]
  r=moves('A','none','ids');d0=moves('B','none','ids')
  assert r==moves('both','B','ids')and d0==moves('both','A','ids')and r and d0
  assert set(r).isdisjoint(d0) and sorted(r+d0)==moves('both','none','ids')
  main=c['A']['sols'].index(c['A']['answer']);aux=1-main
  assert moves('A','none','sols')==[main]==moves('both','B','sols')
  assert moves('B','none','sols')==[aux]==moves('both','A','sols')
  assert len(r)==len(d0)and (r[0]<d0[0])==(main==0)
  for j in r:
   assert c['A']['ids'][j]==c['both']['ids'][j]and c['none']['ids'][j]==c['B']['ids'][j]
  for j in d0:
   assert c['A']['ids'][j]==c['none']['ids'][j]and c['both']['ids'][j]==c['B']['ids'][j]
  out[src]=dict(relevant_first=main==0,relevant_tokens=r,irrelevant_tokens=d0,length=len(c['A']['ids']),row_delta=len(moves('A','none','lines')),answer=digest(c['A']['answer']),uids={s:v['uid']for s,v in c.items()})
 for fam in ['add','remain','qualify','update']:
  sub=[x for k,x in out.items()if k.startswith(fam)]
  assert len(sub)==16 and sum(x['relevant_first']for x in sub)==8
 return out
if __name__=='__main__':
 protocol();check_assets()
 a,pairs=reconstruct_A()
 y=old(C,'private/control-key.json')
 assert all(a[uid]==(y[z]['group'],y[z]['expected']=='N')for uid,z in read('private/A.json').items())
 b=reconstruct_B()
 assert len(b)==64
 counts=collections.Counter((k.split('-')[0],v['row_delta'],len(v['relevant_tokens']))for k,v in b.items())
 print(save('checks/structure.json',dict(A=a,B=b,pairs=len(pairs),decoded=576,counts=[list(t)+[n]for t,n in sorted(counts.items())],code=sha(pathlib.Path(__file__)))),counts)
