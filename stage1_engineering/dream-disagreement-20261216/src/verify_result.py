"""Alternate ballot join by raw prompt+answer content; independent parse/decision and joint distribution enumeration."""
import os,sys,math,itertools,collections,re,functools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_inputs import *
from check_ballots import blinds
@functools.lru_cache(None)
def check_stats(n,p,m):
 from math import comb
 assert p+m<=n
 b=collections.Counter()
 for j in range(n+1):
  if p==0 and j>0:continue
  for k in range(n+1-j):
   if m==0 and k>0:continue
   b[j-k]+=comb(n,k)*comb(n-k,j)*(p**j)*(m**k)*((n-p-m)**(n-k-j))
 assert sum(b.values())==n**n
 ci=[];acc=0
 for j in sorted(b):
  old=acc;acc+=b[j]
  for cutoff in (25,975):
   if old*1000<n**n*cutoff<=acc*1000:ci.append(j*100/n)
 prob=sum(comb(p+m,z) for z in range(p+m+1) if abs(2*z-(p+m))>=abs(p-m))/2**(p+m)
 return ci,prob
def scored(k,s):
 vals=collections.Counter()
 if s is None:return
 a=s['target'];b=s['reference'];g=s['gain'];l=s['loss'];n=s['n']
 lo,p=check_stats(n,g,l)
 assert a-b==g-l==s['net'] and n-g-l==s['unchanged']
 assert lo==s['ci'] and p==s['two_sided'] and (p<=.05 and lo[0]>0)==s['directional'],(k,lo,p,s)
def lookup(group):
 pack=data('checks/'+group+'-pack.json')
 by=collections.defaultdict(str)
 for team in pack['teams']:
  for n in team:
   p=Path('review')/n;v=data(p/'votes.json')
   for item in data(p/'packet.json'):
    k=h(item['prompt']),h(item['answer'])
    by[k]+=v[item['id']][0]
 assert all(len(x)==2 for x in by.values())
 return by
def read_label(x):
 if x['finish']!='stop':return
 text=x['text'].strip().lower()
 allmatches=list(re.finditer('verdict\\s*:\\s*(first|second|neither)',text))
 if len(allmatches)!=1:return
 m=allmatches[0]
 if text[m.end():] not in ('','.','!') or not re.search(r'.+[ \t]*\n\s*$',text[:m.start()],re.S) or not text[:m.start()].strip():return
 return m[1].upper()
def judge(v1,v2):
 m,n=read_label(v1),read_label(v2)
 if None in (m,n):v='invalid'
 elif m==n:v='both_abstain' if n=='NEITHER' else 'position'
 elif 'NEITHER' in (m,n):v='partial'
 elif m=='SECOND':v='replace'
 else:v='keep'
 return v,[m,n]
def locate(rows,rr):
 for x in rr:
  if x in rows:assert rr[x]==rows[x]
