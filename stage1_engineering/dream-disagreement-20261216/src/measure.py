"""After all decisions are sealed. No quality judgment is visible to a model."""
import sys,os,collections,itertools,math,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
from review import collect
from paired import paired
os.umask(0o077)
def tab(vals):return dict(collections.Counter(map(str,vals)))
def vote(code):return int(code=='YY')
def certain(c):return c in ['YY','NN']
def summarize(v):
 if not v:return dict(n=0)
 return dict(n=len(v),mean=statistics.mean(v),median=statistics.median(v),min=min(v),max=max(v))
def p_int(n,k):
 if not n:return None
 # Wilson interval; used for diagnostic conditional rates where zeros occur
 z=1.959963984540054;p=k/n;d=1+z*z/n;w=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/d
 return [max(0,100*((p+z*z/(2*n))/d-w)),min(100,100*((p+z*z/(2*n))/d+w))]
def agreement(pairs):
 n=len(pairs)
 if not n:return None
 a,b=zip(*pairs)
 raw=sum(x==y for x,y in pairs)/n
 baseline=sum(a.count(c)*b.count(c) for c in set(a)|set(b))/n**2
 return dict(n=n,table=tab(pairs),same=sum(x==y for x,y in pairs),kappa=(raw-baseline)/(1-baseline) if baseline<1 else None,split=sum(not certain(z) for z in pairs))
def conditions(r):
 d=r['policy']
 return dict(F='B',alwaysH='H',D=d['M1']['H']['D']['choice'],P=d['M1']['H']['P']['choice'],FD=d['Mf1']['H']['D']['choice'],FP=d['Mf1']['H']['P']['choice'],
   Long='H' if r['length']['H']>r['length']['B'] else 'B',Short='H' if r['length']['H']<r['length']['B'] else 'B',
   **(dict(alwaysS='S',SD=d['M1']['S']['D']['choice'],SP=d['M1']['S']['P']['choice']) if 'S' in r['votes'] else {}))
def main_rows():
 lock=read(R/'checks/locked.json');assert hfile(R/'choices.json')==lock['choices'] and hfile(R/'private/proof-items.json')==lock['evidence']
 v=read(R/'choices.json');meta=read(R/'checks/intake.json')
 paper=read(R/'checks/mechanical-decisions.json')
 a,x1,_=collect('candidate')
 b,x2,_=collect('scratch')
 c,x3,_=collect('proof') if not (R/'checks/zero-replacements.json').exists() else ({},[],{})
 forbid=set(x1+x2+x3+read(R/'checks/scratch-preexcluded.json')+read(R/'checks/final-veto.json')['topics'])
 raw={a:{x['id']:x for x in read(receipt(a))['rows']} for a in ['scratch','scratchF']}
 assert set(read(R/'checks/scratch-safe.json')['allow'])==set(v)
 hist=read(T/'rows.json');old=read(D/'private/frame.json');arm=read(H/'private/texts.json');origin=read(R/'private/initial.json')
 d={}
 for i in sorted(set(v)-forbid,key=int):
  info=meta[i];w=origin[i];z={'panel':info['panel'],'q':info['q'],'votes':{k:''.join(j) for k,j in a[i].items()},'length':info['length'],'proposal':{},'policy':v[i],'negative_source':info['R_source'],'safety':'clear','overlap_previous':[]}
  if i in arm:
   z['overlap_previous']=[k for k in z['votes'] if w[k] in arm[i].values()]
  if info['panel']=='old':
   z.update(archived=dict(H=hist[i]['D1'],B=hist[i]['D2']),historical_hard=old[i]['hard'])
  for k,ballots in z['votes'].items():assert len(ballots)==2 and 'X' not in ballots
  for r,m in [('scratch','M1'),('scratchF','Mf1')]:
   tr=raw[r][i];key=tr['output_hash'];code=''.join(b.get(i,{}).get(key,[]))
   usable=tr['finish']=='stop' and not blocked(tr['text'])
   ok=tr['finish']=='stop' and bool(tr['text'].strip()) and len(tr['text'])<=2500 and tr['text'].strip()!=w.get('R','').strip()
   z['proposal'][m]=dict(votes=code,legal=ok if 'R' in w else None,complete=tr['finish']=='stop',chars=len(tr['text']),usable=usable,tokens=len(tr['token_ids']),hash=key,same=[u for u in z['votes'] if tr['text'].strip()==w[u].strip()])
   assert (not usable)==v[i][m]['H']['P']['fallback']
  for k in v[i]['M1']:
   for way,p in v[i]['M1'][k].items():
    if p['state']=='replace':
     p['proof_votes']=''.join(c[i][p['proof']])
     assert len(p['proof_votes'])==2
  z['choice']=conditions(z)
  z['outcomes']={l:vote(z['votes'][u]) for l,u in z['choice'].items()}
  z['lengthgap']=z['length']['H']-z['length']['B']
  d[i]=z
 return d,paper,sorted(forbid)
