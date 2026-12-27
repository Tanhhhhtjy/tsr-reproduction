"""Only read inference results after the last worker exited and its receipt was sealed."""
import sys,itertools,functools,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
def fsum(seq):return math.fsum(float(x) for x in seq)
def by(s):return [y for y in s if y is not None]
def pct(vals):
 if len(vals)==0:return None
 return dict(n=len(vals),mean=statistics.mean(vals),median=statistics.median(vals),q10=float(np.quantile(vals,.10)),q90=float(np.quantile(vals,.90)))
def readvalues():
 ledger=local('resource-ledger.json')
 cert=local('raw/read.json')
 sealed=[z for z in ledger['leases'] if z['status']=='SEALED']
 assert len(sealed)==1 and sealed[0]['sha256']==hfile(R/'raw/read.json') and cert['protocol']==local('freeze.json')['sha256']
 assert cert['n']==len(cert['rows'])==(1076 if cert['control'] else 132)
 refs={t['uid']:t for t in cert['rows']}
 for k,z in refs.items():
  assert hfile(R/'raw'/(k+'.npz'))==z['sha256'] and local('raw/'+k+'.json')==z
 def vals(v):
  return refs[v['uid']]['avg'][v['index']]
 ctrl=local('checks/control.json');c=local('inputs/flips.json')
 edges={}
 for k,fig in c.items():
  edges[k]={}
  for typ in ['full','blind','net']:
   seq=[]
   for tag0 in 'AB':
    y=fig[tag0]
    def score(a):
     return vals(y[a]['full'])-vals(y[a]['blind']) if typ=='net' else vals(y[a][typ])
    seq.append(score('A')-score('B'))
   edges[k][typ]=seq
  assert edges[k]['net']==ctrl['margins'][k]
  assert all(edges[k]['blind'][0]==x for x in edges[k]['blind'])
 fields={tag0:gate({k:t[tag0] for k,t in edges.items()}) for tag0 in ['full','blind','net']}
 assert all(ctrl[k]==v for k,v in fields['net'].items()) and cert['control']==ctrl['allow']
 write('checks/flip-details.json',dict(rows=edges,control=fields))
 print(canon(dict(control=fields['net']['by'],visible_both=fields['full']['by']['all'],no_user_both=fields['blind']['by']['all'])))
 return cert,ledger,refs,fields
def answers(refs):
 used={}
 def vec(d,k):
  v=d[k]
  if 'archive' in v:
   path=P/v['archive']
   if not path in used:
    with np.load(path,allow_pickle=False) as dat:used[path]=dat['log'][:,2].astype('float64')
   return used[path][v['start']:v['start']+d['n']]
  uid=v['uid'];index=v['index']
  with np.load(R/'raw'/(uid+'.npz'),allow_pickle=False) as dat:y=dat['log'][index,:,2].astype('float64')
  assert float(y.mean())==refs[uid]['avg'][index]
  return y
 records=local('private/map.json')
 out=[]
 for d in records:
  a=vec(d,'full');b=vec(d,'blind')
  n=d['n'];assert n==len(a)==len(b)
  gap=a-b
  copy=np.zeros(n,dtype=bool);copy[d['copy']]=True
  m=fsum(gap)/n
  before=fsum(a)/n;after=fsum(b)/n
  assert abs(before-after-m)<1e-12
  assert abs(m-(fsum(gap[copy])+fsum(gap[~copy]))/n)<1e-12
  out.append(dict(uid=d['k'],topic=d['i'],value=m,full=before,blind=after,n=n,trim=d['trim'],repeated=copy.sum().item(),
          overlap=int(copy.sum())/n,shared=fsum(gap[copy])/n,other=fsum(gap[~copy])/n,first32=fsum(gap[:32])/n,rest=fsum(gap[32:])/n))
 assert len(out)==697
 write('checks/answers.json',out,pretty=False)
 return out
