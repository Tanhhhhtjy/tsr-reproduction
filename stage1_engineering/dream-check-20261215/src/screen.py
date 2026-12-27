"""Seal audit ballots. Only an X may influence the second generation; return no substantive judgments."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def marks(kind):
 cfg=protocol();pk=read(R/'checks'/(kind+'-pack.json'));p=R/'private'/(kind+'-maps.json')
 assert hfile(p)==pk['maps']
 links=read(p)
 posted=[z.split() for z in (R/'logs'/(kind+'-returns.txt')).read_text().splitlines() if z.strip()]
 assert len(posted)==4 and set(dict(posted))==set(pk['bindings'])
 back=collections.defaultdict(str);receipts={}
 for panel in cfg['review'][kind]:
  refs=set()
  for n in panel:
   dr=R/kind/n;raw=read(dr/'packet.json');v=read(dr/'votes.json');c=read(dr/'receipt.json')
   assert hfile(dr/'votes.json')==dict(posted)[n]==c['votes']==hfile(dr/'progress.json')
   assert hfile(dr/'packet.json')==c['packet']==pk['bindings'][n]['sha256'] and c['utc']>pk['utc'] and c['complete']
   assert len(v)==c['n']==pk['bindings'][n]['n']==len(raw)==len(links['maps'][n])==len(set(it['prompt'] for it in raw))
   for it in raw:
    k=it['id'];u=links['maps'][n][k];code,reason=v[k]
    assert u not in refs and len(code)==1 and code in ('TWVGUX' if kind=='audit' else 'YNUX') and 3<=len(reason)<=220
    refs.add(u);back[u]+=code
   receipts[n]=c
  assert refs==set(links['refs'].values())
 assert len(back)==pk['unique'] and all(len(v)==2 for v in back.values())
 write(R/'checks'/(kind+'-seals.json'),receipts)
 per={j:back[u] for j,u in links['refs'].items()}
 veto=sorted({j[:-1] for j,v in per.items() if 'X' in v})
 write(R/'checks'/(kind+'-restricted.json'),{j:u for j,u in links['refs'].items() if 'X' in per[j]})
 return veto,per
def failed(x):
 return x['finish']!='stop' or not x['text'].strip() or any(s in x['text'] for s in ('<<<','>>>','<|'))
def go():
 veto,_=marks('audit'); cfg=protocol()
 raw=read(receipt('notes'));f=read(R/'inputs/frame.json');jobs=[]
 assert hfile(receipt('notes'))==read(R/'checks/audit-pack.json')['receipts']
 for x in raw['rows']:
  i=x['id'];a=x['slot']
  if i in veto:continue
  y=cfg['answers']['template'].format(q=f[i]['q'],note='' if failed(x) else x['text'])
  assert f[i]['draft'] not in y
  jobs.append(dict(id=i,slot=a,q=y,seed=seed(i,0)))
 assert len(jobs)==2*(57-len(veto)) and jobs
 jobs.sort(key=lambda r:digest('answer|'+r['id']+'|'+r['slot']))
 out=R/'inputs/answers.json';write(out,jobs)
 grant=dict(safety_ok=True,seals=hfile(R/'checks/audit-seals.json'),jobs=hfile(out),source=hfile(receipt('notes')),excluded=veto,requests=len(jobs),script=hfile(Path(__file__)),utc=utc())
 write(R/'checks/allow.json',grant)
 print('Safety check complete. Withdrawn',len(veto),'answer jobs',len(jobs))
if __name__=='__main__':go()
