"""Independent reconstruction using alternate log copies, integer regressions and slot label counts."""
from collections import Counter,defaultdict
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D,localcontext
from math import comb, gcd, fsum, isclose
import os,sys,json,hashlib
assert sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES') and __debug__
R=Path(__file__).resolve().parents[1];P=R.parents[1];E=R.parent
files={}
def take(path,ref=None,decode=True):
    raw=path.read_bytes();v=hashlib.sha256(raw).hexdigest()
    assert ref is None or ref==v,path
    files[str(path.relative_to(P))]=v
    return json.loads(raw)if decode else raw
def result(name): return take(R/'checks'/(name+'.json'))
def close(x,y):
    assert isclose(float(x),float(y),abs_tol=3e-12,rel_tol=1e-12),(x,y)
base=result("binding")
for f,v in base['pins'].items():take(P/f,v,False)
obs=result('blocks'); log=result('global'); loc=result('local')
adj=result('adjacent'); test=result('local-steps'); parts=result('parts')
for table in (log,loc,base,parts):
    for f,v in table['pins'].items():take(P/f,v,False)
    for name,h in table['code'].items():take(R/'src'/name,h,False)
src=E/'dream-exposure-20261221'/'checks'
hist=take(src/'earlier.json')
prior=take(src/'prior-order.json');late=take(src/'schedule.json')
old=take(E/'dream-length-20261216/checks/pairs.json')
groups=take(E/'dream-claim-20261221/checks/past-rows.json')
def original(arm):
    key=next(k for k in hist['pins'] if k.endswith('/'+arm+'/trainer_state.json'))
    records=take(P/key,hist['pins'][key])['log_history']
    S=late if arm=='Mf1' else prior[arm];blocks=[]
    assert len(obs[arm])==len(S)//32
    for t,q in enumerate(obs[arm]):
        z=records[t];assert z['step']==t+1==q['step']
        assert q['loss']==z['loss'] and q['k']==round(z['rewards/accuracies']*4)
        assert [q[k]for k in ('margin','h','r')]==[z['rewards/'+n]for n in ('margins','chosen','rejected')]
        data=[]
        for k in range(32):
            e=S[t*32+k];i=e['i']
            assert e['step']==t+1 and e['rank']==k%8
            if arm=='Mf1':
                z0=old[e['j']]; u=groups[i]
                assert z0['i']==i==u['i'] and u['j']==e['j']
                a,b=z0['hi'],z0['lo'];x=int(z0['s']=='M0');d=z0['d']
                ht,rt=e['H_tokens'],e['R_tokens']
                # Infer the role from whether current answers tied, not the role field.
                role='added' if u['current_tie'] else 'replace_R' if x else 'same'
                assert (role=='added')==(u['M1'].get('reason')=='nonpositive_score_gap')
                assert int(role!='same')==x
            else:
                a,b=e['score'],e['low'];d=e["letters"][0]-e["letters"][1]
                ht,rt=e['lengths'][1:]
                x=int(e['source']!='Mi');role='future' if x else 'same'
            assert q['records'][k]==dict(i=i,rank=k%8,x=x,kind=role,hi=a,lo=b,letters=d,ht=ht,rt=rt)
            data.append((x,int(a),int(b),d,ht,rt,int(role=='added')))
        blocks.append((data,z))
    return blocks