def compare(rows,a,b):
 rr=[r for r in rows if {a,b}<=set(r['choice'])]
 if not rr:return None
 def code(r,name):return r['votes'][r['choice'][name]]
 def count(mode,keep=lambda r:True):
  p=[r for r in rr if keep(r)]
  return paired([mode(code(r,a)) for r in p],[mode(code(r,b)) for r in p])
 dif=[(code(x,a),code(x,b)) for x in rr if x['choice'][a]!=x['choice'][b]]
 worst=sum(vote(x)-int(y!='NN') for x,y in dif);best=sum(int(x!='NN')-vote(y) for x,y in dif)
 return dict(main=count(vote),decisive=count(vote,lambda r:certain(code(r,a)) and certain(code(r,b))),panel1=count(lambda z:int(z[0]=='Y')),panel2=count(lambda z:int(z[1]=='Y')),different=len(dif),uncertain_range_net=[worst,best],possible_ambiguous=sum(not certain(x) or not certain(y) for x,y in dif),without_identical_legacy=count(vote,lambda r:not r['overlap_previous']),
   strict_pair=count(vote,lambda r:r['votes'].get('R')=='NN'),strict_pair_all_assessable=paired([r['outcomes'][a]*int(r['votes']['R']=='NN') for r in rr if 'R' in r['votes']],[r['outcomes'][b]*int(r['votes']['R']=='NN') for r in rr if 'R' in r['votes']]),length_delta=summarize([r['length'][r['choice'][a]]-r['length'][r['choice'][b]] for r in rr]))
