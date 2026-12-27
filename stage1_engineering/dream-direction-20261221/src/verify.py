"""Second CPU implementation. No import of analytic modules or access to answer texts."""
import os,sys,io,json,math,hashlib,itertools
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from scipy.stats import hypergeom
from fractions import Fraction
assert sys.flags.isolated and __debug__ and os.environ['CUDA_VISIBLE_DEVICES']==''
D=Path(__file__).resolve().parents[1];P=D.parents[1];C=D/'checks'
sha=lambda b:hashlib.sha256(b).hexdigest()
read=lambda p:json.loads(p.read_bytes())
local=lambda name:read(C/(name+'.json'))
pins={};seen={}
seal=local('sealed');record=local('analysis-inputs')
assert sha((C/'sealed.json').read_bytes())==record['sealed']=='e7f9e990223eec1306b7da4e9fbb1297a5736b6b88174b70e076ac4033b6a3f0'
assert sha((C/'signals.json').read_bytes())==seal['signals']
assert sha((C/'joined.json').read_bytes())==record['rows']
assert sha((C/'results.json').read_bytes())==record['out']
for name,s in (seal['code']|record['sources']).items():assert sha((D/'src'/name).read_bytes())==s
def archived(name,rel,parse=True):
    folder=D.parent/('dream-'+name+('-20261221' if name in ('bridge','claim')else '-20261216'))
    if name not in seen:
        b=(folder/'SHA256SUMS').read_bytes();assert sha(b)==seal['manifests'][name]
        seen[name]={path.removeprefix('./'):h for h,path in map(str.split,b.decode().splitlines())}
    data=(folder/rel).read_bytes()
    assert sha(data)==seen[name][rel]
    pins[str((folder/rel).relative_to(P))]=sha(data)
    return json.loads(data) if parse else data
def checkvotes():
    def get(p):return archived('opportunity',p)
    r=get('protocol.json');m=get('private/map.json')
    answers=defaultdict(dict)
    for arm,team in enumerate(r['teams']):
        for user in team:
            p='review/'+user
            lines=archived('opportunity',p+'/votes.json',False)
            slip=get(p+'/receipt.json');assert slip['votes']==sha(lines) and slip['packet']==r['seats'][user]['sha256'] and slip['complete']
            v=json.loads(lines)
            assert v.keys()==m[user].keys() and len(v)==slip['n']
            for code,(i,j,switched) in m[user].items():
                label=v[code][0]
                assert label in ('L1','L2','R1','R2','T','U') and arm not in answers[i,j]
                winner=0 if label[0] not in 'LR'else 1 if (label[0]=='L')!=(switched==1) else -1
                answers[i,j][arm]=(switched,winner)
    assert len(answers)==487
    assert all(set(v)=={0,1} and v[0][0]!=v[1][0]for v in answers.values())
    labels=get('private/links.json')
    def verdict(i,k):
        meta=labels[i]['labels'][k]
        a=answers[i,meta['pair']]
        z=sum(winner for _,winner in a.values())*(-1 if meta['reverse'] else 1)
        return {2:'+',-2:'-'}.get(z,'?')
    return labels,verdict
def recompute(series,needed):
    layout=archived(series,'inputs/layouts.json')
    total=0;rawmax=0.;found={}
    for i,chosen in needed.items():
        v=layout[i]
        b=archived(series,'raw/M1/'+i+'.npz',False)
        with np.load(io.BytesIO(b),allow_pickle=False)as run: lines=run['log'].astype(np.float64)
        lengths=[len(a['suffix'])for a in v['candidates']]
        assert sum(lengths)==len(lines)
        for row,l in zip(v['candidates'],np.split(lines,np.cumsum(lengths)[:-1]),strict=True):
            h=row['answer']
            if h not in chosen: continue
            suffix=row['suffix'];s=suffix.index(128001)
            assert suffix[:5]==[27,91,78191,91,397] and s==len(suffix)-3 and suffix[s:]==[128001,198,128001]
            # Use raw target logit minus normalization, not the saved fused NLL.
            a=l[5:s+1,0]-l[5:s+1,1]
            rawmax=max(rawmax,max(abs(a-l[5:s+1,2])))
            assert abs(np.mean(a)-np.mean(l[5:s+1,2]))<5e-5
            found[i,h]=[float(np.mean(a)),float(np.mean(a[:-1])),float(np.mean(l[5:s+1,2])),float(np.mean(l[5:s,2])),len(a)]
            total+=len(a)
    assert len(found)==sum(map(len,needed.values()))==278 and rawmax<5e-5
    return found,dict(rows=len(found),live=total,max_norm_diff=rawmax)