# Integer histograms with reverse slot counting: allocate a cross-generation labels
# across a cell instead of drawing r rank-zero locations.
def compute_local(arm,blocks,label):
    m=len(blocks)//3
    z=loc['arms'][arm][label]
    poly={0:1};target=0;exp=F(0);sum2=F(0);free=0;supp=0
    cov=defaultdict(float); contrib=F(0);four=0;want=F(0)
    for s,(rr,t)in reversed(list(enumerate(blocks))):
        subset=test[arm][label][s]
        rows=blocks[s//m*m:(s//m+1)*m];k=int(4*t['rewards/accuracies'])
        wt=m*k-sum(round(r[1]['rewards/accuracies']*4)for r in rows)
        cells=defaultdict(list)
        for j,(x,h,r,d,ht,rt,added) in enumerate(rr):
            sig=()if label=='simple'else (h,r,0 if abs(d)<=100 else (2 if d>0 else 1))
            cells[sig].append((x,j%8==0,added))
        shift=F(0);fraction=F(0);xx=0;cellm=F(0);match=F(0)
        for rows0 in cells.values():
            n=len(rows0);a=sum(v[0] for v in rows0);q=sum(v[1]for v in rows0)
            if not q:continue
            x0=sum(v[0]*v[1]for v in rows0)
            nadd=sum(v[2]for v in rows0);xadd=sum(v[1]*v[2]for v in rows0)
            acc=F(a*q,n);dev=F(x0)-acc
            xx+=x0;shift+=dev;fraction+=F(xadd)-F(q*nadd,n)
            if k==4:four+=x0;want+=acc
            weights=Counter()
            for i in range(q+1):
                if 0<=a-i<=n-q:
                    weights[wt*i]+=comb(q,i)*comb(n-q,a-i)
            assert sum(weights.values())==comb(n,a)
            free+=int(q<n and 0<a<n)
            if q<n and 0<a<n:supp+=q
            g=gcd(*weights.values())
            if len(weights)==1:
                v=next(iter(weights))
                if v:poly={s+v:h for s,h in poly.items()}
            else:
                nxt=defaultdict(int)
                for j,v in weights.items():
                    for b,num in poly.items():nxt[b+j]+=num*(v//g)
                poly=nxt
            cellm+=acc
        contrib+=fraction*wt/m
        assert wt==subset['weight'] and subset['x']==xx and F(subset['E'])==cellm
        for col,field in [('h','chosen'),('r','rejected'),('margin','margins')]:
            h=t['rewards/'+field]
            avg=fsum(y[1]['rewards/'+field]for y in rows)/len(rows)
            cov[col]+=float(shift)*(h-avg)
        target+=wt*xx;exp+=wt*cellm
    den=sum(poly.values());fav=sum(v for kk,v in poly.items()if kk>=target)
    assert F(fav,den)==F(int(z['numerator']),int(z['denominator']))
    assert target==z['integer_observed'] and len(poly)==z['distribution_support']
    assert F(sum(i*n for i,n in poly.items()),den)==exp
    sd2=F(sum(i*i*n for i,n in poly.items()),den)-exp**2
    close(sd2/m**2,z['sd']**2);close((target-exp)/m,z['excess'])
    assert z['by_k']['4']['observed']==four and z['total']['movable_cells']==free and z['total']['movable_slots']==supp
    close(z['by_k']['4']['expected'],want)
    for c in cov:close(cov[c],z['centered_sums'][c])
    if arm=='Mf1':
        close(contrib,parts['local'][label]['added']['T'])
        close((target-exp)/m-contrib,parts['local'][label]['replace_R']['T'])
    print('conditional',arm,label,target,len(poly),fav/den)
    return dict(terms=len(poly),upper_tail=fav/den,observed_sum=target,expected_sum=str(exp),matches_exact=True)
def solve(rows,j=1):
    # Last dimension is a dependent variable. Rational normal equations, no tolerance.
    columns=list(zip(*rows))
    M=[[F(sum(a*b for a,b in zip(c,d)))for d in columns]for c in columns[:-1]]
    for ix in range(len(M)):
        val=M[ix][ix]
        M[ix]=[x/val for x in M[ix]]
        for k,row in enumerate(M):
            if k!=ix:M[k]=[x-row[ix]*w for x,w in zip(row,M[ix])]
    return M[j][-1]
def regress(blocks,arm):
    buf=[]
    for rr,r in blocks:
        buf.append([sum(q[0]for q in rr),sum(q[1]-q[2]for q in rr),sum(q[4]for q in rr),
              sum(q[5]for q in rr),sum(abs(q[3])for q in rr),round(10000*r['loss']),sum(q[6]for q in rr)])
    diffs=[[1]+[b-a for a,b in zip(buf[i-1],buf[i])]for i in range(2,len(buf),2)]
    memo=log['arms'][arm]['comparison'];half=len(diffs)//2
    assert len(diffs)==len(adj[arm]['pairs'])
    for q,r in zip(diffs,adj[arm]['pairs']):
        assert q[1:]==[r[k]for k in ('n','gap','ht','rt','abs_gap','loss4','added')]
    shifted=[b[:6]+a[6:]for b,a in zip(diffs[1:],diffs)]
    for key,sub in [('all',diffs),('cross_more_earlier',[q for q in diffs if q[1]<0]),
                    ('cross_more_later',[q for q in diffs if q[1]>0]),('first',diffs[:half]),
                    ('late',diffs[half:]),('next_composition',shifted),('unadjusted',diffs)]:
        if key!='unadjusted':
            info=memo['summaries'][key];v=[q[6]*(1 if q[1]>0 else -1)for q in sub if q[1]]
            a=sum(u<0 for u in v);b=sum(u>0 for u in v)
            assert a==info['more_cross_lower']and b==info['more_cross_higher']and len(v)==info['unequal_X']
            close(sum(v)/len(v)/10000,info['mean_change'])
            close(1-sum(comb(a+b,w)for w in range(a))/2**(a+b),info['one_sided_reference'])
        if key not in memo['fit']:continue
        mat=[q[:6]+[q[6]] if key!='unadjusted' else [1,q[1],q[6]]for q in sub]
        item=memo['fit'][key]
        beta=solve(mat)/10000;close(beta,item['delta_loss_per_cross'])
        vals=[solve(mat[:t]+mat[t+1:])/10000 for t in range(len(mat))]
        close(min(vals),item['leave_one'][0]);close(max(vals),item['leave_one'][1])
    beta=solve([w[:7]for w in diffs])/10000
    if arm=='Mf1':
        # Residualize X directly by a system of exact regressions.
        controls=[v[:1]+v[2:6]+[v[1]] for v in diffs]
        co=[solve(controls,j) for j in range(5)]
        ycontrols=[v[:1]+v[2:6]+[v[6]]for v in diffs]
        cy=[solve(ycontrols,j)for j in range(5)]
        def residual(mat,c):return [r[-1]-sum(y*w for y,w in zip(r,c))for r in mat]
        frac=sum(r[7]*e for e,r in zip(residual(ycontrols,cy),diffs))/sum(w*w for w in residual(controls,co))/10000
        close(parts['global_account']['parts']['added'],frac)
        close(parts['global_account']['parts']['replaced'],beta-frac)
    return dict(pairs=len(diffs),slope=str(beta),leave_one_checked=sum(t['n']for t in memo['fit'].values()))
def limits(arm,blocks):
    meta=log['arms'][arm]
    for field,width in [('at_resolution','0'),('wider5','.05')]:
        with localcontext() as ctx:
            ctx.prec=38
            for k,r in meta[field].items():
                n=lo=hi=0
                for rr,x in blocks:
                    m=32 if k=='all'else sum(q[0]==(k=='cross')for q in rr)
                    if m==0:continue
                    n+=m
                    l=D(str(x['loss']))
                    if m==32:lo+=1-(-32*(l-D('.00005'))*(1-D(width))).exp()
                    hi+=m*(1-(-32*(l+D('.00005'))*(1+D(width))/m).exp())
                assert r['n']==n
                close(r['mean_max'],hi/n);close(r['mean_min'],lo/n)
def run():
    results={}
    for arm in ('Mf1','M1','Mf0'):
        b=original(arm);limits(arm,b)
        x=results[arm]=dict(steps=len(b),positions=len(b)*32,scalar_bound_checked=True)
        if arm=='Mf1':
            subset={w['i']for z in obs[arm] for w in z['records'] if w['kind']=='added'}
            x['all_five_added']=sum(r['current_all_5'] for r in groups if r['i']in subset)
            x['all_tied_added']=sum(r['current_tie'] for r in groups if r['i']in subset)
            assert x['all_tied_added']==len(subset)==2499
        if arm!='Mf0':
            x.update(fit=regress(b,arm),local={k:compute_local(arm,b,k)for k in ('simple','strata')})
    checks=dict(passed=True,arms=results,pins=files,source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          modules_imported_from_main_analysis=False,resources=dict(training=0,inference=0,gpu=0,api=0))
    output=R/'checks/independent.json'
    payload=(json.dumps(checks,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if not output.exists():output.open('xb').write(payload)
    assert output.read_bytes()==payload
    print('PASS',results['Mf1']['all_five_added'],len(files),hashlib.sha256(payload).hexdigest())
run()
