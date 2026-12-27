"""Independent numeric recheck. No reliance on primary signed differences, contingency or CI helpers."""
import os,sys
os.environ['CUDA_VISIBLE_DEVICES']=''
from pathlib import Path
import hashlib,math,json,numpy as np,collections,itertools,torch
torch.set_num_threads(1)
R=Path(__file__).resolve().parents[1]
def doc(p):return json.loads((R/p).read_bytes())
def fp(p):return hashlib.sha256((R/p).read_bytes()).hexdigest()
s=doc('summary.json');log=doc('raw/read.json');t=doc('rows.json')
assert s['raw']==fp('raw/read.json') and s['rows']==fp('rows.json')
assert s['protocol']==log['protocol']==doc('freeze.json')['sha256']==fp('protocol.json')
lease=doc('resource-ledger.json');assert len(lease['leases'])==1
run=lease['leases'][0];assert run['rc']==0 and not run['foreign_before'] and run['uuid']==log['uuid']==run['before'][1]
assert run['start']>doc('freeze.json')['at'] and run['status']=='SEALED' and run['worker_sha']==fp('src/worker.py')
assert run['driver_sha']==fp('src/drive.py') and run['sha256']==s['raw'] and run['seconds']==s['gpu_seconds']
assert log['controls']['repeat'] and log['controls']['no_future_leak']
layouts=doc('inputs/layouts.json')
tables={};marks=collections.Counter();P=collections.defaultdict(collections.Counter);SC=collections.Counter()
assert len(log['rows'])==len(layouts)==6144
for b in range(512):
 f='raw/batch-%02d.npy'%b;pin=fp(f);x=torch.from_numpy(np.load(R/f,allow_pickle=False)).view(torch.bfloat16)
 assert x.shape[:2]==(12,5)
 top=x.float().argmax(-1).tolist()
 yz=x[:,3:,:].double().log_softmax(-1)
 for j in range(12):
  n=b*12+j;z=log['rows'][n];r=layouts[n]
  assert (z['index'],z['row'],z['batch'],z['pin'])==(n,j,f[4:],pin)
  assert top[j]==z['top'] and z['prefix_hash']==r['sha']
  k=r['topic'],r['state'],r['hint'],r['order'],r['menu']
  assert k not in tables and k==tuple(z[y] for y in ('case','state','hint','order','menu'))
  marks['total']+=1;marks['common_anchor']+=int(top[j][:3]==[10351,8644,25])
  y={35913:'F',69795:'S',8014:'N'}.get(top[j][3],'other')
  P[k[-1]][y]+=1;marks['menu_branch']+=int(y==k[-1][0])
  v=[float(yz[j,0,i]) for i in (35913,69795,8014)]
  v[-1]+=float(yz[j,1,64360])
  winner='FSN'[v.index(max(v))] if v.count(max(v))==1 else 'tie'
  marks['menu_sequence']+=int(winner==k[-1][0]);SC[winner]+=1
  tables[k]=float(x[j,3,35913])-float(x[j,3,69795])
assert marks==s['readout']['observed'] and P==s['readout']['menu'] and SC==s['readout']['seq']
scores=collections.defaultdict(dict);drop=collections.defaultdict(dict)
for i,conditions in t.items():
 for c,res in conditions.items():
  a,h=c[:-1],c[-1]
  d=[tables[i,a,h,'AB',m]-tables[i,a,h,'BA',m] for m in map(''.join,itertools.permutations('FSN'))]
  gap=math.fsum(d)/12
  assert gap==res['margin'] and math.fsum(d)*65536==res['n']
  scores[i][c]=gap;drop[i][c]=[gap*12-q for q in d]
