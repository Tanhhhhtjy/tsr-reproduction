import sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
 protocol()
 entries=read(R/'run/unique.json');b=read(R/'checks/pack.json');mapping=read(R/'run/mapping.json')
 assert hfile(R/'run/mapping.json')==b['map_sha']
 grades={s:{} for s in entries}
 receipts={};counts={}
 for name,d in mapping.items():
  p=R/'review'/name
  rec=read(p/'receipt.json');q=read(p/'packet.json');v=read(p/'votes.json')
  assert rec['complete'] and rec['n']==len(d)==len(q)==len(v)==b['blind'][name]['n']
  assert hfile(p/'packet.json')==rec['packet']==b['blind'][name]['sha256'] and hfile(p/'votes.json')==rec['votes']
  assert set(v)==set(d)=={x['id'] for x in q}
  for row in q:
   sid=d[row['id']];grade,why=v[row['id']]
   assert entries[sid]=={k:row[k] for k in ('prompt','answer')}
   assert grade in ['Y','U','N','X'] and 3<=len(why)<=220
   assert name[0] not in grades[sid]
   grades[sid][name[0]]=grade
  counts[name]=len(d);receipts[name]=dict(receipt=hfile(p/'receipt.json'),**rec)
 flags=read(R/'run/lexical.json');jobs=[]
 for s,t in grades.items():
  assert set(t)==set('ab') and not flags[s]['denied']
  if 'X' not in t.values():
   jobs.append(dict(id=s,q=entries[s]['prompt'],answer=entries[s]['answer']))
 jobs.sort(key=lambda j:digest('M1judge|'+j['id']))
 assert all(len(j['answer'])<=2500 and j['answer'].strip() for j in jobs)
 write(R/'run/ratings.json',grades)
 write(R/'inputs/judge.json',jobs)
 write(R/'checks/safety.json',dict(complete=True,n=len(grades),reviewed=counts,receipts=receipts,send=len(jobs),withheld=len(grades)-len(jobs),flagged_in_review=sum(any(flags[s].values()) for s in grades),jobs_hash=hfile(R/'inputs/judge.json'),grades_hash=hfile(R/'run/ratings.json'),source=hfile(Path(__file__))))
 progress('READY_SELF_JUDGE',unique=len(grades),released=len(jobs),gpu_seconds=read(R/'resource-ledger.json')['seconds'])
 print('JOIN',len(grades),len(jobs))
if __name__=='__main__':main()

