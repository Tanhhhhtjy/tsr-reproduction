from pathlib import Path
import sys,collections,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from choose import *
from fractions import Fraction as F
x=get(R/'choices.json');assert h((R/'choices.json').read_bytes())==(R/'logs/choices.log').read_text().split()[-1]
m=get(T/'rows.json');roles=get(O/'rows.json');source=get(D/'rows.json')
meta=get(T/'checks/rows.json');old=get(D/'private/frame.json')
A={r['id']:r for r in get(D/'raw/base.json')['rows'] if r['id'] in x and r['slot']=='A'}
sl=get(O/'checks/slots.json');lookup={v['sha256']:k for k,v in sl.items()};pool=collections.defaultdict(dict)
for n in get(O/'protocol.json')['teams'][1]:
 for r in get(O/'review'/n/'packet.json'):
  idx=next((i for i in x if x[i]['question']==h(r['prompt'])),None)
  if not idx:continue
  k=next(k for k in roles[idx]['marks'] if h(r['answer'])==sl[k]['sha256'])
  pool[idx][k]=r['answer']
def bags(t):
 a=re.sub('[^a-z0-9]+',' ',t.casefold()).split()
 return {(a[z-1],a[z]) for z in range(1,len(a))}
def strength(i,t):
 excluded=bags(old[i]['q']);u=bags(A[i]['text'])-excluded;v=bags(t)-excluded
 return F(len(u)+len(v)-len(u^v),len(u)+len(v) or 1)
r={};w={};zsum=F();distribution=[F(1)]
for i,d in x.items():
 assert d['question']==meta[i]['q'] and h(A[i]['text'])==d['A']
 candidates={'D1':old[i]['C'],'D2':old[i]['B'],**pool[i]}
 z={k:strength(i,t) for k,t in candidates.items()}
 assert {k:F(v) for k,v in d['overlap'].items()}==z
 pick='D1' if z['D1']>z['D2'] else 'D2';assert pick==d['two']
 r[i]=dict(D1=m[i]['D1']=='YY',D2=m[i]['D2']=='YY',pick=pick,pass_pick=m[i][pick]=='YY',A=source[i]['A']['qualified'],which=m[i]['pair'],same=d['equality'])
 if i not in roles:continue
 assert m[i]['pair']=='NN' and not roles[i]['risk'] and set(pool[i])==set(roles[i]['marks'])
 ordered=[]
 for role,side,dj in [('future','D2','B'),('chosen','D1','C')]:
  seq=[(old[i][dj+'_slot'],side)]+[(min(sl[k]['slots'][role]),k) for k in pool[i] if role in sl[k]['slots']]
  ordered.extend(p[1] for p in sorted(seq))
 choice=max(ordered,key=lambda k:z[k])
 assert choice==d['expanded']
 count=sum(v=='YY' for v in roles[i]['marks'].values());chance=F(count,len(candidates));zsum+=chance
 distribution=[p*(1-chance)+q*chance for p,q in zip(distribution+[F(0)],[F(0)]+distribution)]
 w[i]=dict(n=len(candidates),available=count,hit=roles[i]['marks'].get(choice)=='YY',A=r[i]['A'],selected_other=choice not in ('D1','D2'))
assert len(w)==33 and sum(distribution)==1
def tab(v):
 return dict(n=len(v),m1=sum(j['D1'] for j in v),mf1=sum(j['D2'] for j in v),pick=sum(j['pass_pick'] for j in v),random=str(sum((F(j['D1']+j['D2'],2) for j in v),F(0))),ties=sum(j['same'] for j in v),chose_D2=sum(j['pick']=='D2' for j in v),ref_good=sum(j['A'] for j in v))
mixed=[q for q in r.values() if q['D1']!=q['D2']]
hit=sum(v['hit'] for v in w.values());perc=sum(v['pass_pick'] for v in mixed)
d=dict(n=len(x),all=tab(list(r.values())),only_one=tab(mixed),only_one_good_A=tab([q for q in mixed if q['A']]),only_one_bad_A=tab([q for q in mixed if not q['A']]),exact_ref_repetition=sum(d['exact'] for d in x.values()),mixed_onesided_coin_tail=sum(math.comb(len(mixed),k) for k in range(perc,len(mixed)+1))/2**len(mixed),expanded=dict(n=len(w),options=sum(v['n'] for v in w.values()),chose_other=sum(v['selected_other'] for v in w.values()),any_good=sum(v['available']>0 for v in w.values()),hits=hit,random=str(zsum),random_mean=float(zsum),upper_tail_uniform=float(sum(distribution[hit:])),ref_good=sum(v['A'] for v in w.values()),hits_ref_bad=sum(v['hit'] and not v['A'] for v in w.values())),scope='posthoc lexical control: opportunity subset fully graded for max scores only',inputs=h((R/'choices.json').read_bytes()),verified=True)
save(R/'checks/rows.json',dict(binary=r,expanded=w));save(R/'summary.json',d);print(d)
