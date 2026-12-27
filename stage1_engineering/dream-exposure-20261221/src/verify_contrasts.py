"""Independent recomputation from both saved logit columns, user/answer keys and audit votes."""
import numpy as np, io, os, hashlib, sys, math, json, collections
from pathlib import Path
assert sys.flags.isolated and __debug__ and os.environ['CUDA_VISIBLE_DEVICES']==''
R=Path(__file__).resolve().parents[1];E=R.parent;C=R/'checks';P=E.parent
def dig(b):return hashlib.sha256(b).hexdigest()
def inr(p):return json.loads((C/(p+'.json')).read_bytes())
com=inr('comparison');base=inr('contrast')
assert com['scripts']['comparisons.py']==dig((R/'src/comparisons.py').read_bytes())
assert base['code']['contrast.py']==dig((R/'src/contrast.py').read_bytes())
pins={}
for p,w in (list(com['inputs'].items())+list(base['inputs'].items())):
    assert pins.setdefault(p,w)==w
    if not p.endswith('npz'):assert dig((P/p).read_bytes())==w,p
for f,key in [('claim','482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6'),('bridge','ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf')]:
    q=E/('dream-'+f+'-20261221')
    lines=(q/'SHA256SUMS').read_bytes(); assert dig(lines)==key
    files={x.split(maxsplit=1)[1].removeprefix('./'):x.split()[0] for x in lines.decode().splitlines()}
    path='checks/'+('past-rows'if f=='claim'else'cross-rows')+'.json'
    pins[str((q/path).relative_to(P))]=files[path];assert dig((q/path).read_bytes())==files[path]
def get(q,name,raw=False):
    p='engineering/dream-'+q+('-20261221'if q in ['direction','bridge','claim']else'-20261216')+'/'+name
    b=(P/p).read_bytes();assert dig(b)==pins[p]
    return b if raw else json.loads(b)
supply=get('supply','rows.json');past=get('claim','checks/past-rows.json');allq=get('bridge','checks/cross-rows.json')
M=get('pair-shift','inputs/mapping.json')
used={(a['q'],a['D1'][k])for a in past if 'H'in a['D1'] for k in ('H','R')}
assert len(used)==7930
L={a:get(a,'inputs/layouts.json') for a in ('pair-shift','history-read')}
w={x['i']:x for x in inr('evidence-rows')}
picks={(x['i'],x['identity']):x for x in inr('peers')}
chosen={v['i']:v for v in get('direction','checks/joined.json')}
crows=inr('contrast-rows')
seen=set();audit=collections.Counter();err=collections.defaultdict(float)
def eq(a,b,k,tol=1e-9):
    er=abs(a-b);err[k]=max(err[k],float(er))
    assert er<tol,(a,b,k)
def calc(ids):
    arr=np.array(ids)
    b=arr[5:-3];s=float(arr[5:-2].sum())
    return np.array([s/(len(b)+1),s,b.mean(),arr.sum()])
def rawscore(archive,key,ident):
    layout=L[archive][key]
    rows=layout['candidates'];lengths=list(map(lambda v:len(v['suffix']),rows))
    vals={}
    for arm in ['M1','Mf1']:
        b=get(archive,'raw/'+arm+'/'+key+'.npz',True)
        with np.load(io.BytesIO(b),allow_pickle=False)as u:log=u['log'].astype('d')
        audit['archives']+=1
        assert sum(lengths)==len(log)
        for r,x in zip(rows,np.split(log,np.cumsum(lengths)[:-1]),strict=True):
            if r['answer']not in ident:continue
            tokens=r['suffix'];assert tokens[:5]==[27,91,78191,91,397] and tokens[-3:]==[128001,198,128001]
            assert 128001 not in tokens[5:-3] and len(tokens)+len(layout['prefix'])<=2048
            audit['values_used']+=len(tokens)
            a=calc(x[:,2]);a2=calc(x[:,0]-x[:,1])
            eq(max(abs(a-a2)),0,'logit_subtraction',1e-3)
            if archive=='history-read':
                ps=picks[int(key),r['answer']]
                assert (ps['scored'],ps['chars'])==(len(tokens)-7,r['L'])
                ref=ps['before'if arm=='M1'else 'after']
                for z,v in zip(metrics,a):eq(v,ref[z],'stored')
            v=vals.setdefault(r['answer'],{})
            assert arm not in v
            v[arm]=np.array([a,a2])
    return {k:np.stack([v['M1'],v['Mf1']],axis=-1)for k,v in vals.items()}