def rows():
    info,vote=checkvotes();m=archived('pair-shift','inputs/mapping.json')
    sh=archived('pair-shift','shifts.json')
    cross=archived('bridge','checks/cross-rows.json')
    allow=set(archived('disagreement','checks/safe.json')['allow'])
    assert set(m)<=allow-set(archived('supply','checks/withdrawn.json'))-set(archived('opportunity','checks/withdrawn.json'))
    q=local('signals');y=local('joined')
    assert len(m)==len(y)==len(q)==139
    assert {x['i'] for x in q}=={int(i) for i in m}
    main,a=recompute('pair-shift',{k:(v['H'],v['R']) for k,v in m.items()})
    rep,b=recompute('history-read',{k:(v['H'],info[k]['tags']['B'])for k,v in m.items()})
    dis=0;errs=[]
    out=[]
    for s,t in zip(q,y,strict=True):
        i=str(s['i']);u=m[i];v=info[i];j=s['i']
        assert u['q']==v['q']==s['q'] and j==t['i'] and not u['answer_cut']
        c=cross[j]['D1']
        assert c['H']==v['tags']['H']==u['H'] and c['R']==u['R']==v['tags']['R']
        assert t['source']==c['s']==u['source'] and t['gap']==c['hi']-c['lo']
        h,r=main[i,c['H']],main[i,c['R']];g,k=rep[i,c['H']],rep[i,v['tags']['B']]
        for field,z in zip(['H','R','H_check','B_later'],[h,r,g,k],strict=True):
            assert s[field]['n']==z[-1] and abs(s[field]['live']-z[2])<1e-12 and abs(s[field]['body']-z[3])<1e-12
        risk=r[2]-h[2];late=r[2]-k[2]
        assert abs(t['risk']-risk)<1e-12 and abs(late-t['B_risk'])<1e-12
        assert t['alert']==(risk>0) and t['repeat']==(r[2]>g[2]) and t['body']==(r[3]>h[3]) and t['B_alert']==(late>0)
        dis+=((r[0]>h[0])!=t['alert']);errs.append(abs(r[0]-h[0]-t['risk']))
        assert t['label']==vote(i,'HR') and t['second']==vote(i,'BR')
        assert (t['H'],t['R'],t['B'])==tuple(v['vv'][l]for l in 'HRB')
        length=v['L']['H']-v['L']['R']
        assert length==t['length']==c['d']
        assert t['length_bin']==('near'if abs(length)<=100 else'R_short' if length>0 else 'H_short')
        assert t['dpos']==(sh[i]['H']>sh[i]['R'])
        assert t['strict']==(t['H']=='NN'and t['R']=='YY'and t['label']=='-')
        assert t['repeated']==(t['strict'] and t['second']=='-' and t['B']=='NN')
        assert t['strong_keep']==(t['label']=='+'and (t['H'],t['R'])==('YY','NN'))
        assert t['clean']==(not u['prompt_cut'] and not u['early'] and u['R_length']<=2500)
        out.append(dict(t,late_length=v['L']['B']-v['L']['R']))
    assert not dis and max(errs)<1e-4
    return out,dict(n=len(out),direct_votes_linked=len(out)*4,receipts_bound=20,raw_main=a,raw_compare=b,max_change_in_delta=max(errs),sign_changes=dis)
def cells(v,level):
    binof=lambda r:(r['source'],r['gap'],(r['length']>=-100)+(r['length']>100))[:level]
    return [list(items)for _,items in itertools.groupby(sorted(v,key=binof),key=binof)]
def gate(rows):
    b=local('results');x=rows
    yes=lambda a,s:sum(z[s] and z['label']=='-'for z in a)
    def vs(rl,key,vals):
        flag=[sum(t[key]and t['label']==c for t in rl)for c in '-+?']
        assert vals['flag']==flag and vals['keep']==[sum(not t[key]and t['label']==c for t in rl)for c in '-+?']
    vs(x,'alert',b['main'])
    a,c,e=b['main']['flag'];n=a+c;pc=sum(math.comb(n,i)for i in range(a,n+1))/2**n
    assert b['main']['p_equal_harm']==pc
    for key,lv in [('matched',3),('by_origin',1)]:
        d=np.array([1.]);expected=0
        for g in cells([u for u in x if u['label']!='?'],lv):
            N=len(g);A=sum(u['alert']for u in g);D=sum(u['label']=='-'for u in g)
            d=np.convolve(d,hypergeom.pmf(np.arange(A+1),N,D,A))
            expected+=A*D/N
        assert abs(sum(d[a:])-b[key]['upper'])<1e-12 and abs(expected-b[key]['expect'])<1e-12
    assert b['route']==('NO_SUPPORTED_ALERT' if pc>.05 or b['matched']['upper']>.05 else'CANDIDATE_FOR_FURTHER_REVIEW_ONLY')
    for f in ('body','repeat'):vs(x,f,b['ref'][f])
    vs([dict(u,label=u['second'])for u in x],'B_alert',b['ref']['second'])
    for key,p in [('single_reverse','strict'),('double_reverse','repeated'),('single_correct','strong_keep'),('clean','clean')]:
        vs([u for u in x if u[p]],'alert',b['subsets'][key])
    return b['route']
