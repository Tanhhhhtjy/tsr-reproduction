"""Read only earlier numeric logp traces and slots, no votes. FP32 arithmetic via exact integers."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
pin()
meta=old('history','inputs/mapping.json')
safe=old('history','checks/binding.json');assert safe['checked']==1644 and safe['passed']and safe['native_preprocessing']
status=old('history','checks/independent.json');assert status['passed']
seal=old('stability','checks/selection-seal.json');assert seal['verified']
q=old('stability','checks/choices.json')
files={}
for arm in ('M1','Mf1'):
 z=old('history',f'raw/{arm}.json')
 assert z['arm']==arm and z['total']==449567 and not any(z[k]for k in ['api','new_text','training'])
 files[arm]={v['id']:v for v in z['rows']}
assert set(meta)==set(q)==set(files['M1'])==set(files['Mf1'])
counts=Counter();out={}
for i,g in sorted(meta.items()):
 t=q[i]
 assert g['slots']==t['slots'] and t['clean']==(not g['early_match']) and t['uncut']==(not g['cut'])
 counts['all_topics']+=1
 if not t['clean']:continue
 counts['clean']+=1
 if not t['uncut']:continue
 counts['uncut']+=1
 seen=defaultdict(set);owners=defaultdict(set)
 for v in g['slots']:
  h=v['answer'];owners[h].add(v['a'])
  if v['seen_positive']or v['seen_negative']:seen[h].add(1)
 assert set(seen)==set(t['seen'])
 rows={}
 for arm in ('M1','Mf1'):
  f=asset('history','raw/'+arm+'/'+i+'.npz')
  assert files[arm][i]['archive']==seal['inputs'][rel(f)]==used[rel(f)]
  with np.load(f,allow_pickle=False)as raw:
   x=raw['log'];assert np.isfinite(x).all()and x.dtype==np.float32 and (x[:,2]<=0).all()
   rows[arm]=list(map(float,x[:,2]))
 a,b=rows['M1'],rows['Mf1'];assert len(a)==len(b)
 scale=max(z.as_integer_ratio()[1]for z in a+b)
 diff=[int(y*scale)-int(x*scale)for x,y in zip(a,b,strict=True)]
 assert all(x==int(x*scale)/scale for x in a+b)
 docs={};pos=0
 cuts={1,8,32}|set(j['n']-8 for j in files['M1'][i]['answers'])
 for u,v in zip(files['M1'][i]['answers'],files['Mf1'][i]['answers'],strict=True):
  h=u['answer'];m=u['n'];n=m-8
  assert v['answer']==h and v['n']==m and h not in docs and h in owners and n==t['values'][h]['n']>0
  assert u['logp']==float(np.sum(a[pos:pos+m])) and v['logp']==float(np.sum(b[pos:pos+m]))
  body=diff[pos+5:pos+m-3];assert len(body)==n
  counts['scores']+=1;counts['body']+=n
  role=''.join(sorted(owners[h]))
  docs[h]=dict(n=n,chars=t['values'][h]['L'],author=role,used=h in seen,change={str(k):sum(body[:k])for k in cuts if k<=n},stop=sum(body)+diff[pos+m-3])
  counts['source_'+role]+=1
  pos+=m
 counts['dup_slots']+=len(g['slots'])-len(owners)
 assert set(docs)==set(owners) and pos==len(diff)
 counts['all_logp_per_model']+=pos
 out[i]=dict(scale=scale,answers=docs)
assert counts['uncut']==len(out)==127 and counts['clean']==138 and counts['all_topics']==140
assert not any(('supply'in p or 'vote'in p or 'roles'in p or 'graded'in p)for p in used)
datefile('checks/trace-seal.json',dict(traces=save('checks/trace.json',out),counts=counts,source=used,program=sha(Path(__file__)),verified=True))
print(dict(counts))
