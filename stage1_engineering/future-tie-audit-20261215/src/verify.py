"""Rederive votes and intervals without the private key, packet map or main analysis code."""
from pathlib import Path
import sys,math,collections,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_input import bind,R,read,h,put
lookup=bind(); p=read(R/'protocol.json'); posted=dict(line.split() for line in (R/'logs/returns.txt').read_text().splitlines())
marks=collections.defaultdict(str)
for group in p['panels']:
 for s in group:
  d=R/'review'/s;votes=read(d/'votes.json')
  assert h((d/'votes.json').read_bytes())==posted[s]==read(d/'receipt.json')['votes']
  for x in read(d/'packet.json'):
   i,k=lookup[h(x['prompt']),h(x['answer'])]
   marks[i,k]+=votes[x['id']][0]
rows=read(R/'rows.json');out=read(R/'summary.json');source=read(R/'checks/rows.json')
assert len(marks)==144 and len(rows)==72 and out['votes']==288 and out['rows']==h((R/'rows.json').read_bytes())
def cell(v):return v[0] if v in ('YY','NN') else 'X' if 'X' in v else 'U' if 'U' in v else 'S'
main={};series=[{},{}];lens={};withheld=[]
for i,v in rows.items():
 a,b=marks[i,'D1'],marks[i,'D2'];assert (a,b)==(v['D1'],v['D2']) and len(a)==len(b)==2
 assert v['pair']==cell(a)+cell(b)
 if 'X' in a+b:withheld.append(i);assert v['risk'];continue
 assert not v['risk']
 main[i]=cell(a)+cell(b)
 lens[i]=source[i]['L2']-source[i]['L1']
 assert lens[i]==v['delta']
 for k in (0,1):series[k][i]=a[k]+b[k]
assert sorted(withheld)==out['withdrawn']==sorted(read(R/'checks/restricted.json'))
def calc(table,stat):
 pairs=collections.Counter(table.values())
 assert pairs==stat['transition'] and stat['n']==len(table)
 for j,k in enumerate(['D1','D2']):assert collections.Counter(t[j] for t in table.values())==stat[k]
 assert pairs['YY']==stat['both_good'] and pairs['NN']==stat['both_fail']
 lo=hi=0
 for a,b in table.values():
  lo+=int(b=='Y')-int(a!='N');hi+=int(b!='N')-int(a=='Y')
 assert [lo,hi]==stat['net_completion_bounds']
 for kind in ['clear','confirmed']:
  xs=[(b=='Y')-(a=='Y') for a,b in table.values() if kind=='confirmed' or (a in 'YN' and b in 'YN')]
  n=len(xs);u=xs.count(1);v=xs.count(-1);m=u+v;f=stat[kind]
  assert (n,u,v,u-v,m)==tuple(f[z] for z in ('n','gain','loss','net','discordant'))
  if kind=='clear':assert n==stat['complete'] and len(table)-n==stat['uncertain']
  if not n:assert f['exact_p']==f['bootstrap95']==f['difference']==None;continue
  pr=sum(math.comb(m,j) for j in range(m+1) if abs(j*2-m)>=abs(u-v))/2**m
  assert f['exact_p']==pr and f['difference']==sum(xs)/n
  hist=collections.Counter()
  for a in range(n+1):
   for b in range(n-a+1):
    hist[a-b]+=math.comb(n,a)*math.comb(n-a,b)*(u**a)*(v**b)*((n-u-v)**(n-a-b))
  assert sum(hist.values())==n**n
  quant=[next(x/n for x in sorted(hist) if 1000*sum(amt for y,amt in hist.items() if y<=x)>=k*n**n) for k in (25,975)]
  assert f['bootstrap95']==quant
calc(main,out['main'])
for j in range(2):calc(series[j],out['panels'][j])
for label,r in out['groups'].items():
 calc({k:v for k,v in main.items() if ('near' if abs(lens[k])<=100 else 'longer_over100' if lens[k]>0 else 'shorter_over100')==label},r)
for group,f in out['lengths'].items():
 ids=[i for i,k in main.items() if group=='all' or group==k or (group=='other' and ('U' in k or 'S' in k))]
 seq=[lens[i] for i in ids]
 assert len(seq)==f['n']
 if seq:
  assert statistics.mean(seq)==f['mean_delta'] and statistics.median(seq)==f['median_delta']
  assert f['median_absolute']==statistics.median(abs(i) for i in seq)
  assert all(f['mean_D'+k]==statistics.mean(source[i]['L'+k] for i in ids) for k in '12')
  assert [sum(i>0 for i in seq),sum(i<0 for i in seq),sum(i==0 for i in seq),sum(abs(i)<=100 for i in seq)]==[f[k] for k in ('longer','shorter','equal','within100')]
z=dict(verified=True,blind_slots=288,source_triples=True,distinct_answers=144,n=len(main),withdrawn=sorted(withheld),source_hash_join=True,transition=collections.Counter(main.values()),matched_tables=6,tests_and_intervals=12,method='independent text join, binomial exact two tails, multinomial bootstrap counts',summary=h((R/'summary.json').read_bytes()),code=h(Path(__file__).read_bytes()))
put(R/'checks/recomputed.json',z);print(z)
