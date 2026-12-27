"""Seal margins from D1 endpoint files. No prompt or candidate texts."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
def main():
 spec=prior(D,'protocol.json')
 assert spec['beta']==.1 and spec['n']==139 and spec['models']==['M1','Mf1']
 sr=prior(D,'shifts.json');b=prior(D,'checks/token-bounds.json')
 st=prior(D,'checks/sensitivity-rows.json');vv=prior(D,'checks/visible-rows.json')
 assert len(sr)==139 and sr.keys()==b.keys()==st.keys()==vv.keys()
 ledger={};seen=set()
 for key,row in sr.items():
  assert row['q'] not in seen and row['H_hash']!=row['R_hash'];seen.add(row['q'])
  w=st[key]
  close(row['margin'],row['H']-row['R'])
  close(row['margin'],b[key]['total'])
  close(row['margin'],w['D'])
  close(b[key]['body'],w['H']['body']-w['R']['body'])
  close(b[key]['live'],vv[key]['D'])
  ledger[key]=dict(q=row['q'],h=row['H_hash'],r=row['R_hash'],source=row['source'],length=row['R_length'],early=bool(row['early']),cut=bool(row['prompt_cut']or row['answer_cut']),grade=w['R_score'],full=row['margin'],live=vv[key]['D'],body=b[key]['body'])
 a=save('inputs/endpoint.json',ledger)
 rec=dict(protocol=spec['beta'],pins=pins,sha256=a,n=len(ledger),n_questions=len(seen),early=sum(t['early']for t in ledger.values()),overlong=sum(t['length']>2500 for t in ledger.values()),any_cut=sum(t['cut']for t in ledger.values()))
 save('checks/input-bind.json',rec);print({k:v for k,v in rec.items()if k!='pins'})
if __name__=='__main__':main()
