"""Strictly cache-only reconstruction of the historical development run. No evaluation client import."""
from pathlib import Path
import hashlib,json,math,statistics,collections,sys
R=Path(__file__).resolve().parents[1];P=R.parents[1];L=P/'tsr-diag-20261109'
E=R.parent/'judge-stage1-20261119'
B=E/'rebuild'
O=P/'tsr-collab-qst137-20261108/ours/x/pipeline_data/iter1'
inputs={};seen={}
def bytes_(p):
 b=p.read_bytes();inputs[str(p.relative_to(P))]=hashlib.sha256(b).hexdigest();return b
def get(p):return json.loads(bytes_(p))
T=bytes_(E/'resources/alpaca_eval_clf.txt').decode()
def prob(a,b,tag,q):
 msg=T.replace('{instruction}',q).replace('{output_1}',a).replace('{output_2}',b)
 sy,us=msg.split('<|im_start|>user',1)
 sy=sy.replace('<|im_start|>system','').replace('<|im_end|>','').strip()
 us=us.replace('<|im_end|>','').strip()
 snapshot={'mini':'gpt-4o-mini-2024-07-18','4o':'gpt-4o-2024-08-06'}[tag]
 messages=[dict(role='system',content=sy),dict(role='user',content=us)]
 name=hashlib.sha1(json.dumps([snapshot,messages,1,True],ensure_ascii=False).encode()).hexdigest()
 path=L/'cache'/tag/(name+'.json')
 if not path.exists():raise LookupError(name)
 b=path.read_bytes();o=json.loads(b)
 assert o['model']==snapshot
 seen[tag+'/'+name]=hashlib.sha256(b).hexdigest()
 d=collections.defaultdict(float)
 for t in o['top'] or ():d[t['token'].strip()]+=math.exp(t['logprob'])
 if not d['m']+d['M']:raise LookupError(name)
 return d['m']/(d['m']+d['M'])
def margin(a,b,tag,q):
 if a.strip()==b.strip():return 0.
 return prob(a,b,tag,q)+(1-prob(b,a,tag,q))-1
def pick(s,q):
 while len(s)>1:
  t=[]
  for i in range(0,len(s)-1,2):
   a,b=s[i:i+2];t.append(a if margin(a,b,'mini',q)>=0 else b)
  if len(s)%2:t.append(s[-1])
  s=t
 return s[0]
def inputs_for(prefix,ix,manifest=None):
 a=[]
 for family in ('chosen','future'):
  p=prefix/('1_'+family+'_judgement.json')
  rows=get(p)
  if manifest:assert manifest[str(p.relative_to(B/'run'))]==inputs[str(p.relative_to(P))]
  q=[rows[i] for i in ix];del rows
  assert all(len(r['responses'])==7 for r in q);a.append(q)
 assert all(r['prompt']==t['prompt'] for r,t in zip(*a))
 return a
def structural(u,v):
 r=[]
 for a,b in zip(u,v):
  row=[]
  for e in (a,b):
   lens=[len(x) for x in e['responses'] if x.strip()]
   row.append((sum(x<=2500 for x in lens),len(lens),sum(lens)))
  r.append(row)
 f={}
 for t,k in enumerate(['M1','Mf1']):
  p=[x[t][0] for x in r];f[k]=dict(nonempty=sum(x[t][1] for x in r),mean_chars=sum(x[t][2] for x in r)/sum(x[t][1] for x in r),cap2500=sum(p),one_or_more=sum(z>0 for z in p),all7=p.count(7),count_hist=collections.Counter(map(str,p)))
 f['both_populated']=sum(x[0]>0 and y[0]>0 for x,y in r)
 f['no_M1_yes_Mf1']=sum(x[0]==0 and y[0]>0 for x,y in r)
 f['yes_M1_no_Mf1']=sum(x[0]>0 and y[0]==0 for x,y in r)
 f['equal_K']=sum(x[0]==y[0] for x,y in r)
 return f
def main():
 refs=get(L/'out/ours_x3_raw.json')['rows']
 ids=[r['idx'] for r in refs]; assert len(ids)==len(set(ids))==100
 a,b=inputs_for(O,ids)
 results=[]
 for s,t,ref in zip(a,b,refs):
  q=s['prompt'];u=s['responses'];v=t['responses']
  curr=pick(u,q);fut=pick(v,q)
  cap=1.05*len(curr)
  sub=[x for x in v if len(x)<=cap]
  assert ref['lc_src']==('subset'+str(len(sub)) if sub else 'two_shortest')
  fl=pick(sub or sorted(v,key=len)[:2],q)
  for x,k in ((curr,'i_ora'),(fut,'f_ora'),(fl,'f_ora_lc')):assert ref['len'][k]==len(x)
  for x,suf in ((fut,'gen'),(fl,'gen_lc')):
   for tag in ['4o','mini']:
    assert abs(margin(x,curr,tag,q)-ref[tag+'_'+suf]['W'])<1e-12
  r=dict(idx=ref['idx'],n_i=len(u),n_f=len(sub),lc_replaced=fut!=fl,over=len(fut)>cap,current=u.index(curr),future=v.index(fut),filtered=v.index(fl),joint_legal=len(curr)<=2500 and len(fut)<=2500)
  results.append(r)
 note=dict(n=100,changed=sum(x['lc_replaced'] for x in results),over_and_changed=sum(x['lc_replaced'] and x['over'] for x in results),fallback=sum(not x['n_f'] for x in results),joint_legal=sum(x['joint_legal'] for x in results),all_endpoints_equal=True)
 print('Tournaments and final paired scores verified',note,flush=True)
 m=get(B/'run-files-sha256.json')
 x,y=inputs_for(B/'run/data/iter1',ids,m)
 assert all(t['prompt']==r['prompt'] for t,r in zip(x,a))
 summary=dict(archive=structural(a,b),reconstruction=structural(x,y))
 print(summary,flush=True)
 note.update(n_cached_requests=len(seen),full_cache_checksums=seen,evidence=inputs,rows=results,cap2500_only=summary,qualification='Already used 100 development indices, exact prompt agreement, no official kept/rejected/rank constraints here. Rebuilt archive contributes only response lengths, no evaluation labels or holdouts. No quality calls or offline imputation.')
 p=R/'replay.json'
 if p.exists():assert json.loads(p.read_bytes())==note
 else:p.write_text(json.dumps(note,indent=1,sort_keys=True))
if __name__=='__main__':main()
