"""Independent integer validation using cube subsets, joint-simplex vertices and old raw ballot categories.
No statistical optimizer, law construction, helper writer or selection script imported."""
import os,sys,json,hashlib,math,itertools,collections,functools
from fractions import Fraction as F
from pathlib import Path
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.nice(12);os.umask(0o077)
r=Path(__file__).resolve().parents[1];p=r.parent/'dream-fresh-20261216'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def obj(k):return json.loads((r/'checks'/(k+'.json')).read_bytes())
def h(t):return hashlib.sha256(t.encode()).hexdigest()
assert sha(p/'SHA256SUMS')=='b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'
manifest={str(Path(x[66:])):x[:64]for x in (p/'SHA256SUMS').read_text().splitlines()}
def raw(k):
    f=p/(k+'.json')
    assert sha(f)==manifest[k+'.json']
    return json.loads(f.read_bytes())
def rebuild():
    flags=raw('checks/ballots')
    taken=set(flags['all_risk']);assert len(taken)==21
    votes=raw('run/votes')
    base=collections.defaultdict(list)
    scores={v['key']:v['score'] for v in raw('run/scores')if v['root']not in taken}
    for a in raw('run/slots'):
        if a['root'] in taken:continue
        base[a['root'],a['arm']].append((a['slot'],a['key'],bool(a['excluded'])))
    used=set();rows={}
    for root,arm in sorted(base):
        row=sorted(base[root,arm])
        assert len(row)==7 and [q[0]for q in row]==list(range(7))
        keys=[k for _,k,bad in row if not bad]
        assert not used.intersection(keys) and len(keys)==len(set(keys))
        used.update(keys)
        if keys:
            a=max(keys,key=lambda v:scores[v])
            assert scores[a]==5
            order=[a]+sorted([k for k in keys if a!=k],key=lambda k:h('dream-fresh-extra/'+arm+'/'+root+'/'+k))
        else:order=[]
        rank=0
        for j,k in enumerate(order,1):
            if rank:
                assert k not in votes
                continue
            assert len(votes[k])==2 and set(votes[k])<={'N','Y','U'}
            if ''.join(votes[k])=='YY':rank=j
        n=len(keys);f=sum(scores[k]==5 for k in keys)
        rows.setdefault(h(root),{})[arm]=(n,f,rank)
    assert len(rows)==459 and len(used)==5592 and used==set(scores)
    return {k:(v['h'],v['b'])for k,v in rows.items()}
cache=functools.lru_cache(None)
@cache
def miss(h,t):
    # Enumerate all 2,450 subsets rather than use the closed form.
    v=tot=0
    for a in (3,4):
        for x in itertools.combinations(range(7),a):
            for y in itertools.combinations(range(7),7-a):
                v+=int(min(x)>=h and min(y)>=t);tot+=1
    assert tot==2450
    return v
def init(rows):
    saved={a['id']:a for a in obj('rows')}
    assert set(rows)==set(saved)
    ranges=[0,0];counts=collections.Counter()
    for code,entries in rows.items():
        out=saved[code];assert tuple(map(tuple,out['ht']))==entries
        hh,tt=[int(j>0)for n,f,j in entries]
        best=[(n-j+1 if j else 0)for n,f,j in entries]
        bounds=[2450-miss(hh,tt),2450-miss(*best)]
        assert bounds==out['bounds']
        counts[hh,tt]+=1
        for t in range(2):ranges[t]+=bounds[t]
    assert ranges==obj('binding')['bounds'] and counts=={(1,0):44,(0,1):23,(0,0):125,(1,1):267}
    return ranges
def code(c,tier):
    n,f,hit=c
    if hit==0:return '0'
    if tier=='A':return str(n)+('n' if hit!=1 else 'y')
    return str(n)+'t'+str(f)
@cache
def state(side,tier):
    if side=='0':return [(0,F(0),F(0),1)]
    n=int(side[0])
    if side.endswith('y'):return [(m,F(1),F(1),n) for m in range(1,n+1)]
    if side.endswith('n'):return [(m,F(0),F(0),n)for m in range(1,n)]
    f=int(side[-1]);ratio=2 if tier=='B2' else 1;out=[]
    for m in range(1,n+1):
        # All binary label placements on all n slots for a given total.
        odds=[]
        for subset in itertools.combinations(range(n),m):
            a=len([i for i in subset if i<f])
            for pos,neg in ((1,ratio),(ratio,1)):
                odds.append(F(pos*a,pos*a+neg*(f-a)))
        out.append((m,min(odds),max(odds),n))
    return out