def choose(r,data):
 ids=r['items'];j=r['default']
 c=r['case']=='cross'
 order=[p for p in dict.fromkeys([j,*range(len(ids))]) if p!=None and ids[p]]
 implicit=(not r['scored']) and len(order)>1
 assert not implicit or len({ids[p]['grade'] for p in order})==1
 def best(fn):return max(order,key=fn,default=None)
 p={'base':j,'short':best(lambda ix:-ids[ix]['L']),'long':best(lambda ix:ids[ix]['L'])}
 if c:p.update(current=0 if ids[0] else None)
 if r['scored']:
  assert len(order)>1
  vec=[data[tt['ref']] for tt in ids]
  assert all(z['topic']==r['i'] and z['uid']==item['token'] for z,item in zip(vec,ids,strict=True))
  for alias,v in [('net','value'),('raw','full'),('copy','overlap')]:
   p[alias]=best(lambda ix:vec[ix][v])
  assert not any(y==None for y in p.values())
  short=sorted([y['value'] for y in vec],reverse=True)
  m=short[0]-short[1]
 else:
  for a in ['net','raw','copy']:p[a]=None if implicit else j
  vec=[];m=None
 def grade(at):
  if at==None:
   return ids[j]['grade'] if implicit else '-'
  return ids[at]['grade']
 g={k:grade(t) for k,t in p.items()}
 ok={k:int(v=='Y')for k,v in g.items()}
 return dict(i=r['i'],kind=r['kind'],case=r['case'],R=r.get('R'),panel=len(ids),changed_possible=r['scored'],pick=p,grade=g,pass2=ok,
             scanned_activities=[t['ref']for t in ids] if vec else [],trim=any(t['trim']for t in vec)if vec else None,
             margin=m,implicit=implicit,L=[(t['L'] if t else None)for t in ids],incl=[(t['grade'] if t else '-')for t in ids],
             direct=[t.get('direct') for t in ids]if not c else None)
def bootstrap(t,db):
 r=np.random.default_rng(20261222)
 n=100000;out=np.zeros(n,dtype=np.int32)
 for group in sorted(set(t)):
  xs=[v for g,v in zip(t,db) if g==group]
  bins=np.bincount(np.array(xs,dtype=int)+1,minlength=3)
  dist=r.multinomial(len(xs),bins/len(xs),size=n)
  out+=dist[:,2]-dist[:,0]
 out.sort()
 return [int(out[i]) for i in (2499,97499)]
def paired(rows,k):
 values=[x['pass2']['net']-x['pass2'][k] for x in rows]
 g=values.count(1);l=values.count(-1);n=len(rows)
 base=sum(x['pass2'][k] for x in rows)
 groups=[x['kind'] if x['case']=='cross' else 'all' for x in rows]
 cp=bootstrap(groups,values)
 lo,hi=0,0
 for x,v in zip(rows,values):
  if x['implicit']:
   if x['grade'][k]=='U':lo-=1;hi+=1
  elif x['pick']['net']==x['pick'][k]:continue
  else:
   lo+=v-int(x['grade'][k]=='U')
   hi+=v+int(x['grade']['net']=='U')
 use=[x for x in rows if x['changed_possible']]
 move=[x for x in use if x['pick'][k]!=x['pick']['net']]
 dl=[x['L'][x['pick']['net']]-x['L'][x['pick'][k]] for x in use]
 return dict(n=n,ours=base+g-l,baseline=base,gained=g,lost=l,net=g-l,pp=(g-l)*100/n,CI=cp,CIpp=[a*100/n for a in cp],
       p=tail(g,l),favours=(g>l and tail(g,l)<=.05),if_unresolved_can_pass=[lo,hi],known_choice_lengths=len(use),changed_on_scored=len(move),mean_len_delta_scored=sum(dl)/len(dl))
def count(x,cols):
 return dict(n=len(x),**{k:sum(y['pass2'][k] for y in x) for k in cols})
def old_detail(rows):
 out={}
 for cohort,z in [('all',rows),('all5',[w for w in rows if w['kind']=='all5'])]:
  a=[u for u in z if u['R'] is not None]
  tab=dict(n=len(a),unobserved_R=len(z)-len(a))
  for side in ['base','net','short','raw']:
   c=Counter()
   for u in a:
    if u['R']!='N' or u['grade'][side]!='Y':continue
    c['both']+=1
    idx=u['pick'][side]
    allow=u['direct'] if idx is None else [u['direct'][idx]]
    c['confirmed']+=int(all(k=='over' for k in allow))
    c['possible']+=int(any(k in (None,'over') for k in allow))
    c['definitely_unobserved']+=int(all(k is None for k in allow))
   tab[side]={k:c[k] for k in ('both','confirmed','possible','definitely_unobserved')}
  out[cohort]=tab
 return out