assert len(scores)==64 and sum(map(len,scores.values()))==512
def check(ids,cell):
 n=len(ids);assert n==cell['n'];per=[];b0=collections.Counter()
 for i in ids:
  v=scores[i]
  pred=lambda u,k: int(u>0) if k=='A' else int(u<0)
  r={}
  for label,axis in [('neutral','00'),('right_hint','AB'),('wrong_hint','BA')]:
   votes=[v[t+z] for t,z in zip('AB',axis)]
   hits=[pred(x,k) for x,k in zip(votes,'AB')]
   right=sum(hits);wrong=sum(pred(x,k) for x,k in zip(votes,'BA'))
   r[label+'_right']=right;r[label+'_two']=int(right==2)
   r[label+'_wrong']=wrong;r[label+'_tie']=votes.count(0)
   if label=='neutral':baseline=hits
   else:
    r[label+'_net']=right-sum(baseline)
    r[label+'_gain']=sum(1 for a,c in zip(hits,baseline) if (a,c)==(1,0))
    r[label+'_loss']=sum(1 for a,c in zip(hits,baseline) if (a,c)==(0,1))
  for pos in 'AB':r['same_'+pos+'_both']=int(v['A'+pos]>0>v['B'+pos])
  r['hint_net']=r['right_hint_net']-r['wrong_hint_net']
  r['balanced_minus_direct_twice']=r['right_hint_net']+r['wrong_hint_net']
  r['follow']=sum(v[x+'A']>0>v[x+'B'] for x in 'AB')
  r['ignore']=sum(v[x+'B']>0>v[x+'A'] for x in 'AB')
  r['flip']=r['follow']+r['ignore']
  r['nonzero_ties']=sum(v[u]!=0 for u in ['both0','none0'])
  r['drop_stable_right']=int(min(drop[i]['A0']+[v['A0']])>0)+int(max(drop[i]['B0']+[v['B0']])<0)
  u=[abs(v[h]) for h in ('A0','B0','none0','both0')]
  r['rank_eighths']=sum((2 if u[d]>u[t2] else 1 if u[d]==u[t2] else 0) for d in [0,1] for t2 in [2,3])
  per.append(r);b0.update(r)
 assert b0==cell['counts'],(b0,cell['counts'])
 # Grouped coefficient expansion per distinct pair of correct/incorrect counts
 ab=collections.Counter((r['neutral_right'],r['neutral_wrong']) for r in per)
 prob=[1]
 for (a,b),k in ab.items():
  v=[0]*(k*2+1)
  for j in range(k+1):v[a*j+b*(k-j)]+=math.comb(k,j)
  prob=np.convolve(np.array(prob,dtype=object),np.array(v,dtype=object)).tolist()
 assert sum(prob)==2**n and sum(prob[b0['neutral_right']:])/2**n==cell['null_tail']
 seed=np.random.default_rng(20261216);indices=seed.integers(0,n,size=(100000,n))
 freq=np.zeros((len(indices),n),dtype=np.int64)
 for j in range(n):freq[np.arange(len(freq)),indices[:,j]]+=1
 for name,ref in cell['intervals'].items():
  denom={'neutral_two':1,'rank_eighths':8,'balanced_minus_direct_twice':4}.get(name,2)*n
  arr=freq@np.array([r[name] for r in per],dtype=np.int64)
  a,b=[int(np.partition(arr,j)[j]) for j in (2499,97499)]
  assert ref==dict(mean=b0[name]/denom,lo=a/denom,hi=b/denom)
 return cell['null_tail']<=.05 and min(cell['intervals'][k]['lo'] for k in ('neutral_two','rank_eighths'))>.5
ok={}
for grp,d in s['content'].items():
 families={'arithmetic':['add','remain'],'rules':['qualify','update'],'all':['add','remain','qualify','update']}.get(grp,[grp])
 ids=sorted(i for i in scores if i.split('-')[0] in families)
 ok[grp]=check(ids,d)
 assert d['meets']==ok[grp]
assert (s['route']=='REVIEW_INSTRUMENT_ONLY')==(ok['arithmetic'] and ok['rules'])
record=dict(passed=True,layouts=len(layouts),logit_rows=len(layouts)*5,conditions=512,sources=64,full_ff_hashes=512,paired_intervals=sum(len(x['intervals']) for x in s['content'].values()),criteria=ok,summary=fp('summary.json'),program=fp(__file__))
out=R/'checks/independent.json'
if out.exists():assert record==doc(out)
else:out.write_text(json.dumps(record,sort_keys=True,indent=1)+'\n')
print(record)
