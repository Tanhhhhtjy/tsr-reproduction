"""Join only layout, old approval mask and numerical traces. Seal predictions before grade lookup."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from metric import score,picks
import numpy as np
pinned_protocol()
for script,h in get('freeze.json')['script'].items():check(R/'src'/script,h)
checked=get('protocol.json')['input_pins']
for p,h in checked.items():check(P/p,h)
hread=lambda f:old('history',f)
q=hread('inputs/mapping.json');layout=hread('inputs/layouts.json');safe=hread('checks/screen.json')
b=hread('checks/binding.json');hist=hread('checks/independent.json')
assert b['passed']and b['native_preprocessing'] and hist['passed']and b['checked']==1644
assert set(layout)==set(q) and len(q)==140
for k in ('mapping','layouts'):
 p=D/'inputs'/(k+'.json');assert b['hashes'][rel(p)]==used[rel(p)]
seal=hread('checks/read-seal.json');led=hread('resource-ledger.json')
archives={}
for m in models:
 fn='raw/'+m+'.json';r=hread(fn)
 assert r['protocol']==used[rel(D/'protocol.json')] and r['arm']==m and not any(r[k]for k in ('api','new_text','training'))
 assert r['total']==449567 and r['n']==len(r['rows'])==len(q)
 assert all(r['controls'][k]for k in ('repeat','future_not_visible','position_shift_detected'))
 seals=[f for f in led['leases']if f['arm']==m and f['status']=='SEALED']
 assert len(seals)==1 and seals[0]['rc']==0 and seals[0]['sha256']==seal[m]==used[rel(D/fn)]
 archives[m]={u['id']:u for u in r['rows']}
 assert set(archives[m])==set(q)
status=Counter()
rows={};traces={};maxdiff=0
for i,doc in q.items():
 w=layout[i];parts=w['candidates'];logs=[]
 assert not doc['cut'] or doc['pre_tokens']>512
 assert len(w['prefix'])==min(512,doc['pre_tokens'])+1 and w['prefix'][0]==128000
 for m in models:
  p=asset('history','raw/'+m+'/'+i+'.npz')
  hr=archives[m][i]
  assert hr['archive']==used[rel(p)] and len(hr['answers'])==len(parts)
  with np.load(p,allow_pickle=False)as a:
   assert set(a.files)=={'witness','log'}or {'witness','log'}<=set(a.files)
   y=a['log']
   assert y.shape==(hr['scored'],4)and y.dtype==np.float32 and np.isfinite(y).all()
   assert np.all(y[:,0]<=y[:,3]) and np.all(y[:,2]<=0)
   err=float(np.max(abs(y[:,0].astype(float)-y[:,1]-y[:,2])));maxdiff=max(err,maxdiff)
   assert err<5e-5
   logs.append(y[:,2].astype(float))
 pos=0;vals={}
 for j,p in enumerate(parts):
  key=p['answer'];tok=p['suffix'];n=len(tok)
  assert tok[:5]==[27,91,78191,91,397] and tok[-3:]==[128001,198,128001] and n>8 and n==p['untrimmed']
  assert len(w['prefix'])+n<=w['cap']<=2048 and 0<p['L']<=2500 and key not in vals
  safe_flags=safe[i+'/'+key];assert not safe_flags['denied'] and not safe_flags['historical']
  for k,arm in enumerate(models):
   z=archives[arm][i]['answers'][j]
   assert z['answer']==key and z['n']==n and logs[k][pos:pos+n].sum()==z['logp']
  value,seq=score(np.array([a[pos+5:pos+n-3]for a in logs]))
  assert value['n']==n-8 and value['end']<=n-8
  vals[key]=dict(**value,more_likely=archives['M1'][i]['answers'][j]['logp']/n,L=p['L'])
  pos+=n
  status['body_tokens']+=n-8;status['flat']+=value['flat']
 assert all(pos==len(x)for x in logs)
 assert len(vals)==len(parts)
 slots=doc['slots'];keys=[t['answer']for t in slots]
 assert set(vals)==set(keys)and keys[0]==doc['selectedB'] and next(x['answer']for x in slots if x['a']=='H')==doc['selectedH']
 assert [(s['a'],s['slot'])for s in slots]==sorted((s['a'],s['slot'])for s in slots)
 assert doc['selectedH']!=doc['selectedB']
 seen={x['answer']for x in slots if x['seen_positive']}
 assert doc['selectedH'] in seen and not any(x['seen_negative']for x in slots)
 view={'full':keys,'no_D1':[x for x in keys if x not in seen],'H_only':[s['answer']for s in slots if s['a']=='H'],'B_only':[s['answer']for s in slots if s['a']=='B']}
 def pick(a):
  if not a:return None
  out=picks(a,vals);out['short']=out.pop('L');out['first']=a[0]
  return out
 rows[i]=dict(sides={k:pick(a)for k,a in view.items()},B=doc['selectedB'],H=doc['selectedH'],
             clean=not doc['early_match'],uncut=not doc['cut'],seen=sorted(seen),prompt=doc['prompt'],
             slots=slots,views=view,values=vals)
 status.update(dict(topics=1,primary=int(rows[i]['clean']),strict=int(rows[i]['clean'] and rows[i]['uncut']),alternatives=len(vals),slots=len(slots),tokens=pos,seen_unique=len(seen),empty_no_D1=int(not view['no_D1']),ties=int(sum(h['excess']==vals[rows[i]['sides']['full']['excess']]['excess'] for h in vals.values())>1)))
assert status['tokens']==449567 and status['alternatives']==len(safe)==1644 and status['slots']==1653
assert status['primary']==138 and status['strict']==127 and 'scores' not in used
for path in used:
 assert all(a not in path for a in ('/votes','/review/','/rows.json','/decisions.json','/checks/roles','/checks/recovered','/local-bound'))
a=dict(verified=True,inputs=used,protocol=get('freeze.json')['sha256'],counters=status,max_logp_reconstruction_difference=maxdiff,sha=save('checks/choices.json',rows))
record('checks/selection-seal.json',a)
print(dict(verified=True,files=len(used),**status,sha=a['sha'],maxdiff=maxdiff))