def curves(rows):
    env=local('bounds')['max_by_allowed_support_losses']
    good=[r for r in rows if r['label']!='?']
    for name,by in [('source',['source']),('score',['gap']),('length',['length_bin']),('coarse',['source','gap','length_bin'])]:
        counts=Counter((tuple(r[k]for k in by),r['label'])for r in good)
        opt=[0]*76
        blocks={g for g,l in counts}
        for n in range(len(blocks)+1):
            for combo in itertools.combinations(blocks,n):
                cost=sum(counts[g,'+']for g in combo)
                opt[cost]=max(opt[cost],sum(counts[g,'-']for g in combo))
        assert list(itertools.accumulate(opt,max))==env[name]
    opt=[0]*76
    for y in [math.inf]+[r['risk']for r in rows]:
        subset=[r for r in good if r['risk']>=y]
        m=sum(r['label']=='-'for r in subset)
        opt[len(subset)-m]=max(m,opt[len(subset)-m])
    assert list(itertools.accumulate(opt,max))==env['risk_rank']
    return dict(numerical_rank_cuts=len(rows)+1,loss_budgets=76,oracle_combinations=2**len(blocks))
def utest(v,level):
    # Selection of positions among ordered scores, not the convolution recurrence in rank.py
    a=b=0;null=np.array([1],dtype=object)
    for g in cells([x for x in v if x['label']!='?'],level):
        z=sorted(g,key=lambda r:r['risk'])
        p=sum(r['label']=='-'for r in z);q=len(z)-p
        if not p*q:continue
        a+=sum(j for j,r in enumerate(z)if r['label']=='-')-p*(p-1)//2
        b+=p*q
        k=min(p,q)
        hist=[Counter()for _ in range(k+1)];hist[0][0]=1
        for j in range(len(z)):
            for n in range(min(j,k-1),-1,-1):
                for u,freq in hist[n].items():hist[n+1][u+j]+=freq
        offset=k*(k-1)//2
        other=np.array([hist[k][j+offset]for j in range(p*q+1)],dtype=object)
        assert sum(other)==math.comb(p+q,p)
        null=np.convolve(null,other)
    return a,b,int(sum(null[a:])),int(sum(null))
def bounds(v,level):
    # Ratio optimization over unknown labels via Dinkelbach's finite algorithm.
    choices=[]
    for g in cells(v,level):
        t=sorted(g,key=lambda q:q['risk']);idx=[j for j,r in enumerate(t)if r['label']=='?']
        fixed=[j for j,r in enumerate(t)if r['label']=='-'];vals=[]
        for k in range(len(idx)+1):
            for ids in (idx[:k],idx[::-1][:k]):
                m=len(fixed)+k
                vals.append((sum(ids)+sum(fixed)-m*(m-1)//2,m*(len(t)-m)))
        choices.append(vals)
    def solve(f):
        z=Fraction(1,2)
        for _ in range(100):
            loc=[f(opts,key=lambda x:x[0]-z*x[1])for opts in choices]
            w,n=map(sum,zip(*loc));v=Fraction(w,n)
            if z==v:return str(v)
            z=v
        raise AssertionError
    return [solve(min),solve(max)]
def rank(v):
    j=local('rank')
    after=[dict(r,label=r['second'],risk=r['B_risk'],length=r['late_length'])for r in v]
    verified=0
    for label,s in [('primary',v),('B',after)]:
        for group,lv in [('none',0),('source',1),('matched',3)]:
            meta=j[label]['groups'][group]
            t=meta['test']
            assert utest(s,lv)==(t['w'],t['n'],int(t['upper_count']),int(t['denominator']))
            assert meta['missing']['extrema']==bounds(s,lv)
            verified+=1
    for k,g in [('both_bad',[t for t in v if t['H']==t['R']=='NN']),('strict',[t for t in v if t['strict']or t['strong_keep']]),('clean',[t for t in v if t['clean']])]:
        t=j['strict'][k]['matched'];assert utest(g,3)==(t['w'],t['n'],int(t['upper_count']),int(t['denominator']))
        verified+=1
    return verified
def main():
    v,a=rows();r=gate(v);c=curves(v);n=rank(v)
    out=dict(ok=True,checks=a,curves=c,matched_rank_checks=n,route=r,inputs=pins,verifier=sha(Path(__file__).read_bytes()))
    p=C/'independent.json'
    if not p.exists():p.write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
    assert read(p)==out
    print('verified', {k:v for k,v in out.items() if k!='inputs'},'pins',len(pins))
if __name__=='__main__':main()