def decompose(rows,model,k,way):
 rr=[x for x in rows if k in x['policy'][model]]
 def choice(t):return t['policy'][model][k][way]
 def k_votes(t):return t['votes'][k],t['votes']['B']
 def case(t):
  v,w=k_votes(t)
  return 'both' if vote(v) and vote(w) else 'alt_only' if vote(v) else 'B_only' if vote(w) else 'neither'
 def part(rs):
  swaps=[t for t in rs if choice(t)['choice']==k]
  def justified(t):return choice(t).get('proof_votes')=='YY'
  return dict(n=len(rs),states=tab([choice(x)['state'] for x in rs]),switch=len(swaps),supported=sum(justified(x) for x in swaps) if model=='M1' else None,pass_selected=sum(vote(x['votes'][choice(x)['choice']]) for x in rs),unsettled=sum(not all(map(certain,k_votes(t))) for t in rs))
 zswitch=[x for x in rr if choice(x)['choice']==k]
 switches=len(zswitch);g=sum(case(x)=='alt_only' for x in zswitch);l=sum(case(x)=='B_only' for x in zswitch)
 benefits=sum(case(x)=='alt_only' for x in rr);risk=sum(case(x)=='B_only' for x in rr)
 exact_both=[x for x in rr if all(map(certain,k_votes(x))) and case(x) in ('alt_only','B_only')]
 distance=lambda x: x['length'][k]-x['length']['B']
 yes=[x for x in rr if x['proposal'][model]['votes']=='YY' and x['proposal'][model]['usable']]
 no=[x for x in rr if x['proposal'][model]['votes']=='NN' and x['proposal'][model]['usable']]
 tests=[x for x in rr if case(x) in ('alt_only','B_only')]
 return dict(n=len(rr),definite_one_good=part(exact_both),one_good=part(tests),all=part(rr),by_status={s:part([x for x in rr if case(x)==s]) for s in ['both','alt_only','B_only','neither']},by_length={s:part([x for x in rr if f(distance(x))]) for s,f in [('longer',lambda d:d>0),('same',lambda d:d==0),('shorter',lambda d:d<0),('matched100',lambda d:abs(d)<=100)]},
 by_reference={t:dict(part=part(rs),delta=paired([vote(x['votes'][choice(x)['choice']]) for x in rs],[vote(x['votes'][x['policy'][model][k]['D']['choice']]) for x in rs])) for t,rs in [('good',yes),('poor',no)]},
 gain=g,loss=l,neutral=switches-g-l,opportunities=benefits,vulnerable=risk,opportunity_recovery_CI=p_int(benefits,g),loss_rate_CI=p_int(risk,l),audit=agreement([choice(t)['proof_votes'] for t in zswitch]) if model=='M1' else None,
 invalid=sum(t1 is None for x in rr if not choice(x)['fallback'] for t1 in choice(x)['codes']),calls=2*sum(not choice(x)['fallback'] for x in rr),fallback=sum(choice(x)['fallback'] for x in rr))

def method(rows,name):
 rr=[r for r in rows if name in r['choice']]
 q=[r for r in rr if 'R' in r['votes']]
 pick=lambda r:r['choice'][name]
 target=[r['votes'][pick(r)] for r in rr]
 return dict(n=len(rr),passed=sum(map(vote,target)),YY_NN_other=tab(['Y' if vote(x) else 'N' if x=='NN' else 'U' for x in target]),length=summarize([r['length'][pick(r)] for r in rr]),paired_proxy=dict(n=len(q),strict=sum(r['outcomes'][name] and r['votes']['R']=='NN' for r in q),both_sound=sum(r['outcomes'][name] and r['votes']['R']=='YY' for r in q),both_fail=sum(r['votes'][pick(r)]=='NN' and r['votes']['R']=='NN' for r in q)))
def diag(controls):
 result={}
 for m,data in controls.items():
  pos=[x for x in data.values() if x['expected']!=None];tie=[x for x in data.values() if x['expected']==None]
  def good(v):return v['state']==('both_abstain' if not v['expected'] else 'keep' if v['expected']=='B' else 'replace')
  n=sum(map(good,pos));t=sum(map(good,tie))
  result[m]=dict(discriminative=n,neutral=t,threshold_ok=n>=18 and t>=6,per_side={k:sum(good(x) for x in pos if x['expected']==k) for k in 'BH'},paired_counterfactual=sum(good(data[f'c{j}{k}0']) and good(data[f'c{j}{k}1']) for j in range(6) for k in 'nr'),states=tab([x['state'] for x in data.values()]),valid=sum(c!=None for x in data.values() for c in x['codes']))
 return result
