from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from independent import prompt
from transformers import AutoTokenizer
sys.path.insert(0,str(E/'judge-open-taxonomy-20261203/pilot/src'))
from frame import Index
def main():
 tok=AutoTokenizer.from_pretrained(M/'M1',local_files_only=True,trust_remote_code=False)
 ex=read(R/'inputs/skips.json');s=read(R/'inputs/screened.json')
 index=Index();record={};chosen=[];l=[];decisions={}
 for k,m in K.items():
  no={};n=ex['reviewed'][k];v=s['eligible'][k]
  for reason,a in ex['exclusions'][k].items():
   for i in a:
    assert i not in no and 0<=i<n
    no[i]=reason
  picked=[];all_=[]
  for i,t in enumerate(v[:n]):
   assert t['kind']==k and t['priority']==digest('dream-fresh-20261216/'+t['id'])
   if i not in no and index.hit(t['q']):no[i]='within_duplicate'
   if i not in no and len(picked)<m:
    assert not any(s['flags'][t['id']].values())
    x=dict(t,sha256=digest(t['q']),seeds=[seed(t['id'],j) for j in range(7)],screened_rank=i)
    length=len(tok.encode(prompt(tok,'chat',t['q'],None)))
    assert length+1024<=4096
    l.append(length);picked.append(x);index.add(t['q'])
   all_.append([t['id'],i,no.get(i,'retained' if picked and t['id']==picked[-1]['id'] else 'outside')])
  assert len(picked)==m
  record[k]=dict(inspected=n,chosen=len(picked),last_zero_index=picked[-1]['screened_rank'],prior_rank=picked[-1]['index'],eligible=n-len(no),excluded=dict(collections.Counter(no.values())))
  chosen+=picked;decisions[k]=all_
 chosen.sort(key=lambda x:x['priority'])
 assert len({x['id'] for x in chosen})==len({x['sha256'] for x in chosen})==len(chosen)==480
 assert len({j for x in chosen for j in x['seeds']})==3360
 write(R/'inputs/questions.json',chosen)
 write(R/'inputs/sampling.json',decisions)
 write(R/'checks/selection.json',dict(rows=record,passed=True,questions=hfile(R/'inputs/questions.json'),source=hfile(Path(__file__)),sampling=hfile(R/'inputs/sampling.json'),tokens=[min(l),max(l)],paired_seeds=3360))
 print(read(R/'checks/selection.json'))
if __name__=='__main__':main()
