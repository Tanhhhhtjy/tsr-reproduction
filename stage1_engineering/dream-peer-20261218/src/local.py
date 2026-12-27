"""Read only old M1 vocab targets after locking analyst-chosen text positions."""
import sys,io,hashlib,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,E,A,d,read,pin,save,seen,P,h,Counter
import numpy as np
D=d('history-read')
def sha(b):return hashlib.sha256(b).hexdigest()
def window(lp):
    n=len(lp);width=min(n,24)
    arr=np.convolve(-np.array(lp,dtype=np.float64),np.ones(width),mode='valid')/width
    j=int(arr.argmax())
    return dict(n=n,L=width,start=j,end=j+width,surprise=float(arr[j]),ties=int((arr==arr[j]).sum()))
def match(w,p):
    l,n=w['L'],w['n']
    assert 0<=p<n
    ways=min(p,n-l)-max(0,p+1-l)+1
    return dict(point=p,hit=w['start']<=p<w['end'],first=p<l,last=p>=n-l,
        ways=ways,windows=n-l+1,uniform=ways/(n-l+1))
def estimate(vals):
    if not vals:return dict(n=0)
    v=np.array([[float(item['locate'][k]) for k in ['hit','first','last','uniform']] for item in vals])
    rate=v[:,0]-v[:,3];g=np.random.default_rng(20261218)
    ci=np.quantile(rate[g.integers(0,len(rate),(20000,len(rate)))].mean(axis=1),[.025,.975])
    return dict(n=len(vals),actual=int(v[:,0].sum()),opening=int(v[:,1].sum()),ending=int(v[:,2].sum()),
        random=float(v[:,3].sum()),vs_random=float(rate.mean()),ci_vs_random=ci.tolist(),
        selected_at_first=sum(z['N']['start']==0 for z in vals),
        ties=sum(z['N']['ties']>1 for z in vals))
def policy(sub):
    return dict(n=len(sub),kept_good=sum(x['prior']=='Y' for x in sub),shorter=sum(x['ok_shorter'] for x in sub),
                selected_good=sum(x['ok_select'] for x in sub),improved=sum(x['ok_select'] and x['prior']=='N' for x in sub),
                damaged=sum(not x['ok_select'] and x['prior']=='Y' for x in sub),
                better_than_short=sum(x['ok_select'] and not x['ok_shorter'] for x in sub),
                worse_than_short=sum(not x['ok_select'] and x['ok_shorter'] for x in sub))
def main():
    pin(Path(__file__).resolve());pin(A/'LOCAL_PLAN.md')
    for n in [6,24,25,49,67]:
        w=window([-2]*n);assert w['start']==0 and w['ties']==n-w['L']+1
        for p in range(n):
            m=match(w,p);assert m['ways']==sum(p in range(i,i+min(n,24)) for i in range(m['windows']))
    lock=pin(R/'checks/local-pre.sha256').decode().split();assert lock==['865ab0315d1a5598a9e2afc23fe272ba961b3dcb31df079f258aaa7857f6eed1','checks/local-bound.json']
    data=read(R/lock[1])['events'];assert seen[str((R/lock[1]).relative_to(P))]==lock[0]
    manifest=pin(D/'SHA256SUMS');assert sha(manifest)=='801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28'
    refs={z[1]:z[0] for ln in manifest.decode().splitlines() if (z:=ln.split())}
    def source(path):
        b=pin(D/path);assert refs[path]==sha(b)
        return b
    import json
    rows={r['id']:r for r in json.loads(source('raw/M1.json'))['rows']}
    layouts=json.loads(source('inputs/layouts.json'))
    out=[]
    for u in data:
        i=u['root'];raw=source(f'raw/M1/{i}.npz');l=layouts[i]
        meta=rows[i];assert sha(raw)==meta['archive']
        with np.load(io.BytesIO(raw),allow_pickle=False) as bag:
            lines=bag['log']
        assert meta['scored']==len(lines)
        a=dict(seq=u['seq'],q=u['q'],prior=u['prior'],prompt_trim=u['prompt_trim'],stance=u['stance'],
               length_gap=u['Y']['chars']-u['N']['chars'])
        for k in ['N','Y']:
            j=next(j for j,c in enumerate(l['candidates']) if c['answer']==u[k]['answer'])
            b=l['candidates'][j];ref=meta['answers'][j]
            start=sum(len(s['suffix']) for s in l['candidates'][:j])
            assert ref['answer']==b['answer'] and ref['n']==len(b['suffix'])==u[k]['offset']+u[k]['n']+3
            lp=lines[start:start+ref['n'],2].astype(np.float64)
            assert np.isfinite(lp).all() and lp.sum()==ref['logp'] and lp.max()<1e-5
            values=lp[u[k]['offset']:-3]
            w=window(values)
            a[k]=w
            if k=='N' and u['focus']:
                p=u['focus']['token'];assert b['suffix'][p+u[k]['offset']]==u['focus']['tid']
                a['locate']=match(w,p)
        a['ok_shorter']=a['length_gap']<0 if a['length_gap']!=0 else a['prior']=='Y'
        e=a['Y']['surprise']-a['N']['surprise']
        a['ok_select']=e<0 if e!=0 else a['prior']=='Y';a['tie']=e==0
        out.append(a)
    loo=[r for r in out if r.get('locate')]
    stats=dict(located=estimate(loo),multiple=estimate([v for v in loo if v['locate']['windows']>1]),
        untrimmed_multiple=estimate([v for v in loo if v['locate']['windows']>1 and not v['prompt_trim']]),
        focal_relations=Counter(x['stance'] for x in out),stances_by_side={k:Counter(x['stance'] for x in out if x['prior']==k) for k in 'NY'},
        select=policy(out),equal100=policy([v for v in out if abs(v['length_gap'])<=100]),whole=policy([v for v in out if not v['prompt_trim']]),
        tied_pairs=sum(x['tie'] for x in out),body_tokens=sum(v[k]['n'] for k in 'NY' for v in out))
    print(stats)
    save('checks/local.json',dict(stats=stats,events=out,pins=seen))
if __name__=='__main__':main()
