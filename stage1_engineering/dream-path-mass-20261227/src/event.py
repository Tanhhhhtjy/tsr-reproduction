from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
import numpy as np
from statistics import fmean
def counts(seq):
 d=[1.]
 for p in seq:
  assert 0<=p<=1
  d=[(1-p)*m+p*n for m,n in zip(d+[0.],[0.]+d)]
 cum=list(itertools.accumulate(d))
 m=math.fsum(seq)
 assert abs(cum[-1]-1)<1e-12 and abs(sum(j*k for j,k in enumerate(d))-m)<1e-10
 return dict(n=len(seq),mean=m,interval=[next(i for i,v in enumerate(cum)if v>=q)for q in (.025,.975)])
def report(groups):
 out={}
 for q,a in groups.items():
  b=counts([u[0]for u in a]);nx=sum(u[1]for u in a)
  out[q]=dict(**b,count=nx,inside=b['interval'][0]<=nx<=b['interval'][1])
 return out
def main():
 S=dct(R/'checks/paths.json');U={k:d for k,d in S.items() if d['scope']=='primary'}
 assert len(U)==123 and sha(R/'checks/paths.json')=='5163cc7add18d94a602ff789b23a8cc7a8155c3b28cb501c591a31649c748b54'
 w=past('shift','inputs/layouts');events={};ns=Counter();sums={};EOT=128001
 for arm,tag in zip(('M1','Mf1'),('scratch','scratchF')):
  keys=set();events[arm]={};samples=defaultdict(list);V=past('base','raw/'+tag)
  assert V['model'].split('/')[-1]==arm
  assert files('base')[1]['raw/'+tag+'.json']==past('base','checks/locked')['outputs'][tag]
  for row in V['rows']:
   i=row['id']
   if i not in U:continue
   assert row['seed']==int(hashlib.sha256(('dream-disagreement-20261216|'+i+'|0').encode()).hexdigest()[:8],16)%2147483647
   keys.add(row['seed']);q=U[i]
   tok=row['token_ids'];ns[arm]+=len(tok)
   assert row['finish']=='stop' and row['stop']is None and tok[-1]==EOT and tok.count(EOT)==1 and len(tok)<=1024
   assert row['prompt_ids']==w[i]['prefix']+[27,91,78191,91,397]
   p,m=files('shift');k='raw/'+arm+'/'+i+'.npz'
   with np.load(record(p/k,m[k]),allow_pickle=False)as fd:a=fd['log'][:,2].astype(float)
   mark=w[i]['candidates'];paths=[entry['suffix'][5:-2]for entry in mark]
   steps=[block[5:-2]for block in np.split(a,[len(mark[0]['suffix'])])]
   event={}
   for name,n in [('one',1),('fork',q['shared']+1),('eight',8),('thirtytwo',32),('terminal',1024)]:
    states={}
    for lab,t,x in zip('HR',paths,steps):
     a0=tuple(t[:n]);val=math.exp(math.fsum(x[:n]));hit=tuple(tok[:n])==a0
     assert val==states.setdefault(a0,(val,hit))[0]
     if name=='fork':
      assert val==q[lab.lower()+str(int(arm=='Mf1'))]
      samples['fork_'+lab].append((val,hit));event['fork_'+lab]=(val,hit)
    event[name]=math.fsum(z[0] for z in states.values()),any(z[1]for z in states.values())
    samples[name].append(event[name])
   events[arm][i]=event
  assert len(keys)==len(U)==len(events[arm]);sums[arm]=report(samples)
 ch={}
 for letter in 'hr':
  a={}
  for way in ('increase','decrease'):
   I=[v for v in U.values() if (v[letter+'1']>v[letter+'0'])==(way=='increase')]
   a[way]=dict(n=len(I),single=math.fsum(r[letter+'1']-r[letter+'0'] for r in I),seven=math.fsum(r[letter+'7'][1]-r[letter+'7'][0]for r in I),
     base_single=fmean(r[letter+'0']for r in I),base_at_seven=fmean(r[letter+'7'][0]for r in I))
  ch[letter]=a
 out=dict(code=sha(Path(__file__)),spec=sha(G/'CROSSCHECK.md'),counts=sums,units=write('checks/held.json',events),inputs=pins,tokens=ns,budget=ch)
 print(write('checks/events.json',out));print(ch)
 for k,tab in sums.items():
  for ev,v in tab.items():print(k,ev,round(v['mean'],4),v['interval'],v['count'],v['inside'])
if __name__=='__main__':main()