@cache
def support(p0,p1,q0,q1):
    # Four coordinates ordered 00, 01, 10, 11. At a vertex at most three can be positive.
    # Select a support, and fix the necessary marginal endpoints to solve for the masses.
    points=set()
    def attempt(a):
        if min(a)>=0 and sum(a)==1 and p0<=a[2]+a[3]<=p1 and q0<=a[1]+a[3]<=q1:
            points.add(tuple(a))
    for i in range(4):
        a=[F(0)]*4;a[i]=F(1);attempt(a)
    for i,j in itertools.combinations(range(4),2):
        for shift,o in ((1,p0),(1,p1),(0,q0),(0,q1)):
            b=(i>>shift)&1;c=(j>>shift)&1
            if b==c:continue
            a=[F(0)]*4;a[i]=(o-c)/(b-c);a[j]=1-a[i];attempt(a)
    for i in range(4):
        for v,w in itertools.product((p0,p1),(q0,q1)):
            t=(v+w-1,w,v,F(0))[i]
            attempt([1-v-w+t,w-t,v-t,t])
    assert points
    return points
@cache
def tail(n,m,hit):
    if m==0:return [0]
    if hit:return [1]
    assert n>m
    return [min(subset)for subset in itertools.combinations(range(2,n+1),m)]
@cache
def check_limit(z,d):
    # A checked *exact* floor, independent of the constructor's optimization.
    n=1_000_000_000
    v=int(n*math.exp(math.log(2)*z*d/2450))
    target=n**2450*2**(z*d)
    while v**2450 > target:v-=1
    while (v+1)**2450<=target:v+=1
    return v
def verify_one(tier,name,a):
    coords=list(map(tuple,a['coordinates']))
    assert len(coords)==len(set(coords)) and len(a['weights'])==4
    assert all(len(x)==len(coords) and min(x)>0 and all(type(b)==int for b in x)for x in a['weights'])
    vals={q:x for q,x in zip(coords,zip(*a['weights']))}
    left,right=name.split(',')
    probes=0
    for co1,co2 in itertools.product(state(left,tier),state(right,tier)):
        m,p0,p1,n=co1;k,q0,q1,r=co2
        law=support(p0,p1,q0,q1)
        z=miss(m,k);caps=[check_limit(z,d)for d in (1,2,3,4)]
        e={}
        for masses in law:
            for i,w in enumerate(masses):
                if not w or i in e:continue
                arr=[vals[obs] for obs in itertools.product(tail(n,m,i//2),tail(r,k,i%2))]
                e[i]=[F(sum(x),len(arr)) for x in zip(*arr)]
            for j,cap in enumerate(caps):
                v=sum(w*e[i][j]for i,w in enumerate(masses)if w)
                assert v<=cap,(tier,name,co1,co2,j,cap)
                probes+=1
    return probes
def evaluate(rows,tier):
    z=obj('weights-'+tier);w=z['solutions']; b=obj('conditional')['cases'][tier]
    assert z['scale']==10**9 and b['weights']==sha(r/'checks'/('weights-'+tier+'.json'))
    samples={line[0]:line[1:]for line in obj('contributions-'+tier)}
    assert set(samples)==set(rows)
    assert b['weighted']==sha(r/'checks'/('contributions-'+tier+'.json'))
    used=set();rec=[1,1,1,1]
    for key,pair in rows.items():
        label=','.join(code(t,tier)for t in pair);used.add(label)
        ranks=[q[2]for q in pair]
        idx=w[label]['coordinates'].index(ranks)
        a=[row[idx] for row in w[label]['weights']]
        assert [label,idx,a]==samples[key]
        rec=[x*y for x,y in zip(rec,a)]
    assert set(w)==used
    count=sum(verify_one(tier,x,t)for x,t in w.items())
    den=10**(9*len(rows))
    def integer_mass(target):
        miss_count=len(rows)-target
        left=sum(v << ((3-i)*miss_count) for i,v in enumerate(rec))
        right=den << (2+4*miss_count)
        return left,right
    keep=[]
    for count_covered in range(460):
        x,y=integer_mass(count_covered)
        if x>=40*y:keep.append(count_covered)
    assert keep==list(range(b['first_integer_excluded'],460))
    for k,est in b['e_values'].items():
        x,y=integer_mass(int(k))
        assert float(F(x,y))==est
    return dict(designs=len(w),checked_exact_inequalities=count,excluded_from=min(keep),integer_grid=460)
rows=rebuild();bounds=init(rows);modes={tier:evaluate(rows,tier)for tier in ('A','B','B2')}
out=dict(verified=True,n=459,interval_numerator=bounds,mode=modes,script=sha(Path(__file__)),result=sha(r/'checks/conditional.json'),inputs={k:manifest[k]for k in ['checks/ballots.json','run/slots.json','run/scores.json','run/votes.json']})
dest=r/'checks/independent.json'
data=(json.dumps(out,sort_keys=True,separators=(',',':'))+'\n').encode()
if dest.exists():assert dest.read_bytes()==data
else:
    assert not (r/'SHA256SUMS').exists()
    with dest.open('xb')as f:f.write(data)
print(modes)
