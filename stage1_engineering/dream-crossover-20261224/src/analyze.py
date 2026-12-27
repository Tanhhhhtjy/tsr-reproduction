"""Cross a fixed candidate change with a fixed change to two independent records. No model calls."""
import sys,pathlib,statistics
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from metric import *
from rank import judge,gates,test
def med(v):
 a=list(v)
 return dict(lo=min(a),med=statistics.median(a),hi=max(a))
def signature(x):
 return dict(correct=sum(x)==2,singles=sum(x))
def compare(rows,other):
 tab=collections.Counter()
 for r in rows:
  tab[('1'if r['joint']else '0')+('1'if r[other]['correct']else '0')]+=1
 assert sum(tab.values())==len(rows)
 return {key:tab[key]for key in ['11','10','01','00']}
def group(rows):
 n=len(rows);assert n>=1
 tot=lambda k:sum(x[k]for x in rows)
 roles=collections.Counter(z['role'] for z in rows)
 res=dict(n=n,role={k:roles[k]for k in ['correct','reversed','A','B','tie','unreadable']},**{k:tot(k)for k in ['joint','up','down','zero','a_move','b_move','both_move','good_a','good_b','readable']})
 res.update(singles=tot('good_a')+tot('good_b'),wrong_both=sum(not(r['good_a'] or r['good_b'])for r in rows),
            signal=med(x['signal']for x in rows),common=med(x['common']for x in rows),bias=med(x['bias']for x in rows),
            abs_bias=med(abs(x['bias'])for x in rows),abs_signal=med(abs(x['signal'])for x in rows),abs_common=med(abs(x['common'])for x in rows),
            low_margin=min(abs(r[k])for r in rows for k in ['first','second']),
            common_exceeds=sum(abs(r['common'])>abs(r['signal'])for r in rows),
            fixed_exceeds=sum(abs(r['bias'])>abs(r['signal'])for r in rows),
            up_no_joint=tot('up')-tot('joint'),
            one_moved_right=sum(r['a_move']!=r['b_move']for r in rows),
            both_move_no_joint=sum(int(r['both_move'] and not r['joint']) for r in rows),
            a_only_misleading=sum(int(r['a_move'] and not r['up']) for r in rows))
 for name in ['menu','question']:
  m=compare(rows,name)
  res[name]=dict(joint=m['01']+m['11'],singles=sum(r[name]['singles']for r in rows),table=m)
 for k in ['pass_q','fail_q']:
  res[k]=sum(int(r['branch'][k]['joint'])for r in rows)
 assert res['joint']==roles['correct']and res['singles']<=tot('readable')
 return res
def run():
 fixed=protocol();assert test()==850
 end=read('checks/crossover-end.json')
 pin=sha(R/'protocol.json')
 assert end['finished']=='D' and end['runtime']['protocol']==pin and end['seals']==dict(D=sha(R/'checks/D-seal.json'))
 e=read('checks/D-seal.json')
 assert e['directions']==256 and e['uid_count']==128 and e['protocol']==pin and e['layout']==sha(R/'inputs/D.json')and e['witness']==sha(R/'checks/D-witness.json')
 w=read('checks/D-witness.json');assert w['ok']and w['full']==sha(R/'checks/D-direct.npy')
 for k,v in read('checks/D-binding.json')['origins'].items():bind(P/k,v)
 groupids=read('private/D.json');lst=read('inputs/D.json');scores={}
 codes=fixed['definition']['codes']
 for fn,h in e['files'].items():
  b=read(fn)
  assert h==sha(R/fn) and b['layout']==e['layout']and b['stage']=='D'and sorted(b['uids'])==sorted(b['rows'])
  assert b['tokens']==sum(len(lst[j]['pre'])+sum(map(len,lst[j]['tail']))for j in b['uids'])
  for uid in b['uids']:
   f=R/'raw/D'/f'{uid}.npy'
   assert uid not in scores and sha(f)==b['rows'][uid]
   scores[uid]=pair(np.load(f,allow_pickle=False),codes)
 assert set(scores)==set(groupids)==set(lst) and len(scores)==128
 save('checks/pairs.json',scores)
 uq=old(U,'checks/pairs.json')['B'];struct=old(U,'checks/structure.json')['B']
 bridge=old(U,'checks/bridge.json')['rows'];items=old(X,'inputs/questions.json')
 index=collections.defaultdict(dict)
 for uid,s in groupids.items():
  n=s['key'];j=s['world'];prev=s['previous']
  assert prev==struct[n]['uids'][j] and j not in index[n]
  assert digest(items[n]['questions'][j])==bridge[n][j]['q_sha']
  index[n][j]=(prev,uid)
 assert set(index)==set(items)==set(bridge)==set(struct)
 report={};assert len(index)==64
 for k in sorted(index):
  r=index[k];assert set(r)=={'A','B'}
  four=[pairset[pid]for j in 'AB'for pid,pairset in zip(r[j],(uq,scores))]
  v=judge(*four)
  if v['readable']==2:assert (v['signal']>abs(v['bias']))==bool(v['joint'])
  family=k.split('-')[0]
  typ='math' if family in ('add','remain')else 'rule'
  branch={};oldviews=bridge[k]
  for field,y in [('pass_q',1),('fail_q',-1)]:
   sol=judge(*[dict(s=y*x[field]['L'],valid=x[field]['valid'])for x in four])
   branch[field]={a:sol[a]for a in ['first','second','joint']}
  menu=signature([oldviews[t]['menu_right']for t in 'AB'])
  question=signature([oldviews['A']['raw_A_minus_B']>0,oldviews['B']['raw_A_minus_B']<0])
  v.update(ids=r,family=family,domain=typ,order='first'if struct[k]['relevant_first']else 'last',menu=menu,question=question,branch=branch,
    s=[x['s']for x in four],valid=[x['valid']for x in four],query_logits=[oldviews[t]['raw_A_minus_B']for t in 'AB'],simultaneous=[oldviews[t]['menu_margin']for t in 'AB'])
  report[k]=v
 agg={'all':group(list(report.values()))}
 for field,classes in [('family',['add','remain','update','qualify']),('domain',['math','rule']),('order',['first','last'])]:
  for t in classes:agg[t]=group([r for r in report.values()if r[field]==t])
 for a in ['math','rule']:
  for b in ['first','last']:
   agg[a+'-'+b]=group([r for r in report.values()if r['domain']==a and r['order']==b])
 assert agg['all']['menu']['joint']==27 and agg['all']['menu']['singles']==86
 first=basic(scores)
 first.update(pass_yes=sum(x['pass_q']['first']=='Y'for x in scores.values()),fail_no=sum(x['fail_q']['first']=='N'for x in scores.values()),mass=med(x[field]['Z']for x in scores.values()for field in ['pass_q','fail_q']))
 view=save('checks/comparison.json',report)
 gate=gates(agg['math'],agg['rule'])
 save('checks/gate.json',dict(authorization='controls_only',protocol=pin,files=dict(comparison=view,batch_seal=end['seals']['D'],score=sha(R/'checks/pairs.json')),readout=first,groups=agg,decision=gate))
 print('analysis',first,gate)
 for groupname,g in agg.items():
  print(groupname,g['n'],g['readable'],g['singles'],list(g['role'].values()),g['up'],g['both_move'],g['menu']['table'],g['question']['table'])
if __name__=='__main__':run()
