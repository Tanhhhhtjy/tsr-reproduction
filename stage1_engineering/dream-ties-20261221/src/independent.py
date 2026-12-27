"""Independent arithmetic from the full last-token rows, bypassing upstream j1.read_logits and the analysis code."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
import hashlib,math,json,os,itertools,sys
import numpy as np
R=Path(__file__).resolve().parents[1]
def h(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def raw(s):return json.loads((R/s).read_bytes())
def same(x,y):assert math.isclose(float(x),float(y),rel_tol=3e-12,abs_tol=1e-12),(x,y)
def ps(up,down):
 n=up+down;return float(Fraction(2**n-sum(math.comb(n,i) for i in range(up)),2**n))
def verify():
 assert not os.environ.get('CUDA_VISIBLE_DEVICES')
 doc=raw('protocol.json')
 assert h(R/'protocol.json')==raw('freeze.json')['sha256']
 for p,s in doc['pins'].items():assert h(R.parent.parent/p)==s
 measurements=raw('raw/read.json')
 lease=raw('resource-ledger.json')
 assert lease['leases'][-1]['status']=='SEALED'
 assert lease['leases'][-1]['sha256']==h(R/'raw/read.json')
 assert measurements['protocol']==raw('freeze.json')['sha256']
 for ticket in lease['leases']:
  assert ticket['before'][1]==ticket['uuid'] and len(ticket['uuid'])==40
  assert int(ticket['before'][3])<=16 and int(ticket['before'][4])==0 and ticket['foreign_before']==[]
 assert measurements['training']==measurements['generated']==measurements['api']==0
 score=raw('checks/stats.json')
 digits=list(range(16,21))
 items=raw('inputs/jobs.json')
 tokens=raw('inputs/ids.json')
 receipts=measurements['rows']
 assert len(receipts)==measurements['n']
 accum={};seen={};zs=[]
 rp=items[0]['id']
 assert h(R/'raw'/f'{rp}.npy')==h(R/'raw'/f'{rp}_repeat.npy')
 for ix,r in enumerate(receipts+[raw('raw/'+rp+'_repeat.json')]):
  j=items[ix] if ix<len(receipts) else items[0]
  key=j['id'];ss='_repeat' if ix==len(receipts) else ''
  assert all(r[k]==v for k,v in j.items())
  f=R/'raw'/(key+ss+'.npy')
  assert f==R.parent.parent/r['row'] and h(f)==r['sha256']
  assert r==raw('raw/'+key+ss+'.json')
  assert hashlib.sha256(str(tokens[key]).replace(' ','').encode()).hexdigest()==r['bind']
  assert len(tokens[key])==j['n']==r['position']+1 and r['repeat']==(ss!='')
  x=np.load(f,allow_pickle=False)
  assert len(x)==128256 and x.dtype==np.float32 and np.isfinite(x).all()
  vals=x.astype('d')
  assert r['digit_logits']==vals[16:21].tolist()
  weights=np.exp(vals-max(vals))
  d=weights[16:21]
  z=d.sum()/weights.sum()
  u=math.fsum((i+1)*float(d[i]) for i in range(5))/math.fsum(d)
  same(u,r['expected']);same(z,r['Z'])
  for q,b in zip(d/d.sum(),r['prob'],strict=True):same(q,b)
  if not ss:
   accum[key]=u;zs.append(float(z))
  seen[f.name]=r['sha256']
 assert len(accum)==len(receipts)
 key=raw('../dream-claim-20261221/private/control-key.json')
 sets=defaultdict(dict)
 for t in raw('private/controls.json'):
  v=key[t['key']];ok=v['source']==None
  assert (v['expected']=='N')==ok
  sets[v['group'],v['k']][ok]=t
 controls=raw('checks/controls.json')
 good=0;other=0
 for (g,n),d in sets.items():
  t=next(v for v in controls['order'] if v['case']==g+'/'+str(n))
  y=d[True];bad=d[False]
  assert (y['q']==bad['q'])==(g!='fact') and (y['a']==bad['a'])==(g=='fact')
  diff=accum[y['id']]-accum[bad['id']]
  assert int(diff>0)-int(diff<0)==t['win']
  same(diff,t['diff'])
  if diff>0:
   if g=='fact':good+=1
   else:other+=1
 same(min(zs[:32]),controls['min_Z']);same(sum(zs[:32])/32,controls['mean_Z'])
 ok=min(zs[:32])>=.5 and sum(zs[:32])>=28.8
 passes=ok and good>0 and other>0
 assert passes==controls['success']==score['scores_available'] and len(accum)==(850 if passes else 32)
 v=dict(controls=len(sets),raw_rows=len(seen),protocol=measurements['protocol'],controllers=len(lease['leases']),same_path_repeat=True,rows_equivalent=True,tech_controls=ok,fact=good,other=other,control_pass=passes)
 if not passes:
  assert score['route']==('STOP_CONTROL_CONTENT' if ok else 'STOP_CONTROL_FORMAT')
  assert len(list((R/'raw').glob('*.npy')))==33
  return v
 u={}
 for a in raw('private/ties.json'):
  u[a['root'],a['key']]=accum[a['id']]
 answers=raw('checks/vote-rows.json')
 own={t['i']:t for t in raw('checks/scored-rows.json')}
 assert set(own)=={z['i'] for z in answers}
 rows=[];pairs=defaultdict(lambda:defaultdict(list));near=defaultdict(dict)
 seen_high=0
 for t in answers:
  i=t['i'];z=own[i];keys=t['key'];n=t['k'];q=t['g'];length=t['chars'];s=[u.get((i,k)) for k in keys]
  for rc,y in zip(z['scores'],s,strict=True):
   if rc is None: assert y is None
   else:same(rc,y)
  if t['role']=='old':
   if len(set(q))>1:
    order=sorted(range(n),key=lambda a:(-s[a],a));hi=order[0]
    lo=sorted(order[1:],key=lambda a:(s[a],a))[0]
    assert z['pick']==hi and z['bottom']==lo
    seen_high+=1
   else:
    assert s==[None]*n and z['pick']==z['bottom']==None
    hi=0;lo=n-1
   tag=dict(H=q[0],J1=q[hi],shortest=q[length.index(min(length))],longest=q[length.index(max(length))])
   assert tag==z['outcome']
   pick=tag['J1'];joint=pick+q[lo] if n>1 else 'no_pair'
   assert z['same_pool']==joint
   rows.append((i,tag,t['R'],joint,t['all5']))
  if 'Y' in q and 'N' in q:
   for ii,jj in itertools.combinations(range(n),2):
    if {q[ii],q[jj]}!={'Y','N'}:continue
    a,b=(ii,jj) if q[ii]=='Y' else (jj,ii)
    d=length[a]-length[b]
    win=2 if s[a]>s[b] else 1 if s[a]==s[b] else 0
    for part,y in dict(all=True,near=abs(d)<=100,full=t['all5'],shorter=d<0,longer=d>0,same_length=d==0,omit_first=ii>0,omit_first_near=ii>0 and abs(d)<=100).items():
     if y:pairs[t['role'],part][i].append(win)
 for role in ['old','fresh']:
  for part,expected in score['comparisons'][role].items():
   tab=pairs[role,part]
   if not tab:assert expected is None;continue
   total=Fraction(0);win=loss=0
   for i,vv in tab.items():
    total+=Fraction(sum(vv),len(vv)*2)
    win+=sum(vv)>len(vv);loss+=sum(vv)<len(vv)
   assert (expected['roots'],expected['win_topics'],expected['lose_topics'])==(len(tab),win,loss)
   assert expected['exact']==str(total/len(tab))
   same(expected['exact_p'],ps(win,loss))
   if part=='near':near[role]=dict(n=len(tab),win=win,loss=loss,auc=float(total/len(tab)))
 good={}
 for tag,g in [('all',rows),('rest',[r for r in rows if not r[4]]),('all5',[r for r in rows if r[4]])]:
  c=score['article'][tag]
  assert c['n']==len(g)
  assert c['endpoints']==Counter(r[3] for r in g)
  for name in ('J1','H','shortest','longest'):
   assert c['scores'][name]['grades']==Counter(r[1][name] for r in g)
   assert c['scores'][name]['both']==sum(r[2]=='N' and r[1][name]=='Y' for r in g)
   if name=='J1':continue
   for col in ('Y','Y_or_U','Y_with_N_R'):
    def target(r,name):
     return r[1][name]!='N' if col=='Y_or_U' else r[1][name]=='Y' and (col=='Y' or r[2]=='N')
    a={r[0] for r in g if target(r,'J1')};b={r[0] for r in g if target(r,name)}
    pos=len(a-b);neg=len(b-a);ans=c['versus'][name][col]
    assert [pos,neg,pos-neg]==[ans[i] for i in ['gain','loss','net']]
    same(ans['p'],ps(pos,neg))
    if tag=='all' and col=='Y' and name!='longest':good[name]=pos>neg and ps(pos,neg)<=.05
    if tag=='all5' and name=='H' and col=='Y':good['all5_positive']=pos>neg
 good['fresh_near_positive']=near['fresh']['win']>near['fresh']['loss'] and near['fresh']['auc']>.5
 assert good==score['criteria']
 valid=20*sum(z<.5 for z in zs[32:])<=818 and sum(zs[32:])/818>=.90
 assert score['route']==('STOP_MEASUREMENT' if not valid else 'INDEPENDENT_REVIEW_ONLY' if all(good.values()) else 'NO_SELECTION_SUPPORT')
 v.update(valid=valid,agrees=True,old=len(rows),near=dict(near),eligible=seen_high,all_observed=len(u),criteria=good)
 return v
if __name__=='__main__':
 result=verify()
 result.update(checked=True,script=h(Path(__file__)),route=raw('checks/stats.json')['route'],stats=h(R/'checks/stats.json'),source=h(R/'raw/read.json'),ledger=h(R/'resource-ledger.json'))
 dest=R/'checks/independent.json'
 if not dest.exists():dest.write_text(json.dumps(result,sort_keys=True,indent=1)+'\n')
 assert raw('checks/independent.json')==result
 print('independent verification passed',json.dumps(result,sort_keys=True))