def group(rows):
 assert len(rows)>0
 compare_list=['P-F','P-D','P-alwaysH','P-SP','P-Long','P-Short','alwaysH-F','D-F','D-alwaysH','SD-F','SP-F','SP-SD','alwaysS-F','FP-F','FD-F','FP-FD','FP-P','FD-D','Long-F','Short-F']
 names=sorted(set().union(*(set(x['choice']) for x in rows)))
 metrics={key:compare(rows,*key.split('-')) for key in compare_list}
 decomposition={name:decompose(rows,*keys) for name,keys in dict(P=('M1','H','P'),D=('M1','H','D'),SD=('M1','S','D'),SP=('M1','S','P'),FP=('Mf1','H','P'),FD=('Mf1','H','D')).items()}
 rates={k:1-v['invalid']/v['calls'] if v['calls'] else 0 for k,v in decomposition.items()}
 methods={name:method(rows,name) for name in names}
 xcap={u:sum(any(r['outcomes'].get(k,0) for k in ks) for r in rows) for u,ks in [('BH',['F','alwaysH']),('BS',['F','alwaysS']),('BHS',['F','alwaysH','alwaysS'])]}
 old=len([r for r in rows if 'archived' in r])
 reference={}
 for m in ['M1','Mf1']:
  rset=[r for r in rows if r['proposal'][m]['legal'] is not None]
  ans=[r['proposal'][m] for r in rset]
  q=[int(j['legal'] and j['votes']=='YY') for j in ans]
  reference[m]=dict(n=len(rows),legal_known=len(rset),used=sum(r['proposal'][m]['usable'] for r in rows),eligible=sum(x['legal'] for x in ans),pass_proposal=sum(q),pass_ignoring_char_limit=sum(x['complete'] and x['votes']=='YY' for x in ans),novel_good_over_BH=sum(c and not r['outcomes']['F'] and not r['outcomes']['alwaysH'] for c,r in zip(q,rset)),exact_duplicate=sum(len(j['same'])>0 for j in ans),paired_B=paired(q,[r['outcomes']['F'] for r in rset]))
 d=dict(n=len(rows),methods=methods,compares=metrics,decision_breakdown=decomposition,format_fraction=rates,review={k:agreement([r['votes'][k] for r in rows if k in r['votes']]) for k in 'BHSR'},oracle_reach=xcap,uniform_BH=(methods['F']['passed']+methods['alwaysH']['passed'])/2,reference_diagnostics=reference,length_delta=summarize([r['lengthgap'] for r in rows]),negative_source=tab([r['negative_source'] for r in rows]),any_prior_overlap=sum(bool(r['overlap_previous']) for r in rows),same_slot_D_P=tab([r['choice']['D']+r['choice']['P'] for r in rows]))
 if old:
  assert old==len(rows)
  d['repeat']={k:dict(n=old,oldpass=sum(r['archived'][k]=='YY' for r in rows),reconfirmed=sum(r['archived'][k]==r['votes'][k] for r in rows),flow=tab([r['archived'][k]+'→'+r['votes'][k] for r in rows])) for k in 'BH'}
 return d
def main():
 spec=protocol();d,mech,restricted=main_rows()
 z=diag(mech);panels={n:group([v for v in d.values() if v['panel']==n]) for n in ['old','extension']}
 e=panels['extension'];c=e['compares']
 sensitive=all(c[x]['main']['directional'] for x in ['P-F','P-D','P-alwaysH'])
 history=sensitive and bool(c['P-SP'] and c['P-SP']['main']['directional'])
 health=min(e['format_fraction'][t] for t in ['P','D'])>=.95 and z['M1']['threshold_ok']
 route='FORMAT_OR_MECHANICAL_LIMIT' if not health else 'HISTORY_SIGNAL_DEV_ONLY' if history and e['format_fraction']['SP']>=.95 else 'POLICY_SIGNAL_ONLY' if sensitive else 'NOT_ESTABLISHED'
 write(R/'rows.json',d)
 summary=dict(stage='DEVELOPMENT_ONLY',route=route,protocol=hfile(R/'protocol.json'),decisions=hfile(R/'choices.json'),rows=hfile(R/'rows.json'),primary_healthy=health,main_meets_all_statistics=sensitive,history_meets_all_statistics=history,fixture=z,panels=panels,post_inventory_safety_exclusions=restricted,n_retained=len(d),gpu_seconds=read(R/'resource-ledger.json')['seconds'],formal_training=0,external_api=0,program=hfile(Path(__file__)))
 write(R/'summary.json',summary)
 print(route,{k:v['n'] for k,v in panels.items()},z,{k:v['passed'] for k,v in e['methods'].items()})
if __name__=='__main__':main()
