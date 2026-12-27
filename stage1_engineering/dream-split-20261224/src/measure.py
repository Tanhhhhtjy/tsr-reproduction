import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Apply only to a sealed anonymous selection. Keep audit and operational estimands apart."""
from readout import route,mc
from collections import Counter,defaultdict
from itertools import combinations,product
def frac_interval(a):
 trans=Counter({0:1})
 for i in range(8):
  xs=[v for k,v in a if k==i]
  assert len(xs)==4
  sub=Counter(map(sum,product(xs,repeat=4)))
  ans=Counter()
  for x,n in trans.items():
   for y,m in sub.items():ans[x+y]+=n*m
  trans=ans
 assert sum(trans.values())==2**64
 def q(num):
  z=0
  for x in sorted(trans):
   z+=trans[x]
   if z*40>=num*2**64:return x
 assert sum(k*v for k,v in trans.items())==sum(v for _,v in a)*2**64
 return dict(total=sum(v for _,v in a),lo=q(1),hi=q(39))
def compare(before,after):
 n=len(before)
 assert len(after)==n
 tabs=Counter((int(x),int(y)) for x,y in zip(before,after))
 g=tabs[0,1];l=tabs[1,0]
 return dict(n=n,joint=sum(before),split=sum(after),gained=g,lost=l,both=tabs[1,1],neither=tabs[0,0],net=g-l)
def modes(t):
 return dict(Counter(v for u in t for v in u))
def score():
 doc=protocol()
 assert sha(A/'READBACK.md')=='c015138b55dec705a32560db306eb995a41b1d0c4df9d71a7cd2d615c45580bc'
 for k in ['outputs','picks']:
  assert read('checks/pick-seal.json')[k]==sha(R/('raw/outputs.json'if k=='outputs'else 'checks/picks.json'))
 judged=read('checks/picks.json');assert len(judged)==128
 match={r['combined']:r for r in judged}
 roots=read('private/cross.json')
 raw=read('raw/outputs.json')
 answers={r['uid']:r for r in raw['rows']}
 jobs=read('inputs/jobs.json')
 all_terms=['Count','Color']
 arms=['joint','split']
 flat=[];groups=[]
 sdiff=defaultdict(Counter);termmap={}
 for root in roots:
  group=root['source'];names=root['order'];op=root['op'];rule=root['rule']
  stratum=4*(op=='addition')+2*(rule=='band')+(names[0]=='Color')
  here=[];occ=defaultdict(list);singles=set()
  for w in root['worlds']:
   pk=match[w['combined']];assert pk['source']==group
   item=dict(group=group,view=w['combined'],label=w['index'],op=op,rule=rule,first=names[0],stratum=stratum)
   for arm in arms:
    q=pk[arm]
    right={k:int(q['pred'][k]==w['truth'][k])for k in all_terms}
    flag=int(q['index']==w['index'])
    assert flag==int(all(right.values()))
    c='invalid' if not q['readable'] else 'correct' if flag else 'only-count' if right['Count'] else 'only-color' if right['Color'] else 'both-wrong'
    item[arm]=dict(**right,passed=flag,read=int(q['readable']),category=c,unmatched=int(q['readable'] and q['index']==None),pick=q['index'],labelled=int(all(z=='labeled'for z in q['modes'])),pred=q['pred'])
   for k in all_terms:
    kid=w['split'][k]
    val=dict(kind=k,correct=item['split'][k],prediction=item['split']['pred'][k],group=group)
    assert termmap.setdefault(kid,val)==val
    occ[kid].append((pk['joint']['pred'][k],item['joint'][k]))
    singles.add(kid)
   item['only_split_count']=item['split']['Count']*item['joint']['Color']
   item['only_split_color']=item['joint']['Count']*item['split']['Color']
   here.append(item);flat.append(item)
  assert len(singles)==4 and all(len(z)==2 for z in occ.values())
  local_success=[]
  for kid,values in occ.items():
   (v,r),(u,s)=values
   delta=sdiff[termmap[kid]['kind']]
   delta['n']+=1
   delta['invalid' if v is None or u is None else 'both' if r+s==2 else 'once' if r+s==1 else 'neither']+=1
   delta['switch_valid']+=int(v!=None and u!=None and v!=u)
   local_success.append(r+s)
  cells=[t['truth'] for t in root['worlds']]
  diag=[here[i]['joint']['passed']*here[j]['joint']['passed'] for i,j in combinations(range(4),2)if all(cells[i][k]!=cells[j][k]for k in all_terms)]
  assert len(diag)==2
  rootout=dict(group=group,op=op,rule=rule,first=names[0],stratum=stratum,diag_num2=sum(diag),ind_num16=math.prod(local_success))
  for arm in arms:
   rr={k:sum(r[arm][k]for r in here)for k in ['passed','Count','Color','read']}
   rr['perfect']=int(rr['passed']==4)
   rr['failure']='ok'if rr['perfect'] else 'invalid' if rr['read']<4 else '+'.join(k for k in all_terms if rr[k]!=4)
   rootout[arm]=rr
  for k in ('only_split_count','only_split_color'):rootout[k]=int(all(t[k] for t in here))
  rootout['transition']=['neither','split-only','joint-only','both'][rootout['joint']['perfect']*2+rootout['split']['perfect']]
  groups.append(rootout)
 assert len(groups)==32 and len(termmap)==128 and len(flat)==128
 def tally(rs,k='perfect'):return compare(*[[r[arm][k]for r in rs]for arm in arms])
 top=tally(groups);top['exact_p']=mc(top['gained'],top['lost'])
 ranks=tally(flat,'passed');multi={k:tally(flat,k) for k in all_terms}
 panels={name:{v:dict(source=tally([r for r in groups if r[name]==v]),views=tally([r for r in flat if r[name]==v],'passed'))for v in sorted(set(r[name]for r in groups))}for name in ('first','op','rule','stratum')}
 pairs={s:dict(Counter(r[arm]['failure']for r in groups if r['transition']==s))for s,arm in [('split-only','joint'),('joint-only','split')]}
 for arm in arms:pairs[arm]=dict(Counter(r[arm]['failure']for r in groups))
 stats={};sp_onsite={}
 for arm in arms:
  ids=[i for i,x in jobs.items() if x['cap']==(64 if arm=='split'else 128)]
  rows=[answers[x]for x in ids]
  assert len(rows)==128
  outs=sorted(len(x['gen'])for x in rows)
  stats[arm]=dict(n=128,readable=sum(z[arm]['read']for z in flat),labelled=sum(z[arm]['labelled']for z in flat),no_match=sum(z[arm]['unmatched']for z in flat),outcomes=dict(Counter(z[arm]['category']for z in flat)),caps=sum(z['finish']=='length'for z in rows),raw_calls=128,inputs=sum(len(jobs[i]['ids'])for i in ids),gen_tokens=sum(outs),gen_if_no_reuse=sum(outs)*(1+(arm=='split')),p50=(outs[63]+outs[64])/2,p95=outs[121],longest=outs[-1])
  if raw.get('receipts'):
   stats[arm]['batch_seconds']=sum(read(k)['sec'] for k in raw['receipts'] if read(k)['cap']==(64 if arm=='split'else 128))
 for k in all_terms:
  z=[v for v in termmap.values()if v['kind']==k]
  sp_onsite[k]=dict(n=len(z),ok=sum(v['correct']for v in z),read=sum(v['prediction']!=None for v in z))
 def ci(fn,scale):
  x=frac_interval([(r['stratum'],fn(r))for r in groups])
  return dict(**x,scale=scale,delta_points=[v/scale*100 for v in [x['lo'],x['total'],x['hi']]])
 uncert={k:ci(lambda r:r['split'][k]-r['joint'][k],32 if k=='perfect'else 128)for k in ['perfect','passed','Count','Color']}
 uncert.update(diag=ci(lambda r:2*r['split']['perfect']-r['diag_num2'],64),product=ci(lambda r:16*r['split']['perfect']-r['ind_num16'],512))
 equalized=dict(diag=sum(r['diag_num2']for r in groups)/2,independent=sum(r['ind_num16']for r in groups)/16,
             count_only=sum(r['only_split_count']for r in groups),color_only=sum(r['only_split_color']for r in groups))
 call=route(stats['joint']['readable'],stats['split']['readable'],top['gained'],top['lost'],top['split'])
 gh=save('checks/by-source.json',groups);vh=save('checks/by-state.json',flat)
 out=dict(route=call,predeclared=doc['rank'],by_source=top,by_world=ranks,terms=multi,unique=sp_onsite,same_item_in_joint=sdiff,diagnostic_only=equalized,transitions=pairs,arms=stats,slices=panels,
       intervals=uncert,versions=dict(protocol=sha(R/'protocol.json'),raw=sha(R/'raw/outputs.json'),blind_selection=sha(R/'checks/picks.json'),group=gh,view=vh,design=sha(A/'READBACK.md'),readback=sha(Path(__file__))),hardware=raw['runtime'],api=0,training=0)
 print(save('results.json',out),call)
 print(top,ranks,stats,equalized,multi,pairs,sdiff)
if __name__=='__main__':score()
