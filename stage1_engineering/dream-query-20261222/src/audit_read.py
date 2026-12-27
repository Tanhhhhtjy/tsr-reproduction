"""Recompute log odds, score differences, and fact-flip counts independently from immutable logits."""
from pathlib import Path
from collections import Counter, defaultdict
import json,math,hashlib,sys,os
import numpy as np
R=Path(__file__).resolve().parents[1];P=R.parents[1]
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def get(f):return json.loads((R/f).read_bytes())
def keep(f,obj):
 p=R/f;raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
 if not p.exists():
  with p.open('xb') as stream:stream.write(raw)
 assert p.read_bytes()==raw
def verify():
 assert get('checks/layout-audit.json')['verified']
 data=get('raw/read.json');pr=get('protocol.json');lock=get('freeze.json')
 assert data['protocol']==lock['sha256']==digest(R/'protocol.json')
 assert digest(R/'inputs/sequences.json')==pr['pins'][str((R/'inputs/sequences.json').relative_to(P))]
 for k,z in pr['pins'].items():assert digest(P/k)==z
 ledger=get('resource-ledger.json')
 assert abs(math.fsum(z['seconds']for z in ledger['leases'])-ledger['seconds'])<1.e-6
 good=[z for z in ledger['leases'] if z['status']=='SEALED'];assert len(good)==1
 assert all(z['status']in('SEALED','RELEASE_CONFLICT') for z in ledger['leases'])
 run=good[0];assert run['rc']==0 and run['sha256']==digest(R/'raw/read.json') and run['uuid']==data['uuid'] and not run['foreign_before']
 assert run['worker_sha']==digest(R/'src/worker.py') and run['driver_sha']==digest(R/'src/drive.py')
 jobs=get('inputs/jobs.json');j=get('inputs/sequences.json')
 seqs={};s0=None;d=0;vlog=0;d64=0;max_abs=0.;seen=0;check_finite=0
 assert [u['uid'] for u in data['rows']]==[u['uid'] for u in jobs[:data['n']]]
 for rec in data['rows']+[data['repeat']]:
  key=rec['uid'];job=j[key];name=key+('.repeat' if rec['repeat'] else '')
  path=R/'raw'/(name+'.npz')
  assert digest(path)==rec['sha256'] and rec==get('raw/'+name+'.json')
  with np.load(path,allow_pickle=False) as mem:
   md=mem['mid'];lv=mem['log']
  assert lv.shape==(len(job['targets']),rec['n'],4) and md.dtype==np.uint16 and md.shape==(128256,)
  raw=(md.astype(np.uint32)<<16).view(np.float32).astype(float)
  assert np.isfinite(raw).all() and np.isfinite(lv).all() and np.min(lv[:,:,2])<=np.max(lv[:,:,2])<=0
  logz=float(np.logaddexp.reduce(raw))
  assert lv.dtype==np.float32
  for index,b in enumerate(lv):
   target=job['targets'][index]
   assert len(b)==len(target) and target[:-1]==job['ids'][job['n0']:]
   actual=b.astype('float64');mid=len(b)//2
   assert raw[target[mid]]==actual[mid,0] and raw.max()==actual[mid,3]
   assert np.all(actual[:,0]<=actual[:,3])
   err=abs(actual[mid,1]-logz)
   err2=abs(actual[mid,2]-(raw[target[mid]]-logz))
   max_abs=max(max_abs,err,err2);assert max(err,err2)<5e-5
   dr=max(abs(actual[:,2]-actual[:,0]+actual[:,1]))
   assert dr<.00005
   d=max(d,float(dr))
   b0=math.fsum(actual[:,2])/len(b)
   assert abs(b0-rec['avg'][index])<1.e-12
   check_finite+=len(b)
   if not rec['repeat']:seqs[key,index]=actual
   seen+=1
  if s0 is None:s0=(lv.copy(),raw.copy())
  if rec['repeat']:
   assert key==data['rows'][0]['uid'] and np.array_equal(s0[0],lv) and np.array_equal(s0[1],raw)
 ctrl=get('inputs/flips.json');cd=get('checks/control.json')
 stats=defaultdict(Counter)
 def key(t):return t['uid'],t['index']
 strong=0
 for k,x in ctrl.items():
  q1=[];q2=[]
  # Relative probabilities of tokens A and B have the same denominator.
  for tag in 'AB':
   def odds(channel):
    l=seqs[key(x[tag]['A'][channel])][0];r=seqs[key(x[tag]['B'][channel])][0]
    assert l[1]==r[1] and l[3]==r[3]
    return float(l[0]-r[0])
   q1.append(odds('full')-odds('blind'))
   q2.append(odds('full'))
  for label,c in zip(['net','full'],[q1,q2]):
   w=getcache[k][label]
   assert max(abs(a-b) for a,b in zip(w,c))<2e-5
   if label=='net':assert w==cd['margins'][k]
   # A possible few-ulp tie is never converted into a strict success for the primary decision.
   strong+=sum((a>0)!=(b>0) or (a<0)!=(b<0) for a,b in zip(w,c))
   for z in ['all',k.split('-')[0],'numbers' if k.split('-')[0] in ['add','remain'] else 'rules']:
    u=stats[label,z];u['n']+=1;u['right_both']+=int(w[0]>0 and w[1]<0);u['wrong_both']+=int(w[0]<0 and w[1]>0)
    u['correct_worlds']+=int(w[0]>0)+int(w[1]<0)
    u['tie_any']+=int(0 in w)
    u['logit_right_both']+=int(c[0]>0 and c[1]<0);u['logit_wrong_both']+=int(c[0]<0 and c[1]>0)
  assert x['A']['A']['blind']==x['B']['A']['blind'] and x['A']['B']['blind']==x['B']['B']['blind']
 report=get('checks/flip-details.json')['control']
 for (channel,tag),v in stats.items():
  y=report[channel]['by'][tag]
  for field in ['n','right_both','wrong_both','correct_worlds','tie_any']:assert y[field]==v[field]
  n=v['right_both']+v['wrong_both']
  exact=math.fsum(math.comb(n,l) for l in range(v['wrong_both']+1))/2**n
  assert abs(y['p']-exact)<1.e-12
 ok=report['net']['by']['all']['p']<=.05 and all(stats['net',q]['right_both']>stats['net',q]['wrong_both']for q in ['numbers','rules'])
 assert data['control']==ok==cd['allow']
 assert len(list((R/'raw').glob('*.npz')))==data['n']+1==(1077 if ok else 133)
 out=dict(control_verified=True,control_passed=ok,repeat=True,elapsed=ledger['seconds'],verified_token_targets=check_finite,midpoint_rows=seen,
       worst_full_vocab_residual=max_abs,worst_token_binding=d,sign_diff_count_raw_vs_logp=strong,active_rows=data['n'],control_raw_logit_totals={a+'_'+b:dict(v) for (a,b),v in stats.items()})
 if ok:
  m=get('private/map.json');join=get('checks/answers.json');b=get('checks/binding.json');co=Counter()
  scores={};tot=0;delta=0;arcs={}
  for idx,z in enumerate(m):
   y=join[idx];assert y['topic']==z['i'] and y['uid']==z['k']
   if 'archive' in z['full']:
    a=z['full']['archive'];st=z['full']['start']
    if a not in arcs:
     assert digest(P/a)==b['sources'][a]
     with np.load(P/a,allow_pickle=False) as f:arcs[a]=f['log'].astype('float64')
    v=arcs[a][st:st+z['n']];co['prior']+=1
   else:
    v=seqs[key(z['full'])];co['current']+=1
   u=seqs[key(z['blind'])]
   assert len(v)==len(u)==z['n']
   val=(np.sum(v[:,2])-np.sum(u[:,2]))/len(u)
   assert abs(val-y['value'])<1.e-12 and abs(np.mean(v[:,2])-y['full'])<1.e-12
   assert abs(y['value']-y['first32']-y['rest'])<1.e-12 and abs(y['value']-y['shared']-y['other'])<1.e-12
   alt=(np.sum(v[:,0]-v[:,1])-np.sum(u[:,0]-u[:,1]))/len(u)
   delta=max(delta,abs(alt-val));tot+=len(u)
   scores[idx]=float(alt)
  assert co=={'prior':451,'current':246} and len(arcs)==71 and delta<1.e-4
  align=get('private/bridge.json')
  av=align['archive'];a=arcs[av['archive']][av['start']:av['start']+align['len'],2];b1=seqs[key(align['ref'])][:,2]
  assert abs(np.mean(abs(a-b1))-get('checks/bridge.json')['mean_absolute'])<1.e-12
  same=Counter()
  for t in get('private/rows.json'):
   if t['scored']:
    opts=[u['ref'] for u in t['items']]
    if t['case']=='cross':opts=opts[::-1]
    k=max(opts,key=lambda a:join[a]['value'])
    j=max(opts,key=scores.get)
    same['unchanged' if k==j else 'different']+=1
  out.update(reused=co['prior'],fresh=co['current'],scored_tokens_per_path=tot,log_partition_max_delta=delta,alternate_normalization=dict(same))
 keep('checks/audit-read.json',out)
 print('verified',len(seqs),'distributions',check_finite,'token targets. maximum errors',max_abs,d,'raw logit sign differences',strong)
if __name__=='__main__':
 getcache=get('checks/flip-details.json')['rows']
 verify()
