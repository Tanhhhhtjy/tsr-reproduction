"""Seal only after independent complete receipts. No vote content echoed."""
import sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from validate import check
def join(save=True):
 check()
 cfg=read(R/'protocol.json')
 signed=(R/'logs/returns.txt').read_text().splitlines()
 assert len(signed)==len(cfg['seats'])
 replies=dict(r.split() for r in signed);assert set(cfg['seats'])==set(replies)
 ballots={};risk=set();codes={'L2':2,'L1':1,'T':0,'U':None,'R1':-1,'R2':-2}
 m=read(R/'private/map.json');info={};n=0
 for arm,seats in enumerate(cfg['teams']):
  for seat in seats:
   p=R/'review'/seat;d=read(p/'receipt.json');vs=read(p/'votes.json')
   assert d['complete'] and d['utc']>=read(R/'freeze.json')['at']
   assert d['n']==len(vs)==cfg['seats'][seat]['n'] and set(m[seat])==set(vs)
   assert d['votes']==replies[seat]==hfile(p/'votes.json')==hfile(p/'progress.json')
   assert d['packet']==cfg['seats'][seat]['sha256']
   info[seat]=dict(proof=hfile(p/'receipt.json'),**d)
   for k,(vote,why) in vs.items():
    assert 3<=len(why.strip())<=210;n+=1
    i,j,side=m[seat][k]
    if vote=='X':risk.add(i);continue
    value=codes[vote];val=-value if side and value!=None else value
    part=ballots.setdefault(i,{}).setdefault(j,{})
    assert arm not in part
    part[arm]=dict(a=val,left=side==0)
 assert n==cfg['total']
 for i in risk:ballots.pop(i,None)
 assert all(set(group)=={0,1} for item in ballots.values()for group in item.values())
 if save:
  write(R/'checks/receipts.json',dict(program=hfile(__file__),n=n,records=info,signed=hfile(R/'logs/returns.txt')))
  write(R/'checks/withdrawn.json',sorted(risk))
 return ballots
if __name__=='__main__':
 b=join()
 print('remaining',len(b),'all ballots present')