def full():
 table=data('rows.json');summary=data('summary.json');roll=data('robustness.json')
 assert summary['rows']==roll['rows']==hs('rows.json') and hs('choices.json')==summary['decisions']==data('checks/locked.json')['choices']
 member=data('private/initial.json')
 original=data('checks/intake.json')
 marks=lookup('candidate');draft=lookup('scratch')
 rates={'candidate':marks,'scratch':draft}
 proof={} if not (R/'checks/proof-pack.json').exists() else lookup('proof')
 withhold=set(data('checks/final-veto.json')['topics']+data('checks/scratch-preexcluded.json'))
 for s in ('candidate','scratch','proof'):
  if (R/'checks'/(s+'-pack.json')).exists():withhold.update(blinds(s)[1])
 assert set(table)==set(member)-withhold and sorted(withhold)==summary['post_inventory_safety_exclusions']
 expected=collections.defaultdict(dict);decisions=data('choices.json')
 ballots={}
 for i in table:
  r=member[i];z=table[i];assert h(r['q'])==z['q'] and z['panel']==original[i]['panel']
  ballots[i]={k:marks[h(r['q']),h(t)] for k,t in r.items() if k!='q'}
  assert ballots[i]==z['votes']
  expected[i]=dict(F='B',alwaysH='H',Long='H' if len(r['H'])>len(r['B']) else 'B',Short='H' if len(r['H'])<len(r['B']) else 'B')
  if 'S' in r:expected[i]['alwaysS']='S'
 verify_count=0;audit_count=0
 evidence=data('private/proof-items.json')
 for tag,model in (('','M1'),('F','Mf1')):
  plain={x['id']:x for x in data('raw/scratch'+tag+'.json')['rows']}
  verdict={(x['id'],x['slot']):x for x in data('raw/verify'+tag+'.json')['rows']}
  for i,r in table.items():
   q=member[i]['q'];d=plain[i];s=d['text']
   assert r['proposal'][model]['votes']==draft.get((h(q),h(s)),'')
   assert r['proposal'][model]['usable']==(d['finish']=='stop' and bool(s.strip()) and not re.search(r'<<<|>>>|<\||\|>|\x00',s))
   for k in ('H','S') if 'S' in member[i] and not tag else ('H',):
    for way in 'DP':
     first=way if (i,way+'B'+k) in verdict else 'D'
     a,b=[verdict[i,first+phase] for phase in ['B'+k,k+'B']]
     state,codes=judge(a,b)
     x=r['policy'][model][k][way];saved=decisions[i][model][k][way]
     assert all(x[key]==val for key,val in saved.items())
     assert x['codes']==codes and x['state']==state and x['reference']==[h(a['text']),h(b['text'])] and x['fallback']==(way!=first)
     alt=k if state=='replace' else 'B'
     assert x['choice']==alt
     expected[i][('S' if k=='S' else tag)+way]=alt;verify_count+=1
     if alt!=k or tag:continue
     e=evidence[i][x['proof']]['answer']
     l=e.index('Submission L\n<<<');offset=e.index('Submission R\n<<<');t=e.index('Selected side: ')
     lhs=e[l+len('Submission L\n<<<'):offset-4]
     rhs=e[offset+len('Submission R\n<<<'):t-4]
     chosen=e[t+len('Selected side: ')]
     assert chosen in ('L','R') and (lhs,rhs)==(member[i][k],member[i]['B']) if chosen=='L' else (rhs,lhs)==(member[i][k],member[i]['B'])
     for label,c0 in [('R then L' if chosen=='L' else 'L then R',a),('L then R' if chosen=='L' else 'R then L',b)]:
      assert ('Assessment for '+label+'\n<<<'+c0['text']+'>>>') in e
     assert proof[h(q),h(e)]==x['proof_votes'];audit_count+=1
  fixtures=data('inputs/mechanical.json');mat=data('checks/mechanical-decisions.json')[model]
  m=collections.Counter()
  for i,v in fixtures.items():
   action,cs=judge(verdict[i,'DBH'],verdict[i,'DHB'])
   assert mat[i]['state']==action and cs==mat[i]['codes']
   m['valid']+=2-cs.count(None)
   if v['correct'] is None:m['neutral']+=int(cs==['NEITHER','NEITHER'])
   else:m['discriminative']+=int(cs==(['FIRST','SECOND'] if v['correct']=='B' else ['SECOND','FIRST']))
  assert all(n==summary['fixture'][model][k] for k,n in m.items())
 for i in table:
  assert table[i]['choice']==expected[i]
  assert table[i]['outcomes']=={k:int(ballots[i][v]=='YY') for k,v in expected[i].items()}
 cnt=0
 for cohort,res in summary['panels'].items():
  ids=[i for i in table if table[i]['panel']==cohort];assert res['n']==len(ids)
  def code(i,k):return ballots[i][expected[i][k]]
  for label,w in res['methods'].items():
   eligible=[i for i in ids if label in expected[i]]
   assert w['n']==len(eligible) and sum(code(i,label)=='YY' for i in eligible)==w['passed']
   assert w['paired_proxy']['strict']==sum(code(i,label)=='YY' and ballots[i].get('R')=='NN' for i in eligible)
  for pair,r in res['compares'].items():
   x,y=pair.split('-');keys=[i for i in ids if x in expected[i] and y in expected[i]]
   if not r:assert not keys;continue
   for mode in ['main','panel1','panel2','decisive','without_identical_legacy','strict_pair','strict_pair_all_assessable']:
    use=[i for i in keys if (mode!='decisive' or all(code(i,c) in ['YY','NN'] for c in [x,y])) and (mode!='without_identical_legacy' or not table[i]['overlap_previous']) and (mode!='strict_pair' or ballots[i].get('R')=='NN') and (mode!='strict_pair_all_assessable' or 'R' in ballots[i])]
    def yflag(i,l):
     v=code(i,l)
     if mode.startswith('panel'):return int(v[int(mode[-1])-1]=='Y')
     return int(v=='YY' and (mode!='strict_pair_all_assessable' or ballots[i]['R']=='NN'))
    dif=[yflag(i,x)-yflag(i,y) for i in use];u=r[mode]
    if not use:assert u is None;continue
    assert (len(dif),dif.count(1),dif.count(-1),sum(yflag(i,x) for i in use))==(u['n'],u['gain'],u['loss'],u['target'])
    scored((mode,pair),u);cnt+=1
  for k in ['D','P','FD','FP']:
   alt=roll['panels'][cohort]['permutation'][k]
   gains=res['compares'][k+'-F']['main']['net']
   for z in alt.values():
    assert z['scores']==gains
    assert sum(z['random_net'].values())==math.prod(math.comb(v['n'],v['moved']) for v in z['counts'].values())
    assert abs(z['mu']-sum(v['expected'] for v in z['counts'].values()))<1.e-10
 e=summary['panels']['extension'];v=summary['fixture']['M1']
 ok=(v['discriminative']>=18 and v['neutral']>=6 and min(e['format_fraction'][x] for x in 'DP')>=.95)
 status=[e['compares'][key]['main']['directional'] for key in ('P-F','P-D','P-alwaysH','P-SP')]
 route='FORMAT_OR_MECHANICAL_LIMIT' if not ok else 'NOT_ESTABLISHED' if not all(status[:3]) else 'HISTORY_SIGNAL_DEV_ONLY' if status[-1] and e['format_fraction']['SP']>=.95 else 'POLICY_SIGNAL_ONLY'
 assert route==summary['route']
 o=dict(passed=True,program=hs('src/verify_result.py'),physical=[hs('checks/'+stage+'-recomputed.json') for stage in cfg['tasks']],n=len(table),veto=len(withhold),all_decisions=verify_count,swap_evidence=audit_count,paired_stats=cnt,route=route,primary=hs('summary.json'),explanatory=hs('robustness.json'),method='raw unlabelled string join independent of private assignment map; cross checked against both votes and private mapping. Alternative parse and direct 3-cell multinomial summation for paired bootstrap plus tie-symmetric exact sign tail.')
 record('checks/independent.json',o)
 print(o)
if __name__=='__main__':full()

