"""Planning only. Deterministic count, no row or unique key selected."""
from pathlib import Path
from math import comb
from fractions import Fraction as F
import json,os,sys,hashlib
import scipy.stats as stats
assert __debug__ and sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;C=R/'checks'
def h(f):return hashlib.sha256(f.read_bytes()).hexdigest()
old=E/'dream-claim-20261221'
m=old/'SHA256SUMS'
assert h(m)=='482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6'
v={f:v for v,f in (s.split(maxsplit=1)for s in m.read_text().splitlines())}
a=old/'checks/availability.json';assert h(a)==v['./checks/availability.json']
s=json.loads(a.read_bytes());size=s['cap_without_old_s300_or_duplicates_or_known_veto']
p=s['proposed_if_no_further_withdrawal'];opt=next(z for z in p['options']if z['matched']);n=opt['n']
f=C/'check-balance.json';frame=json.loads(f.read_bytes())['review_frame_before_safety']
assert sum(frame.values())==size==408 and opt['limit']==1 and n==83
def tail(k,d):
    return F(comb(size-k,d)+(k*comb(size-k,d-1)if d else 0),comb(size,d))
def cost(k):
    prob=tail(k,n)
    assert abs(float(prob)-stats.hypergeom.cdf(1,size,k,n))<1e-12
    no_early=sum(tail(k,d)for d in range(n))
    other=sum(d*F((d-1)*comb(size-d,k-2),comb(size,k))for d in range(2,n+1))+n*prob
    assert no_early==other
    return dict(unsafe_rows=k,share=k/size,chance_at_most_one=float(prob),mean_read_rows_if_stop_2=float(no_early),max_direct_votes_at_these_expected_rows=float(8*no_early))
res=dict(code=h(Path(__file__)),inputs={str(z.relative_to(P)):h(z) for z in (m,a,f)},
     assumption='Planning only. A lost supported direction in either comparison counts once per item. Uniform sample without replacement. One pre-specified analysis. No missing votes for power. Stop immediately on second definite loss, no positive early stop. Fixed potential decisions. No draw.',
     size=size,frame=frame,n=n,limit=1,quality_vote_cap=n*8,first_only_cap=n*4,
     expected_votes_all_before_safety=float(F(n, size)*(8*frame['two']+4*(size-frame['two']))),
     worst_case_distinct_source_texts_before_cross_item_dedup=4*n,
     scenarios=[cost(k)for k in [4,10,21,41]])
out=C/'review-cost.json'
if not out.exists():
    with out.open('x') as g:json.dump(res,g,sort_keys=True,indent=1);g.write('\n')
assert json.loads(out.read_bytes())==res
print(res['scenarios'],res['expected_votes_all_before_safety'])

