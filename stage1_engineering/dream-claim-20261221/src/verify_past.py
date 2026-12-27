"""Check all 12,250,000 mixed sets via direct slot arrays. Does not call the extrema compression or pair builder."""
from pathlib import Path
import hashlib,os,sys,json,math,itertools,collections,time
import numpy as np
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];P=R.parents[1];C=R/'checks'
def sha(v):return hashlib.sha256(v).hexdigest()
def h(p):return sha(p.read_bytes())
def read(p):return json.loads(p.read_bytes())
def same(a,b):assert math.isclose(a,b,rel_tol=1e-11,abs_tol=1e-9),(a,b)
def raw():
    a=read(C/'past.json');b=read(C/'fixed-seven.json')
    out=read(C/'past-rows.json');mix=read(C/'fixed-seven-rows.json')
    assert h(C/'past.json')==b['pins'] and h(C/'past-rows.json')==b['base']
    assert h(R/'src/fixed_seven.py')==b['script'] and h(P/'analysis'/R.name/'PAST_BUDGET.md')==b['plan']
    for k,v in a['source'].items():assert h(P/k)==v
    def original(x):return read(P/next(k for k in a['source'] if k.endswith('1_'+x+'_judgement.json')))
    c=original('chosen');r=original('rejected')
    assert len(mix)==len(c)==len(r)==len(out)==5000
    return c,r,a,b,out,mix
def brute(scores,lengths,normal,idx):
    values=scores[idx]
    is_current=idx<7
    hi=np.where(is_current&np.isfinite(values),values,-999.).max(1)
    lo=np.where(np.isfinite(values),values,999.).min(1)
    legal=hi>lo
    okp=(values==hi[:,None])&is_current&(lengths[idx]<=2500)
    okn=values==lo[:,None]
    on_current=np.any(okn&is_current,axis=1)
    okn[on_current]&=is_current[on_current]
    legal&=okp.any(axis=1)&okn.any(axis=1)
    row=np.arange(len(idx))
    pos=idx[row,okp.argmax(axis=1)];neg=idx[row,okn.argmax(axis=1)]
    retry=np.flatnonzero(legal&(normal[pos]==normal[neg]))
    for j in retry:
        possible=[(u,v) for u in idx[j,okp[j]] for v in idx[j,okn[j]] if normal[u]!=normal[v]]
        if not possible:legal[j]=False
        else:pos[j],neg[j]=possible[0]
    return legal,pos,neg
def metrics(ok,a,b,lengths,scores,base):
    pos=a[ok];neg=b[ok];gap=lengths[pos]-lengths[neg];dif=scores[pos]-scores[neg]
    n=len(gap)
    return dict(added=int(not base)*n,overlap=int(base)*n,lost=int(base)*(len(ok)-n),past_R=int((neg>=7).sum()),sum=int(gap.sum()),sum_abs=int(np.abs(gap).sum()),
       longer=int((gap>0).sum()),long_pos=int((gap>100).sum()),long_reject=int((lengths[neg]>2500).sum()),
       near100=int((np.abs(gap)<=100).sum()),gap_1=int((dif==1).sum()),gap_total=float(dif.sum()),**{'in':n})
