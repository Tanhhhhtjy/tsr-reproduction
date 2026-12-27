"""One previously reviewed independent answer appended to a common stock; no new inference."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
D=lambda s:hashlib.sha256(s.encode()).hexdigest()
def load():
 role=past('roles','checks/linked');S=past('slots','rows');A=past('base','rows')
 bridge=past('slots','checks/bridge-by-topic')
 assert past('slots','checks/bridge')['checks']==files('slots')[1]['checks/bridge-by-topic.json']
 assert past('base','checks/independent')['passed'] and past('roles','checks/independent')['verified'] and past('slots','checks/independent')['ok']
 meta=past('base','checks/intake');safe=past('base','checks/safe');extra=past('base','checks/scratch-safe')
 bad=set(safe['withheld'])|set(extra['withheld'])|set(past('base','checks/scratch-preexcluded'))|set(past('base','checks/final-veto')['topics'])
 bad|=set(past('slots','checks/withdrawn'))|set(past('op','checks/withdrawn'))|set(past('past','standalone/checks/restricted-hashes'))
 ix={i for i in S.keys()&A.keys() if 'R'in A[i]['votes']}
 assert safe['passed'] and len(ix)==139 and set(role)==ix and not bad&ix and ix<=set(safe['allow'])&set(extra['allow'])
 cfg=past('base','protocol')
 assert {k:v for k,v in cfg['scratch'].items() if k!='model'}=={k:v for k,v in cfg['scratchF'].items() if k!='model'}
 layouts=[];Q={};model={};stock=past('base','private/initial');lock=past('base','checks/locked')
 for arm,c in [('scratch','M1'),('scratchF','Mf1')]:
  y=cfg[arm];assert y['model']==c and y['temperature']==y['top_p']==1 and y['max_tokens']==1024
  raw=past('base','raw/'+arm);job=past('base','inputs/'+arm);lay=past('base','checks/'+arm+'-layouts')
  tag=past('base','checks/'+arm+'-allow');rc=past('base','checks/'+arm+'-recomputed')
  h=files('base')[1]
  assert h['raw/'+arm+'.json']==rc['sha']==lock['outputs'][arm]==past('base','checks/'+arm+'-seal')[arm]
  assert rc['physical_layout'] and rc['independent'] and raw['protocol']==tag['protocol']==h['protocol.json'] and raw['source']==h['src/worker.py']
  assert raw['model']=='engineering/judge-stage1-20261119/rebuild/run/models/'+c
  assert tag['safety_ok'] and tag['jobs']==h['inputs/'+arm+'.json'] and tag['layouts']==h['checks/'+arm+'-layouts.json']
  assert raw['n']==len(set(z['id'] for z in job))==len(job)==len(lay)==199
  layouts.append(lay);model[c]=raw['model'];Q[c]={}
  for a,b in zip(job,raw['rows'],strict=True):
   if a['id']not in ix:continue
   i=a['id'];q=lay[i+'|solo'];p=A[i]['proposal'][c]
   assert i==b['id'] and a['slot']==b['slot']=='solo'
   assert a['seed']==b['seed']==int(D('dream-disagreement-20261216|'+i+'|0')[:8],16)%2147483647
   assert q['user']==D(a['q'])==D(stock[i]['q'])==meta[i]['q']==A[i]['q']
   assert q['prompt']==b['formatted_hash'] and q['n']==len(b['prompt_ids']) and D(json.dumps(b['prompt_ids']))==q['ids']
   t=b['text'];key=D(t.strip())
   assert len(t)==p['chars'] and D(t)==b['output_hash']==p['hash'] and len(b['token_ids'])==p['tokens']<=1024
   done=b['finish']=='stop'
   usable=done and bool(t.strip()) and not any(x in t for x in ('<<<','>>>','<|','|>','\0'))
   legal=done and bool(t.strip()) and len(t)<=2500 and t.strip()!=stock[i]['R'].strip()
   assert (p['complete'],p['usable'],p['legal'])==(done,usable,legal)
   assert len(p['votes'])==2 and set(p['votes'])<=set('YNU')
   Q[c][i]=dict(ok=bool(usable and legal and p['votes']=='YY'),eligible=usable and legal,hash=key,raw=p['hash'],votes=p['votes'],L=p['chars'],tokens=p['tokens'])
 assert layouts[0]==layouts[1] and all(set(q)==ix for q in Q.values())
 out={};qc=Counter()
 for i in sorted(ix,key=int):
  ds=role[i];r=A[i];s=S[i]
  assert r['panel']=='extension' and r['safety']=='clear' and s['common'] and r['votes']['R']==ds['d']['R']['vote']
  assert all(D(stock[i][j])==ds['ids'][j]==meta[i]['hashes'][j] for j in 'HBR')
  d=dict(R=r['votes']['R'],R_source=meta[i]['R_source'],Q=r['q'],M1=Q['M1'][i],Mf1=Q['Mf1'][i],keep=ds['keep'])
  for group in 'HB':
   assert len(s[group])==7 and set(v['slot']for v in s[group])==set(range(7))
   d[group]=[]
   for v in sorted(s[group],key=lambda x:x['slot']):
    eligible=v['reason']=='eligible';qc[v['reason']]+=1
    if eligible:assert v['L']<=2500 and v['normalized']!=D(stock[i]['R'].strip()) and len(v['votes'])==2 and set(v['votes'])<=set('YNU')
    d[group].append(dict(ok=eligible and v.get('votes')=='YY',eligible=eligible,hash=v['normalized']if eligible else None,code=v.get('votes')if eligible else None))
  full=d['H']+d['B'];seen={z['hash']for z in full if z['eligible']}
  assert len(seen)==len(ds['d'])-1
  qc['unique']+=len(seen)
  for c in ('M1','Mf1'):
   assert bool(d[c]['ok']and d[c]['hash']not in seen)==bool(bridge[i]['indicators']['new_'+c])
  assert any(z['ok'] for z in full)==bool(bridge[i]['indicators']['any_slot'])
  out[i]=d
 assert len({q['Q'] for q in out.values()})==139
 return out,dict(slots=qc,model=model,layouts=len(layouts[0]),paired=len(ix),units=len(ix)*2)
def calc(n,up,down):
 # Exact paired bootstrap: draw counts of nonzero observations, then condition on signs.
 m=up+down;k=min(up,down)
 p=min(F(1),F(2*sum(math.comb(m,j)for j in range(k+1)),2**m))
 den=n**n;hist=Counter()
 for a in range(n+1):
  weight=math.comb(n,a)*(n-m)**(n-a)
  if weight:
   for b in range(a+1):
    f=weight*math.comb(a,b)*up**b*down**(a-b)
    if f:hist[2*b-a]+=f
 assert sum(hist.values())==den and sum(x*c for x,c in hist.items())==(up-down)*den
 def quant(k):
  s=0
  for x,c in sorted(hist.items()):
   s+=c
   if 40*s>=k*den:return x
  raise ValueError
 lo,hi=quant(1),quant(39)
 return dict(n=n,delta=up-down,rate=(up-down)/n,signed95=[lo,hi],rate95=[lo/n,hi/n],p_exact=str(p),p=float(p),route='M1' if p<=F(1,20)and hi<0 and up<down else 'Mf1' if p<=F(1,20)and lo>0 and up>down else 'UNRESOLVED')
def clash(d,base,strict=False,omit=None):
 bag=sum([d[b]for b in base],[])
 known=any(v['ok'] for j,v in enumerate(bag)if j!=omit)
 seen={v['hash']for j,v in enumerate(bag)if v['eligible']and j!=omit}
 if strict:seen={v['hash']for v in d['H']+d['B'] if v['eligible']}
 good=[d[c]['ok'] and d[c]['hash']not in seen for c in ('M1','Mf1')]
 return str(int(known))+''.join(str(int(g))for g in good)
def comp(rows,base='H',strict=False,leave=False):
 C=Counter(clash(r,base,strict,j)for r in rows for j in (range(7) if leave else [None]))
 n=sum(C.values());total=sum(v for k,v in C.items()if k[0]=='0')
 a,b,z=C['010'],C['001'],C['011']
 return dict(n=n,draws=7 if leave else 1,table=dict(sorted(C.items())),hit=n-total,miss=total,plus_M1=n-total+a+z,plus_Mf1=n-total+b+z,rescued_M1=a+z,rescued_Mf1=b+z,both=z,neither=C['000'],marginal=calc(n,b,a)if not leave else None,conditional=calc(total,b,a)if total and not leave else None)
def concentration(rows,tag):
 n=len(rows);missing=sum(not any(h['ok']for h in r['H'])for r in rows)
 cv=Counter(clash(r,'H',True)for r in rows)
 v=sum(u for k,u in cv.items() if k[tag]=='1')
 r=sum(u for k,u in cv.items() if k[tag]=='1' and k[0]=='0')
 p=F(sum(math.comb(missing,j)*math.comb(n-missing,v-j)for j in range(r+1)),math.comb(n,v))
 return dict(n=n,eligible=v,empty=missing,rescue=r,other=v-r,expected=float(F(missing*v,n)),left=float(p),fraction=str(p))
def run():
 data,checks=load();L=list(data.values())
 panels={}
 for panel,rows in [('all',L),('bad_R',[d for d in L if d['R']=='NN']),('good_R',[d for d in L if d['R']=='YY']),('split_R',[d for d in L if d['R']not in ('NN','YY')]),('no_prior_matches',[d for d in L if d['keep']])]:
  panels[panel]={key:comp(rows,t,st,ex)for key,t,st,ex in [('H','H',0,0),('H_strict','H',1,0),('B','B',0,0),('HB','HB',1,0),('H6','H',0,1),('H6_strict','H',1,1)]}
 details={}
 for c in ('M1','Mf1'):
  arm=[r[c]for r in L]
  details[c]=dict(eligible=sum(d['eligible']for d in arm),pass_n=sum(d['ok']for d in arm),raw_votes=Counter(d['votes']for d in arm),tokens=sum(d['tokens']for d in arm),chars=sum(d['L']for d in arm),same={z:sum(any(v['hash']==r[c]['hash'] for v in sum([r[b] for b in z],[]))for r in L) for z in ['H','B','HB']},strict_novelty=concentration(L,1 if c=='M1'else 2))
 digest=write('checks/units.json',data)
 result=dict(program=sha(Path(__file__)),bindings=pins,panel=panels,layout=checks,details=details,rows=digest,main=panels['all']['H']['marginal'])
 print(write('summary.json',result));print(result['main']);print(details)
if __name__=='__main__':run()
