"""Locked label-free choices. One summary row per question in immutable slot order."""
import sys,math,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def rank(measure):
 m,n,f=[measure[a] for a in A]
 assert len({z['n'] for z in (m,n,f)})==1
 N=m['n'];r=n['logp']-m['logp'];t=f['logp']-n['logp']
 return dict(history=r,more_likely=n['logp']/N,hist_avg=r/N,reverse=-r,temporary=t)
def choose(c):
 given=c['slots']
 assert given[0]['answer']==c['selectedB']
 y={k:max(given,key=lambda z:z['values'][k])['answer'] for k in given[0]['values']}
 y.update(H=c['selectedH'],B=c['selectedB'])
 return y
def main():
 d=protocol();q=read(R/'inputs/mapping.json');f=read(R/'checks/read-seal.json');lease=read(R/'resource-ledger.json')['leases'];res={}
 for a in A:
  z=read(receipt(a))
  assert hfile(receipt(a))==f[a]==next(x['sha256'] for x in lease if x['arm']==a and x['status']=='SEALED')
  assert z['protocol']==hfile(R/'protocol.json') and z['n']==len(q)==len(z['rows'])
  assert all(z['controls'][k] for k in ['repeat','future_not_visible','position_shift_detected'])
  res[a]={r['id']:{t['answer']:t for t in r['answers']}for r in z['rows']}
  assert set(res[a])==set(q)
 txt=read(R/'inputs/layouts.json');out={}
 for i,c in q.items():
  v={t['answer']:t['L'] for t in txt[i]['candidates']}
  assert all(set(v)==set(res[a][i]) for a in A)
  for z in c['slots']:
   hid=z['answer'];L=v[hid]
   z.update(L=L,n=res['M1'][i][hid]['n'],values=dict(**rank({k:res[k][i][hid]for k in A}),short=-L,long=L))
  choice=choose(c);kset=[a['values']['history'] for a in c['slots']];mx=max(kset)
  out[i]=dict(**c,pick=choice,hist_ties=sum(k==mx for k in kset),hist_next_gap=mx-max(z['values']['history'] for z in c['slots'] if z['answer']!=choice['history']))
 write(R/'decisions.json',out)
 print('choices sealed',len(out),hfile(R/'decisions.json'))
if __name__=='__main__':main()