metrics=('live','unscaled','body','full')
sizes=collections.Counter()
tables=collections.defaultdict(list)
def norm(v):return {'YY':'Y','NN':'N'}.get(v,'U')
for key,m in M.items():
    i=int(key);ans=m['H'];r=m['R'];q=m['q']
    assert past[i]['q']==q and w[i]['j']==past[i]['j']==m['raw_index_zero_based']
    pair=allq[i]['D1'];assert (ans,r,pair['s'])==(pair['H'],pair['R'],w[i]['source'])
    assert m['source']==pair['s'] and pair['hi']==5 and w[i]['role']==chosen[i]['label']
    options={}
    for x in supply[key]['H']:
        f=x['answer']
        if x['score']!=5 or x['reason']!='eligible' or ((q,f)in used and f!=ans):continue
        assert f!=r and x['L']<=2500
        if f not in options:options[f]=x
        assert x['votes']==options[f]['votes']
    assert next(iter(options))==ans
    assert L['history-read'][key]['prefix']==L['pair-shift'][key]['prefix']
    for f,x in options.items():
        pp=picks[i,f];assert (pp['mark'],pp['selected'],pp['slot'])==(x['votes'],f==ans,x['slot'])
        seen.add((i,f))
    hp=rawscore('history-read',key,options)
    hr=rawscore('pair-shift',key,{ans,r})
    h=hp.pop(ans)
    direct=hr[ans]-hr[r]
    delta=lambda x:x[...,1]-x[...,0]
    labels={k:norm(options[k]['votes'])for k in hp}
    sets={'all':list(hp)}
    for j in 'YNU':
        sets[j]=[k for k in hp if labels[k]==j]
        sets[j+'_near']=[k for k in sets[j]if abs(options[k]['L']-options[ans]['L'])<=100]
    assert {k for k in sets if sets[k]}==set(crows[key])==set(w[i]['contrasts'])
    for gr,z in sets.items():
        if not z:continue
        audit['sets']+=1
        mean=np.mean([hp[y]for y in z],axis=0)
        rel=h-mean
        D=delta(direct);S=delta(rel);diff=delta(hr[ans]-h);raw=delta(mean-hr[r]);T=raw+diff
        assert (abs(T+S-D)<1e-10).all()
        assert len(z)==w[i]['contrasts'][gr]['peers']
        for ix,mtr in enumerate(metrics):
            co=crows[key][gr][mtr];y=w[i]['contrasts'][gr][mtr]
            for name,v in [('D',D),('S',S),('T',T),('H',delta(hr[ans])),('R',delta(hr[r])),('U',delta(mean)),('direct',raw),('batch',diff)]:
                eq(co[name],v[0,ix],'contrast')
                eq(co[name],v[1,ix],'alternative_contrast',2e-3)
                if name in ('D','S','T','direct'):
                    audit['signs_tested']+=1
                    for a in range(2):audit['flip_'+str(a)]+=int(np.sign(v[a,ix])!=np.sign(co[name]))
            eq(y['before'],rel[0,ix,0],'levels');eq(y['after'],rel[0,ix,1],'levels')
        tags=[]
        a=chosen[i]
        if gr=='all':
            tags += ['all',{'+':'supported','-':'reversed','?':'unresolved'}[a['label']]]
            if a['strict']:tags.append('strict')
            if a['repeated']:tags.append('repeat')
            if a['H']=='YY':tags.append('H_OK')
            if a['H']=='NN':tags.append('H_bad')
            if a['clean']:tags.append('cap_clean')
        if gr in ['Y','N']and norm(a['H']) in ['Y','N']:tags.append(norm(a['H'])+'_'+gr)
        tags+= [k+'_'+m['source'] for k in tags]
        if gr=='N':
            tags+=['unused_bad']
            if a['label']=='-':tags.append('unused_bad_reversed')
            if a['repeated']:tags.append('unused_bad_repeat')
            if a['strict']:tags.append('unused_bad_strict')
        for k in tags:tables[k].append((D[0],S[0],T[0],raw[0],len(z),rel[0]))
    sizes[len(hp)]+=1
assert len(seen)==825 and seen==set(picks) and audit['archives']==556 and audit['flip_0']==0
assert tables.keys()==base['groups'].keys()
for tag,vv in tables.items():
    for col,mtr in enumerate(metrics):
        for branch in ('all','positive_D'):
            n=base['groups'][tag][mtr][branch]
            vals=[(d[col],s[col],t[col],a[col])for d,s,t,a,_,_ in vv if branch=='all'or d[col]>0]
            assert len(vals)==n['n']
            if vals:
                d,s,t,a=np.array(vals).T
                assert n['t_positive']==sum(t>0)and n['s_positive']==sum(s>0)
                assert n['t_greater']==sum(t>s)and n['t_and_raw_greater']==sum((a>s)&(t>s))
                assert n['s_nonpositive_t_positive']==sum((s<=0)&(t>0))
                for lab,xx in zip(['D','S','T','direct'],[d,s,t,a]):eq(n['mean'][lab],np.mean(xx),'aggregate')
        if tag not in ('N_Y','Y_N','N_N','Y_Y','all'):continue
        c=com[tag]if tag=='all'else com['by_grade'][tag];g=c[mtr];assert len(vv)==c['n']and sum(x[4]for x in vv)==c['comparisons']
        votes=collections.Counter(np.sign(x[1][col])for x in vv)
        hi=votes[1];lo=votes[-1];tot=hi+lo
        assert hi==g['advantaged']and lo==g['disadvantaged']
        eq(g['p'],min(1.,2*sum(math.comb(tot,n)for n in range(min(hi,lo)+1))/(2**tot)),'signp')
        assert g['newly_ahead']==sum(x[-1][col,0]<=0<x[-1][col,1] for x in vv)and g['fell_behind']==sum(x[-1][col,1]<=0<x[-1][col,0] for x in vv)
out=dict(passed=True,verification='separate suffix splits and joins plus target logit minus log partition',sources=len(M),verified_panels=len(tables),pins=len(pins),used_members=len(used),eligibility=dict(sorted(sizes.items())),checks=dict(audit),max_abs=dict(err),script=dig(Path(__file__).read_bytes()),new_inference=0)
data=(json.dumps(out,sort_keys=True,indent=1)+'\n').encode()
p=C/'independent-comparisons.json'
if not p.exists():p.write_bytes(data)
assert p.read_bytes()==data
print(out)
