import statistics,math,json,hashlib
def rows(f):return map(json.loads,f.read_bytes().splitlines())
def read(f):return json.loads(f.read_bytes())
def file(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def check(D,V):
 O=D/"results"
 g=read(V/'margins.json')
 for k,target in g['data'].items():assert file(D/k)==target
 a={(v['seed'],v['row'],v['side']):v for v in rows(O/'margins/responses.jsonl')}
 p=list(rows(O/'margins/pairs.jsonl'));assert len(a)==1352 and len(p)==676
 data=[]
 for v in p:
  u,b=(a[v['seed'],v['row'],t]for t in ('chosen','rejected'))
  i=1/u['L'];j=1/b['L'];su=u['r_sum'];sb=b['r_sum']
  scale=(i+j)/2;gap=(i-j)/2
  A=30.7598*scale*(su-sb);B=30.7598*gap*(su+sb)
  assert math.isclose(A,v['terminal_scaled'],rel_tol=4.e-7,abs_tol=1.e-7) and abs(A+B-v['as_len_at_terminal'])<3.e-6
  assert math.isclose(A,(u['amp']+b['amp'])*v['as_sum_at_terminal']/2,abs_tol=1.e-12)
  data.append(dict(common=A,within=B,nil=.1*(su-sb),total=A+B,seed=v['seed'],row=v['row'],stratum=v['stratum'],group=v['amp_pair'],
     opposite=int(v['terminal_scaled']*(su-sb)<0),separate_if_applied=int(A*(A+B)<0),diff=A-v['as_sum_at_terminal']))
 def block(t):
  def mean(k):return statistics.fmean(v[k]for v in t)
  return dict(n=len(t),sum_scaled=mean('nil'),common=mean('common'),within=mean('within'),total=mean('total'),
           mean_abs_within=statistics.fmean(abs(x['within'])for x in t),mean_abs_common=statistics.fmean(abs(x['common']) for x in t),
           hypothetical_opposite=sum(x['separate_if_applied']for x in t),common_gt0=sum(x['common']>0 for x in t),opposite=sum(x['opposite']for x in t))
 info={'all':block(data)}
 for k in ['stratum','group','seed']:
  for val in sorted({t[k]for t in data}):info[str(val)]=block([t for t in data if t[k]==val])
 assert info['all']['opposite']==read(V/'gradient-audit.json')['margin_groups']['all']['ordering_changes']
 assert info['all']['n']==676
 out=dict(source=g['data'],verified=True,results=info,max_abs_identity_error=max(abs(v['common']-t['terminal_scaled'])for v,t in zip(data,p,strict=True)),
    scope='Fixed PairNorm terminal model. Common term trained. Adding within is algebra only, not the fitted LenNorm run. No simulated retraining or counterfactual outcomes.',
    definition='common=beta*(1/Lp+1/Ln)*(Sp-Sn)/2, within=beta*(1/Lp-1/Ln)*(Sp+Sn)/2. S is terminal log ratio sum. sum_scaled=0.1*(Sp-Sn) at the same terminal weights.')
 return out
