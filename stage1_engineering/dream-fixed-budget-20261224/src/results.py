"""After recording weights, read the ordered hit positions from the fixed 459 prompts."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_local import *
from fractions import Fraction as F
def support(products,b,c,n):
    return sum(F(p,b**n << (d*(n-c)))for d,p in enumerate(products,1))/4
def compute(rows,tier,den):
    p='checks/weights-'+tier+'.json';w=rd(p)
    assert w['design']==sha(R/'checks/design.json')
    assert w['script']==sha(R/'src/construct.py') and w['laws']==sha(R/'src/laws.py')
    assert w['mode']==tier and w['scale']==10**9
    products=[1]*4;metadata={};categories={};data=[];n=len(rows)
    for r in rows:
        group=r['group'][tier[0]]
        table=w['solutions'][group]
        slot=table['coordinates'].index(r['ranks'])
        vals=[weights[slot] for weights in table['weights']]
        products=[x*y for x,y in zip(products,vals)]
        data.append([r['id'],group,slot,vals])
        name=''.join('1'if j else '0' for j in r['ranks'])
        c=categories.setdefault(name,dict(n=0,bounds=[0,0],sum_log2_weight=[0]*4))
        c['n']+=1
        for index,k in enumerate(r['bounds']):c['bounds'][index]+=k
        for d,v in enumerate(vals):c['sum_log2_weight'][d]+=math.log2(v/w['scale'])
    base=w['scale']
    def ev(target):return support(products,base,target,n)
    assert ev(0)<40
    # Monotone inversion on a whole-prompt grid, with comparisons in exact arithmetic.
    lo,hi=0,n+1
    while hi>lo+1:
        c=(lo+hi)//2
        if ev(c)>=40:hi=c
        else:lo=c
    upper=sum(i['bounds'][1] for i in rows)/den
    example={str(k):float(ev(k)) for k in sorted({hi-1,hi,311,315,320,325}) if k<=n}
    first_excluded=hi if hi<=n else None
    if hi<=n:assert ev(hi-1)<40<=ev(hi)
    return dict(tier=tier,weighted=save('checks/contributions-'+tier+'.json',data),
      weights=sha(R/p),e_values=example,first_integer_excluded=first_excluded,
      bound_intersection=min(upper,hi),bound_strictly_less=hi<=upper,
      at_least_311_excluded=bool(ev(311)>=40),nominal_upper_p_at_311=min(1.,float(1/ev(311))),
      observed_product_log2=[math.log2(x)-n*math.log2(base) for x in products],strata=categories)
def run():
    pin=rd('checks/binding.json');rows=rd('checks/rows.json')
    assert pin['rows']==sha(R/'checks/rows.json') and pin['design']==sha(R/'checks/design.json')
    assert len(rows)==459
    den=pin['denominator']
    cases={tier:compute(rows,tier,den)for tier in ['A','B','B2']}
    for t,x in cases.items():print(t,x['first_integer_excluded'],x['bound_intersection'],x['e_values'])
    out=dict(scope='Conditional upper evidence only on an exploratory archive. No claims about unobserved new texts or next training.',
       binding=sha(R/'checks/binding.json'),counts=pin['counts'],n=len(rows),unconditional=[z/den for z in pin['bounds']],
       cases=cases,order_assumptions=dict(A='first fixed, independent uniform remaining orders',B='highest ties marginally uniform, dependent first votes allowed, independent uniform tails',B2='two-fold odds sensitivity in highest tied positions; descriptive only'),
       tail_cutoff=40,primary_tiers=['A','B'],reference=311,script=sha(Path(__file__)),
       new_calls=dict(generation=0,judging=0,review=0,training=0,gpu_seconds=0,external_api=0))
    print(save('checks/conditional.json',out))
if __name__=='__main__':run()
