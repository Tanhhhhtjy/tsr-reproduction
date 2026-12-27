"""Only consume previously frozen selection vectors or one valid selection of their candidates."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
from tails import *
import numpy as np
V,outputs,ref=basic()
REQUIRED={'catalog_sha','selection'}
def unique(pairs):
 if len(pairs)!=len(dict(pairs)):raise ValueError('duplicate visible field')
 return dict(pairs)
def strict(b):
 o=json.loads(b,object_pairs_hook=unique)
 if type(o)!=dict or set(o)!=REQUIRED or not isinstance(o['selection'],dict):raise ValueError('wrong schema')
 cat=catalog(V)
 if o['catalog_sha']!=digest(dump(cat)):raise ValueError('catalog mismatch')
 r=o['selection']
 if set(r)!={e['id']for e in cat}:raise ValueError('missing or unexpected topic')
 chosen=[]
 for g,entry in zip(V,cat,strict=True):
  value=r[entry['id']]
  if not isinstance(value,str)or value not in entry['alternatives']:raise ValueError('outside or cross-topic candidate')
  chosen.append([p['answer']for p in g['items']].index(value))
 return np.array(chosen,dtype='u1')
def inputs():
 archived=old(B,'checks/linked')
 singles=old('dream-supply-20261216','rows')
 evidence=np.zeros((138,14,15),dtype=np.uint8)
 valid=np.zeros((138,14),dtype=bool)
 for i,g in enumerate(V):
  k=g['i'];rg=archived.get(k)
  labelled={}
  for z in 'BH':
   for rec in singles[k][z]:
    if rec['reason']=='eligible' and rec['score']==5:
     assert labelled.setdefault(rec['answer'],rec['votes'])==rec['votes']
  assert list(labelled)==[c['answer']for c in g['items']]
  ctl=g['controls']
  if rg:
   ids={w:z for z,w in rg['ids'].items()};assert rg['keep']
   assert all(ids[g['items'][ctl[side]]['answer']]==side for side in 'BH')
  def grade(a,b):
   if rg['d'][a]['single']!='Y' or rg['d'][b]['single']!='N':return 0,0
   votes=rg['votes'].get(a+'>'+b)
   if not votes:return 0,1
   assert len(votes)==2
   ok=int(all(p in [1,2] for p in votes))
   return ok,ok
  hs=[grade(x,'R') if rg else (0,0) for x in 'HB']
  assert all(x==y for x,y in hs)
  h,b=hs[0][0],hs[1][0]
  for j,c in enumerate(g['items']):
   valid[i,j]=True
   w=c['answer'];y=labelled[w]=='YY'
   f,p,r,t=0,0,0,0
   if rg:
    name=ids[w]
    assert name!='R' and c['L']<=2500 and rg['d'][name]['s']==5 and labelled[w]==rg['d'][name]['vote']
    f,p=grade(name,'R');r,t=grade('R',name)
    assert not(p and t)
   evidence[i,j,:10]=[f,r,t,h*f,b*f,*[int(f<p and h*2+b==z)for z in range(4)],int(y)]
  for q,x in enumerate(ctrl):evidence[i,:,10+q]=evidence[i,:,9]*evidence[i,ctl[x],9]
 assert valid.sum()==1618
 return evidence,valid
def frame(ev,valid,which):
 ix=np.array([i for i,g in enumerate(V) if which=='primary' or g['uncut']])
 ct={}
 for j,name in enumerate(ctrl):
  p=[V[k]['controls'][name]for k in ix];t=tuple(map(int,ev[ix,p].sum(axis=0)))
  ct[name]=t
  old_rec=ref[which]['control'][name]
  assert (t[0],t[0]+sum(t[5:9]),t[1],t[2],t[9])==tuple(old_rec[k]for k in ['F','Fpossible','R','Rpossible','Y'])
 return ix,ct
def series(t,ct):
 h,b=ct['H'][0],ct['B'][0]
 return dict(**profile(t,h,b),single=t[9],single_vs={c:paired(t[9],ct[c][9],t[10+j])for j,c in enumerate(ctrl)})
def one(rawfile):
 x=strict(rawfile)
 ev,v=inputs()
 out={'version':1,'trial':'development only','submission_sha':digest(rawfile)}
 for mask in pl:
  ix,ct=frame(ev,v,mask)
  out[mask]=series(tuple(map(int,ev[ix,x[ix]].sum(axis=0))),ct)
 return out
def groups(ev,v,ix,mode):
 n=len(V);m=len(ix)
 pool=set()
 for b in raw(outputs,n,mode):
  if m<n:
   b=np.ascontiguousarray(np.frombuffer(b,dtype='u1').reshape(-1,n)[:,ix]).tobytes()
  pool.update(b[j:j+m]for j in range(0,len(b),m))
 words=b''.join(sorted(pool));del pool
 mat=np.frombuffer(words,dtype='u1').reshape(-1,m)
 # vector chunk reductions; uint8 totals safe for 138 decisions.
 records=Counter()
 for j in range(0,len(mat),2048):
  q=mat[j:j+2048];assert v[ix,q].all()
  tall=ev[ix,q,:].sum(axis=1,dtype=np.uint8)
  records.update(map(bytes,tall))
 return records
def div(x):return [min(x),max(x)]if x else None
def sizes(p,ct):
 h,b=ct['H'][0],ct['B'][0];hist=Counter();a=Counter();g=Counter()
 X=Counter();aux=Counter()
 for t,m in p.items():
  f,r,z,hh,bb,c0,cb,ch,cd,y=t[:10];q=c0+cb+ch+cd
  ky=(h,b,hh,bb,c0,cb,ch,cd)
  mi,gs=bounds(f,*ky)
  ph=meets(f+q-hh-ch-cd,h-hh-ch-cd);pb=meets(f+q-bb-cb-cd,b-bb-cb-cd)
  assert (ph and pb)==(mi is not None)
  sn=all(meets(y-t[10+j],ct[name][9]-t[10+j])for j,name in enumerate(ctrl))
  for key,value in [('vectors',1),('old5',sn),('best_H',ph),('best_B',pb),
                    ('best_both',ph and pb),('worst_both',mi==0),('old5_best_H',sn and ph),('old5_best_B',sn and pb),
                    ('old5_best_both',sn and ph and pb),('old5_worst_both',sn and mi==0),
                    ('best_both_reverse',ph and pb and r<=ct['H'][1]),('best_both_sure_reverse',ph and pb and z<=ct['H'][1]),
                    ('old5_best_both_reverse',sn and ph and pb and r<=ct['H'][1]),('old5_best_both_sure_reverse',sn and ph and pb and z<=ct['H'][1])]:
   hist[key]+=int(value)*m
  if mi is not None:
   assert 0<=mi<=gs<=q
   a[mi]+=m;g[gs]+=m;X[gs-mi]+=m
   aux[(f,q,mi,gs,int(sn))]+=m
 z=sorted([[*t[:5],n] for t,n in aux.items()])
 return dict(keys=hist,unique_cells=len(p),fingerprint=digest(b''.join(k+n.to_bytes(4,'big')for k,n in sorted(p.items()))),
           need_any=dict(sorted(a.items())),need_all=dict(sorted(g.items())),spread=dict(sorted(X.items())),
           counts_f_missing_best_sure_old5=z)
def run():
 tab,valid=inputs()
 results={}
 for which in pl:
  ix,ct=frame(tab,valid,which)
  r=ref[which]
  cur=dict(n=r['topics'],paired_n=r['paired'],controls={k:series(t,ct)for k,t in ct.items()},by={})
  for scope in ('nonnegative','updates','any'):
   cell=groups(tab,valid,ix,scope);stat=sizes(cell,ct)
   oldr=r['by']['union'][scope]
   assert sum(cell.values())==oldr['vectors'] and stat['keys']['old5']==oldr['nominal_all']
   cur['by'][scope]=stat
   print(which,scope,stat['keys'],div(list(stat['need_any'])),div(list(stat['need_all'])))
  results[which]=cur
 d=dict(results=results,scope='archived selections only, conditional fixed scores, unavailable comparisons free. Not inference after selection.',
        signature='F,R,R_possible,F_common_H,F_common_B,U00,U01,U10,U11,Y,Y_common_H,B,M1_full,M1_body,short',
        catalog_sha=digest(dump(catalog(V))),inputs=pins,code={k:script(k) for k in ('assess','tails','ledger')})
 print(save('summary.json',d))
if __name__=='__main__':
 if len(sys.argv)==1:run()
 elif len(sys.argv)==2 and sys.argv[1]=='--catalog':
  sys.stdout.buffer.write(dump(catalog(V)))
 elif len(sys.argv)==2 and sys.argv[1]=='--evaluate':
  sys.stdout.buffer.write(dump(one(sys.stdin.buffer.read())))
 else:raise SystemExit('use --catalog or --evaluate; the latter reads one JSON object on stdin')
