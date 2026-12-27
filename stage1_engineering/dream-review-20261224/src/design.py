"""Design-only exact multinomial probabilities + fixtures using abstract binary values.
No experimental items, sampling, model inputs, or scoring of old responses."""
from math import comb
from itertools import product,permutations
from fractions import Fraction
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from source import *
get(HOME/'analysis'/HERE.name/'DESIGN_BOUNDARY.md','e6ad89be9a96f9d273d09627808d046a8bb95692cab3a6367d62ce41e7667331')
SUM['disagreement-20261216']='9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26'
ledger=old('disagreement-20261216','resource-ledger.json')
recount=old('disagreement-20261216','checks/scratch-recomputed.json')
origin,=[row for row in ledger['leases'] if row['arm']=='scratch']
assert origin['rc']==0 and origin['sha256']==recount['sha'] and recount['n']==199
# The answer dictionary is accessible to the fixed literal matcher, not to the solver.
W=list(product((0,1),repeat=2))
def pick(answers,value):
 matches=[i for i,r in enumerate(answers) if value==r]
 return matches[0] if len(matches)==1 else None
def test_case(answers,returned):
 assert len(answers)==4 and len(set(answers))==4 and len(returned)==4
 return sum(pick(answers,ret)==answers.index(truth)for ret,truth in zip(returned,W))
def one_sided(a,b):
 return Fraction(sum(comb(a+b,k) for k in range(a,a+b+1)),2**(a+b))
def criterion(start,up,loss):
 assert 0<=start<=32 and min(up,loss)>=0 and start+up+loss<=32
 if start+up<22:return 'BELOW_PRACTICAL_FLOOR'
 if up<=loss or one_sided(up,loss)>Fraction(1,20):return 'GAIN_NOT_ESTABLISHED'
 return 'REVIEW_ONLY'
def tests():
 for answers in permutations(W):
  assert test_case(answers,W)==4
  assert test_case(answers,[None]+W[1:])==3
  for pred in answers:assert test_case(answers,[pred]*4)==1
  for bit in [0,1]:
   # All functions of one observation, including abstention.
   for r,s in product([None]+W,repeat=2):
    assert test_case(answers,[(r,s)[x[bit]]for x in W])<=2
 assert pick([(0,0),(0,0)],(0,0))==None and pick(W,(0,None))==None
 assert not any(criterion(i,0,0)=='REVIEW_ONLY' for i in range(33))
 assert criterion(17,5,0)=='REVIEW_ONLY' and criterion(16,5,0)=='BELOW_PRACTICAL_FLOOR'
 assert criterion(18,4,0)=='GAIN_NOT_ESTABLISHED' and criterion(16,6,1)=='GAIN_NOT_ESTABLISHED'
 assert criterion(15,7,1)=='REVIEW_ONLY'
 assert one_sided(5,0)==Fraction(1,32) and one_sided(4,0)==Fraction(1,16)
def exact(v):
 assert sum(v)==100
 n=32;a,b,c,d=v
 freq={s:0 for s in ('BELOW_PRACTICAL_FLOOR','GAIN_NOT_ESTABLISHED','REVIEW_ONLY')}
 for u in range(n+1):
  for l in range(n-u+1):
   k=n-u-l
   gross=comb(n,u)*comb(n-u,l)*b**u*c**l
   for i in range(k+1):
    freq[criterion(i,u,l)]+=gross*comb(k,i)*a**i*d**(k-i)
 assert sum(freq.values())==100**n
 # Independent dynamic programming, integer joint PGF. Test via the binomial CDF.
 from collections import defaultdict
 cells={(0,0,0):1}
 for _ in range(n):
  out=defaultdict(int)
  for (x,w,y),p in cells.items():
   out[x+1,w,y]+=a*p;out[x+1,w+1,y]+=b*p;out[x,w,y+1]+=c*p;out[x,w,y]+=d*p
  cells=out
 assert sum(cells.values())==100**n
 p2=0
 for (x,w,y),mass in cells.items():
  if x>=22 and w>y and 20*sum(comb(w+y,j)for j in range(y+1))<=2**(w+y):p2+=mass
 assert freq['REVIEW_ONLY']==p2
 return dict(assumed_pct=v,source_level_marginals_pct=dict(split=a+b,together=a+c),conditional_on_readable={k:t/100**n for k,t in freq.items()},exact_numerator=p2,denominator=100**n)
tests()
table=[exact(v)for v in [(60,10,10,20),(55,20,10,15),(50,30,5,15),(45,40,5,10)]]
gate={str(i):min((w for w in range(33-i) if w>i and one_sided(w,i)<=Fraction(1,20)),default=None) for i in range(33)}
cost=dict(worlds=4,sources=32,combined_inputs=32*4,split_inputs=2*32*2,distinct_inputs=256,output_cap=32*4*128+2*32*2*64,
 naive_without_reuse=32*4*3,avoided=32*4,earlier_lease_s=origin['seconds'],earlier_count=recount['n'],earlier_tokens=recount['counts']['output'],
 planning_minutes=[3,7],planning_basis='One prior 177.63 second cold M1 lease, allow about twice the duration and round up. Not measured throughput.')
assert cost['output_cap']==24576 and cost['naive_without_reuse']-cost['avoided']==cost['distinct_inputs']
res=dict(kind='UNEXECUTED_DESIGN',fixtures='24 orders x (4 fixed positions + 50 functions of a single fact + correct + one missing)',sources=32,practical_min=22,side='one',p='0.05',required_wins_by_losses=gate,table=table,cost=cost,assumptions='Independent source outcomes. Pairs depend within source. Conditional on successful instrument. No inference about task mix.',inputs=seen)
print(store('checks/design.json',res))
print([r['conditional_on_readable']['REVIEW_ONLY']for r in table],list(gate.values())[:6])
