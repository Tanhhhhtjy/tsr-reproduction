"""Independent using target logits and log-partitions, without stored log-probabilities."""
from pathlib import Path
import numpy as np,json,math,hashlib,sys,os,collections
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
p=Path(__file__).resolve().parents[1]
def get(k):return json.loads((p/k).read_text())
def sumsign(x):return int(x>0)-int(x<0)
b=get('checks/length.json')
a=get('checks/length-ledger.json')
def digest(k):return hashlib.sha256((p/k).read_bytes()).hexdigest()
assert digest('checks/length-ledger.json')==b['detail_sha256']
src=get('private/map.json'); old={d['uid']:d for d in get('raw/read.json')['rows']}
def v(ix):
 y=src[ix];zz=[]
 for layer in ('full','blind'):
  x=y[layer];name='raw/'+x['uid']+'.npz'
  assert digest(name)==old[x['uid']]['sha256']
  with np.load(p/name,allow_pickle=False) as f:
   z=f['log'][x['index']].astype('float64')
  zz.append(z[:,0]-z[:,1])
 return zz[0]-zz[1],np.mean(zz[0])
tab={r['id']:r for r in a}
mx=0;counts=collections.defaultdict(collections.Counter)
for row in get('private/rows.json'):
 if row['case']!='cross' or not row['scored']:continue
 d=tab.pop(row['i'])
 z,y=row['items'];(l,ll),(r,rr)=v(z['ref']),v(y['ref'])
 assert len(l)==src[z['ref']]['n']and len(r)==src[y['ref']]['n']
 s,t=sorted([l,r],key=len);n=len(s);m=len(t);ngap=np.sum(s)/n-np.sum(t)/m
 hgap=sum(s-t[:n])/n
 eff=(m-n)/m*(np.mean(t[:n])-np.mean(t[n:])) if m>n else 0
 assert abs(hgap+eff-ngap)<1.e-12
 for name,num in [('head',hgap),('offset',eff),('net',ngap)]:
  mx=max(mx,abs(num-d[name]))
  assert abs(d[name]-num)<2e-6 and sumsign(float(num))==sumsign(d[name])
 sel0='S' if ((ll>rr)==(z['L']<y['L']))else 'L'
 sel1='S' if ((np.mean(l)>np.mean(r))==(z['L']<y['L']))else 'L'
 assert z['L']!=y['L'] and sel0+'_'+sel1==d['char_change']
 yes=[z['grade']=='Y',y['grade']=='Y']
 groups=['active']
 if sum(yes)==1:
  groups.append('oneY')
  if 'N' in (z['grade'],y['grade']):
   groups.extend(['clear','clear_Y'+('S' if yes[0]==(z['L']<y['L'])else 'L')])
 for q in groups:
  w=counts[q];w['n']+=1
  w['raw_yes']+=int(yes[int(ll<rr)]);w['net_yes']+=int(yes[int(np.mean(l)<np.mean(r))])
  if n==m:continue
  w['token_unequal']+=1;w['boost_short']+=int(eff>0);w['boost_long']+=int(eff<0)
  w['to_short']+=int(ngap>0>hgap);w['to_long']+=int(ngap<0<hgap)
  if ngap>0>hgap:w['short_side_Y']+=int(yes[int(len(l)>len(r))])
  w['sum_offset']+=float(eff)
assert not tab
for k,c in counts.items():
 sub=b[k]
 for j in ['n','token_unequal','boost_short','boost_long','to_short','to_long']:
  assert sub[j]==c[j]
 assert abs(c['sum_offset']/c['token_unequal']-sub['mean_tail_effect'])<2.e-6
 for j,x in [('raw_yes',0),('net_yes',1)]:assert c[j]==sum(n for direction,n in sub['by_approval'].items()if direction[x]=='1')
out=dict(verified=True,n=len(a),rows_sha=b['detail_sha256'],max_error=mx,aggregates={q:dict(c) for q,c in counts.items()})
stream=json.dumps(out,sort_keys=True,indent=1)+'\n'
file=p/'checks/length-audit.json'
if file.exists():assert file.read_text()==stream
else:
 with file.open('x')as f:f.write(stream)
print('verified from target logits and partitions',len(a),'max discrepancy',mx)
