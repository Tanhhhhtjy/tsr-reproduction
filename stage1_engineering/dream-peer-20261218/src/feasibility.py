"""Metadata only. No packets, predictions or model calls."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,A,O,T,d,h,pin,seen,read,save,Counter
def prob(n,k,p):return sum(math.comb(n,j)*p**j*(1-p)**(n-j) for j in range(k,n+1))
def count(items):
    pos=[x for x in items if x['type'] in ('NY','YN')]
    n=len(pos)
    threshold=next(k for k in range(n+1) if prob(n,k,.5)<=.05)
    return dict(roots=len(items),bytype=Counter(x['type'] for x in items),opposite=n,
      always_keep=sum(x['type']=='YN' for x in pos),always_switch=sum(x['type']=='NY' for x in pos),
      shorter=sum(x['Y_length']<x['N_length'] for x in pos),longer=sum(x['Y_length']>x['N_length'] for x in pos),
      equal=sum(x['Y_length']==x['N_length'] for x in pos),near100=sum(abs(x['Y_length']-x['N_length'])<=100 for x in pos),
      chance_threshold=threshold,alpha=prob(n,threshold,.5),
      power={str(p):prob(n,threshold,p) for p in [.55,.6,.65,.7,.75]})
def main():
    pin(Path(__file__).resolve());pin(A/'FEASIBILITY.md')
    old={x['root']:x for x in read(R/'checks/joined.json') if x['arm']=='old_h'}
    hist=read(d('history-read')/'inputs/mapping.json')
    cmp=read(O/'private/links.json')
    intake=read(T/'checks/intake.json')
    assert set(old)==set(hist)==set(cmp) and len(old)==140
    out=[];omitted=Counter()
    for i,x in old.items():
        z=hist[i];op=cmp[i];w=intake[i]
        assert x['q']==op['q']==z['prompt']==w['q']
        assert x['top'][0]['hash']==z['selectedH']==op['tags']['H']==w['hashes']['H']
        if x['k']<3:omitted['size']+=1;continue
        if x['head']=='U':omitted['unclear']+=1;continue
        base=x['top'][0];others=[y for y in x['top'][1:] if y['grade']!='U']
        if not others:omitted['no_definite_rival']+=1;continue
        choose=lambda y:(y['grade']==x['head'],h('dream-peer-contrast|20261218|'+x['q']+'|'+y['hash']))
        target=min(others,key=choose)
        lab=x['head']+target['grade']
        def eq(a,b):return {a,b}=={base['hash'],target['hash']}
        dup=[s for s in op['labels'] if eq(*[op['tags'][l] for l in s])]
        m=w['hashes']
        if any(eq(m['B'],m.get(y)) for y in ('H','S')):dup.append('menu')
        rec=dict(q=x['q'],prior=base['hash'],rival=target['hash'],k=x['k'],type=lab,training_overlap=bool(z['early_match']),compared_prior=dup)
        if lab in ('NY','YN'):
            for y in [base,target]:rec[y['grade']+'_length']=y['chars']
        out.append(rec)
    assert len(set(x['q'] for x in out))==len(out)
    results=dict(dropped=omitted,seen_pair=sum(bool(x['compared_prior']) for x in out),earlier_training=sum(x['training_overlap'] for x in out),
        all=count(out),clean=count([x for x in out if not x['training_overlap'] and not x['compared_prior']]))
    print(results)
    save('checks/feasibility.json',dict(pins=seen,metadata_only=True,results=results,manifest=out))
if __name__=='__main__':main()