def run():
    t=time.monotonic();c,r,a,b,original,mixed=raw()
    cols=np.array([u+v for k in (3,4) for u in itertools.combinations(range(7),k) for v in itertools.combinations(range(7,14),7-k)])
    assert cols.shape==(2450,7) and len(set(map(tuple,cols)))==2450
    only=np.arange(7).reshape(1,7);all14=np.arange(14).reshape(1,14)
    outcomes=collections.defaultdict(lambda:collections.defaultdict(collections.Counter))
    counts=collections.Counter(x['prompt'] for x in c)
    bins=collections.defaultdict(list)
    for i,(now,old,org,fix) in enumerate(zip(c,r,original,mixed,strict=True)):
        assert i==org['i']==fix['i'] and org['q']==sha(now['prompt'].encode()) and now['prompt']==old['prompt']
        ss=now['responses']+old['responses']
        scores=np.array(now['scores']+old['scores'],float);ls=np.array(list(map(len,ss)));lookup={}
        nm=np.array([lookup.setdefault(v.strip(),len(lookup)) for v in ss])
        for version,ids in [('M1',only),('D1',all14)]:
            ok,u,v=brute(scores,ls,nm,ids);j,k=u[0],v[0];published=org[version]
            assert ok[0]==('d' in published)
            if ok[0]:
                assert scores[j]>scores[k] and nm[j]!=nm[k]
                assert published==dict(H=sha(ss[j].encode()),R=sha(ss[k].encode()),h=ls[j],r=ls[k],s='Mi' if k<7 else 'M0',d=ls[j]-ls[k],hi=scores[j],lo=scores[k])
        base='d' in org['M1'];full='d' in org['D1']
        assert base==fix['current_valid'] and (counts[now['prompt']]==1)==fix['single']==org['single']
        name='same' if base and full and org['M1']==org['D1'] else 'replace_R' if base and full and org['M1']['H']==org['D1']['H'] else 'added' if full and not base else 'neither' if not base and not full else 'other'
        assert name==org['class_id']==fix['category']
        if name=='added':
            assert org['M1']['reason']=='nonpositive_score_gap' and np.isfinite(scores[:7]).all() and scores[:7].max()==scores[:7].min()
        for group in ['all','audited' if org['meta'] else 'other']+(['one_off'] if org['single'] else []):bins[group].append(org)
        ok,u,v=brute(scores,ls,nm,cols)
        for k,sl,label in [('c3',slice(0,1225),'three_current'),('c4',slice(1225,2450),'four_current')]:
            d=metrics(ok[sl],u[sl],v[sl],ls,scores,base)
            assert collections.Counter(d)==collections.Counter(fix[k]),(i,k)
            for typ in ['all']+(['single'] if fix['single'] else []):
                for tag in ('mixed',label):outcomes[typ][tag].update(d)
    for typ,grp in outcomes.items():
        for arm,tot in grp.items():
            s=b[typ][arm];assert tot==collections.Counter(s['integers'])
            m=2450 if arm=='mixed' else 1225
            same(s['mix'],tot['in']/m);same(s['net'],(tot['added']-tot['lost'])/m)
            for k,v in s['if_kept'].items():same(v,tot[k]/tot['in'])
    for group,rows in bins.items():
        facts=a['groups'][group]
        assert facts['counts']==collections.Counter(x['class_id'] for x in rows)
        assert facts['m1_full']==sum(x['current_all_5'] for x in rows)
        for k,fn in [('d',lambda p:p['d']),('r',lambda p:p['r']),('h',lambda p:p['h']),('longer',lambda p:p['d']>0),('long',lambda p:p['d']>100)]:
            actual=[fn(x['D1']) for x in rows if 'd' in x['D1']]
            orig=[fn(x['M1']) for x in rows if 'd' in x['M1']]
            s=facts['account'][k]
            same(s['D1'],np.mean(actual));same(s['only_M1'],np.mean(orig))
            alternate=[fn(x['D1']) if x['class_id']=='added' else fn(x['M1']) for x in rows if 'd' in x['D1']]
            same(s['replacement'],np.mean(actual)-np.mean(alternate));same(s['entered'],np.mean(alternate)-np.mean(orig))
            same(s['change'],s['replacement']+s['entered']);same(s['dropped'],0)
    o=dict(ok=True,rows=len(c),sets=cols.shape[0]*len(c),full_and_current_preserved=len(c)*2,
      passes='direct uncompressed permutations and anchored signed means, including repeated-prompt sensitivity',checker=h(Path(__file__)),pins={name:h(C/(name+'.json')) for name in ('past','past-rows','fixed-seven','fixed-seven-rows')})
    dst=C/'past-verification.json'
    if not dst.exists():dst.write_text(json.dumps(o,indent=1,sort_keys=True)+'\n')
    assert read(dst)==o
    print(o,'seconds',round(time.monotonic()-t,2))
if __name__=='__main__':run()