def divide(rows,nn):
 out={}
 for case in ('cross','same'):
  a=[w for w in rows if w['case']==case]
  keys=['base','short','raw']+(['current'] if case=='cross' else [])
  names=list(keys)+['long','copy','net']
  comp={k:paired(a,k) for k in keys+['long','copy']}
  kinds={t:count([r for r in a if r['kind']==t],names) for t in sorted(set(w['kind'] for w in a))}
  good=all(comp[k]['favours'] for k in keys)
  if case=='same':good &= kinds['all5']['net']>kinds['all5']['base']
  steady=[t for t in a if t['changed_possible'] and not t['trim']]
  variations=dict(scored=len([z for z in a if z['changed_possible']]),untrimmed_active=count(steady,names),ties=sum(x['margin']==0 for x in a),
                 all_scored_margin=pct([w['margin'] for w in a if w['margin'] is not None]))
  out[case]=dict(overall=count(a,names),relative=comp,kinds=kinds,eligible=good,conditional=variations)
 out['same']['joint']=old_detail([x for x in rows if x['case']=='same'])
 r=[x for x in rows if x['case']=='cross' and set(x['incl'])=={'Y','N'}]
 z=[];sectors=defaultdict(list)
 for x in r:
  y=x['incl'].index('Y');n=1-y
  yn=[nn[t] for t in x['scanned_activities']]
  if y==1:yn=yn[::-1]
  def df(a):return yn[0][a]-yn[1][a]
  ln=x['L'][y]-x['L'][n]
  b=dict(root=x['i'],kind=x['kind'],dL=ln,ourWin=x['pass2']['net'],rawWin=x['pass2']['raw'],sourceY=('H','B')[y],difference={k:df(k) for k in ['value','full','blind','shared','other','first32','rest','overlap']})
  z.append(b)
  for g in ['all','Ylonger' if ln>0 else 'Yshorter' if ln<0 else 'equal',
           'near100' if abs(ln)<=100 else 'far100','Ymorecopy' if df('overlap')>0 else 'Ylesscopy' if df('overlap')<0 else 'copyTie',
           'Y_'+b['sourceY'],x['kind']]:
   sectors[g].append(b)
 assert len(z)==82
 def compare(group):
  return dict(n=len(group),wins=sum(x['ourWin']for x in group),raw_wins=sum(x['rawWin']for x in group),
    strict_positive=sum(x['difference']['value']>0 for x in group),
    mean_dL=statistics.mean(x['dL'] for x in group),
    means={k:statistics.mean(x['difference'][k] for x in group) for k in group[0]['difference']},
    separates_by_nonshared=sum(x['difference']['other']>0 for x in group),
    raw_to_net=Counter(f"{x['rawWin']}to{x['ourWin']}" for x in group))
 write('checks/cross-clear.json',z)
 out['clear_by']={k:compare(v) for k,v in sectors.items()}
 out['choice']=('REVIEW_BOTH' if out['same']['eligible'] else 'CROSS_ONLY') if out['cross']['eligible'] else ('SAME_ONLY' if out['same']['eligible'] else 'NO_SUPPORTED_SELECTION')
 return out
def main():
 assert not os.environ.get('CUDA_VISIBLE_DEVICES')
 protocol();cert,ledger,refs,fields=readvalues()
 out=dict(control=fields,resource_seconds=ledger['seconds'],archive=local('checks/opportunity.json'),status='STOP_CONTROL',fixed=hfile(R/'protocol.json'),new_text=0,training=0,api=0)
 if cert['control']:
  arr=answers(refs);lines=[choose(r,arr) for r in local('private/rows.json')]
  write('checks/by-question.json',lines,pretty=False)
  out.update(divide(lines,arr));out['status']=out['choice']
  print(canon({s:out[s]['overall']for s in ('cross','same')}))
 write('summary.json',out)
 print(out['status'])
if __name__=='__main__':main()
