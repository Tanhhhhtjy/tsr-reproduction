"""Cross-check physical inference receipt, chance counts and joint tail multiplicity."""
import sys,re,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
import numpy as np
from collections import Counter
def main():
 ev=dct(R/'checks/events.json');held=dct(record(R/'checks/held.json',ev['units']));loc=files('base')
 for k,v in ev['inputs'].items():record(P/k,v)
 codepath='src/worker.py';script=record(loc[0]/codepath,loc[1][codepath]).read_text()
 assert 'SamplingParams(max_tokens=cap,top_p=1.,temperature=temperature,stop=sr.tokenizer.eos_token,seed=j[\'seed\'])'in script
 V=past('shift','inputs/layouts');lock=past('base','checks/locked')
 counts={};seeds=defaultdict(list);em=Counter()
 for model,arm in [('M1','scratch'),('Mf1','scratchF')]:
  raw=past('base','raw/'+arm);z=held[model];logfile='logs/'+str(raw['lease'])+'.log'
  if logfile not in loc[1]:
   (logfile,)=[t for t in loc[1] if re.fullmatch('logs/[0-9]+-'+arm+'.log',t)]
  log=record(loc[0]/logfile,loc[1][logfile]).read_text()
  assert raw['source']==loc[1][codepath]and raw['vllm']=='0.6.4.post1'
  assert 'dtype=torch.bfloat16' in log and ('model=\''+str(P/raw['model'])+'\'')in log
  assert lock['outputs'][arm]in log and 'DONE '+arm+' 199 'in log
  assert past('base','checks/'+arm+'-recomputed')['physical_layout']
  ls=past('base','checks/'+arm+'-layouts')
  counts[arm]={};ways=defaultdict(list)
  for r in raw['rows']:
   i=r['id']
   if i not in z:continue
   d=V[i];inps=r['prompt_ids'];tok=r['token_ids']
   assert ls[i+'|solo']['ids']==hashlib.sha256(json.dumps(inps).encode()).hexdigest()
   assert inps==d['prefix']+d['candidates'][0]['suffix'][:5]
   assert len(tok)==tok.index(128001)+1<=1024
   seeds[i].append(r['seed'])
   assert r['seed']==int(hashlib.sha256(('dream-disagreement-20261216|'+i+'|0').encode()).hexdigest()[:8],16)%2147483647
   expected=[x['suffix'][5:-2]for x in d['candidates']]
   m=1+next(j for j,(l,h)in enumerate(zip(*expected))if l!=h)
   q=files('shift');key='raw/'+model+'/'+i+'.npz'
   with np.load(record(q[0]/key,q[1][key]),allow_pickle=False)as data:
    s=data['log'].astype(float)
   prefix=np.split(s,[len(d['candidates'][0]['suffix'])])
   for name,L in [('one',1),('fork_H',m),('fork_R',m),('fork',m),('eight',8),('thirtytwo',32),('terminal',1024)]:
    ids=[0]if name=='fork_H'else [1]if name=='fork_R'else [0,1]
    eq=set();seen=0;alt=0.
    for k in ids:
     wanted=tuple(expected[k][:L])
     if wanted in eq:continue
     eq.add(wanted);seen+=int(tuple(tok[:L])==wanted)
     alt+=float(np.exp(prefix[k][5:5+len(wanted),0]-prefix[k][5:5+len(wanted),1]).prod())
    v,read=z[i][name]
    assert seen==read
    em['largest_alt_prob_diff']=max(em['largest_alt_prob_diff'],abs(v-alt))
    ways[name].append((v,seen))
   em['reconstructed']+=1
  for name,x in ways.items():
   poly=np.array([1.],dtype=np.longdouble)
   for p,_ in x:poly=np.convolve(poly,[1-p,p])
   y=sum(t[1]for t in x);c=ev['counts'][model][name]
   interval=list(map(int,np.searchsorted(poly.cumsum(),[.025,.975])))
   assert len(x)==123 and y==c['count']and interval==c['interval']and abs(float(np.dot(np.arange(124),poly))-c['mean'])<1e-11
   below=float(sum(poly[:y+1]));above=float(sum(poly[y:]))
   counts[arm][name]=dict(y=y,expected=c['mean'],lower=below,upper=above,two_tails=min(1,2*min(below,above)),inside=c['inside'])
 assert len(seeds)==123 and len({t[0]for t in seeds.values()})==123 and all(len(v)==2 and v[0]==v[1]for v in seeds.values())
 power=min(t['two_tails']for s in counts.values()for t in s.values())
 assert em['reconstructed']==246 and em['largest_alt_prob_diff']<1e-4
 print(write('checks/events-independent.json',dict(checked=True,tests=counts,bindings=pins,multiple=min(1,power*14),review=dict(em),program=sha(Path(__file__)))))
 print({k:{s:v for s,v in z.items()if not v['inside']}for k,z in counts.items()},em)
if __name__=='__main__':main()
