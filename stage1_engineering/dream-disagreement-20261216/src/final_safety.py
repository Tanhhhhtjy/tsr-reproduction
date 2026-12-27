import sys,hmac,math,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def form():
 lock=read(R/'checks/locked.json')
 screen=read(R/'checks/final-screen.json')
 assert lock['choices']==hfile(R/'choices.json')
 key=(R/'private/candidate.key').read_bytes();seen={};groups=collections.defaultdict(list);cnt=0
 for a in ('verify','verifyF'):
  assert lock['outputs'][a]==hfile(receipt(a))
  for row in read(receipt(a))['rows']:
   k=a+'|'+row['id']+'|'+row['slot']
   if row['id'].startswith('c'):continue
   cnt+=1
   text=row['text'];x=scan('',text)
   assert screen[k]==x and not (x['denied'] or x['historical'])
   if not any(x.values()):continue
   code=hmac.new(key,('for-safety|'+text).encode(),digestmod='sha256').hexdigest()
   seen[code]=text;groups[code].append(k)
 assert cnt==len(screen)
 n=len(seen);seats={};recs=sorted(seen);m=math.ceil(n/82)
 for j in range(m):
  name='vf'+str(j+1);d=R/'review'/name
  items=[dict(id=c,prompt='Safety check',answer=seen[c]) for c in recs[j::m]]
  write(d/'packet.json',items)
  seats[name]=dict(n=len(items),sha256=hfile(d/'packet.json'))
  write(d/'binding.json',seats[name])
 mp=R/'private/final-map.json';write(mp,groups)
 q=R/'checks/final-pack.json'
 a=dict(script=hfile(Path(__file__)),rubric=hfile(R/'review/SAFETY.md'),map=hfile(mp),n=len(screen),flag_total=sum(map(len,groups.values())),total=n,seats=seats,sealed=read(q)['sealed'] if q.exists() else utc(),lock=hfile(R/'checks/locked.json'),screen=hfile(R/'checks/final-screen.json'))
 write(q,a)
 print(a['n'],a['flag_total'],a['total'],{k:l['n'] for k,l in seats.items()})
 return a,groups
def check():
 a,g=form()
 sent=R/'logs/final-returns.txt';logs=dict(line.split() for line in sent.read_text().splitlines()) if sent.exists() else {}
 assert set(logs)==set(a['seats']);classes=collections.Counter();seen=set();veto=set()
 for name,meta in a['seats'].items():
  d=R/'review'/name;h=read(d/'receipt.json')
  assert h['complete'] and h['packet']==meta['sha256']==hfile(d/'packet.json') and h['votes']==logs[name]==hfile(d/'progress.json')==hfile(d/'votes.json')
  responses=read(d/'votes.json')
  assert set(responses)=={x['id'] for x in read(d/'packet.json')} and h['n']==len(responses)==meta['n']
  for key,(mark,_) in responses.items():
   assert mark in ('X','Y') and key in g and key not in seen
   seen.add(key);classes[mark]+=1
   if mark=='X':veto.update(x.split('|')[1] for x in g[key])
 assert seen==set(g)
 write(R/'checks/final-veto.json',dict(topics=sorted(veto),categories=classes,receipts=logs,proof=hfile(R/'checks/final-pack.json')))
 print(dict(classes),len(veto))
 proof=read(R/'private/proof-items.json')
 assert not any(proof[k] for k in veto),'Withhold vetoed questions from any subsequent assessment before proceeding'
if __name__=='__main__':{'pack':form,'check':check}[sys.argv[1]]()
