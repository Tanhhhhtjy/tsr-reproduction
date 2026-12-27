"""Question and same-question answer overlap across earlier local development packets. No archived labels."""
from pathlib import Path
import sys,collections,unicodedata,itertools,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def norm(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def idh(s):return digest(norm(s))
def sketch(s):
 t=norm(s).split();return set(zip(*(t[j:] for j in range(5))))
def inventory():
 prior=collections.defaultdict(dict);source={}
 for f in sorted(H.glob('**/review/*/packet.json')):
  source[str(f.relative_to(P))]=hfile(f)
  for r in read(f):
   q=idh(r.get('prompt') or r['question'])
   for k in ['left','right','answer']:
    if k in r:prior[q][idh(r[k])]=sketch(r[k])
 oldfar=read(E/'dream-signed-20261215/inputs/questions.json')
 qs={v['hash'] for v in oldfar}
 # Previous archive full answers from old run only. Exact stable matching by prompt.
 fd=P/'tsr-collab-qst137-20261108/ours/x/pipeline_data/iter1'
 import ast
 def unpack(s):return ast.literal_eval(s) if isinstance(s,str) else s
 pool=collections.defaultdict(set);meta=read(R/'checks/intake.json');sel={int(i) for i,v in meta.items() if v['panel']=='extension'}
 for side in ['rejected','chosen','future']:
  p=fd/f'1_{side}_judgement.json'
  if p.exists():
   arr=read(p);source[str(p.relative_to(P))]=hfile(p)
   for i in sel:
    row=arr[i];assert digest(row['prompt'])==meta[str(i)]['q']
    pool[str(i)].update(map(idh,unpack(row['responses'])))
   del arr
 items={}
 for i,v in read(R/'private/initial.json').items():
  if int(i) not in sel:continue
  q=v['q'];key=idh(q);sims={};hits=[];near=[];reuse=[];packet=prior.get(key,{})
  for k,t in v.items():
   if k=='q':continue
   sk=sketch(t)
   if idh(t) in packet:hits.append(k)
   if idh(t) in pool[i]:reuse.append(k)
   best=max([len(sk&w)/len(sk|w) for w in packet.values() if w and sk],default=0.)
   if best>=.8:near.append(k)
   sims[k]=best
  items[i]=dict(previous_review=bool(packet),previous_pool_intersection=reuse,previous_exact=hits,previous_near=near,Jaccard5=sims,possible_signed_question=digest(q) in qs)
 summary=dict(n=len(items),across_previous_review_questions=sum(x['previous_review'] for x in items.values()),same_question_as_signed=sum(x['possible_signed_question'] for x in items.values()),historical_overlap={k:collections.Counter(u for v in items.values() for u in v[k]) for k in ('previous_pool_intersection','previous_exact','previous_near')},n_archive_files=len(source))
 write(R/'checks/full-legacy.json',dict(program=hfile(Path(__file__)),summary=summary,bindings=source,items=items));print(summary)
if __name__=='__main__':inventory()

