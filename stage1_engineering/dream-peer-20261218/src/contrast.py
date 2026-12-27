"""Match existing single-answer rationale hashes only. No new preference judgments."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,A,G,T,read,pin,seen,save,Counter,h,P
def case_data():
    pin(A/'CONTRAST_PLAN.md');pin(Path(__file__).resolve())
    c=read(R/'checks/feasibility.json')['manifest']
    eligible=[x for x in c if not x['training_overlap'] and not x['compared_prior'] and x['type'] in ('YN','NY')]
    assert len(eligible)==56
    zz=read(T/'checks/intake.json')
    ix={r['q']:i for i,r in zz.items() if 'q' in r and i in readset}
    needed={(ix[x['q']],x[k]) for x in eligible for k in ('prior','rival')}
    assert len(needed)==112
    notes={}
    for root,phase in [(T,'candidate'),(G,'supply')]:
        z=root/'private'/(phase+'-map.json')
        mapping=read(z);pack=read(root/'checks'/(phase+'-pack.json'))
        assert pack['map_sha']==seen[str(z.relative_to(P))]
        for team,members in enumerate(pack['teams']):
            for name in members:
                ids=[]
                for bid,(i,rel) in mapping[name].items():
                    if i not in readset:continue
                    m=(i,zz[i]['hashes'][rel] if root==T else rel)
                    if m in needed:ids.append((bid,m))
                if not ids:continue
                z=root/'review'/name/'votes.json'
                v=read(z);r=read(z.with_name('receipt.json'))
                assert r['votes']==seen[str(z.relative_to(P))]
                for bid,m in ids:
                    assert (m,team) not in notes
                    notes[m,team]=v[bid]
    assert len(notes)==224
    pairs=[]
    for x in sorted(eligible,key=lambda d:h('reason-group|'+d['q'])):
        i=ix[x['q']];book={}
        for k,kind in zip(('prior','rival'),x['type']):
            m=(i,x[k])
            z=[notes[m,team] for team in (0,1)]
            assert [t[0] for t in z]==[kind,kind]
            book[kind]=[t[1] for t in z]
        pairs.append((x['q'],x['type'],book['N'],book['Y']))
    return pairs
def main():
    data=case_data()
    if sys.argv[1]=='view':
        for j in range(int(sys.argv[2]),int(sys.argv[3])):
            print(j,' / '.join(data[j][2]),' ↔ ',' / '.join(data[j][3]))
        return
    labels=[]
    for ln in pin(R/'checks/contrast-codes.txt').decode().splitlines():
        if not ln:continue
        n,*items=ln.split();assert int(n)==len(labels)
        labels.extend(items)
    records=[]
    for j,((q,src,n,y),lab) in enumerate(zip(data,labels,strict=True)):
        assert len(lab)==3 and lab[2] in 'DOTX' and set(lab[:2])<=set('MFIQU')
        records.append(dict(seq=j,q=q,group=src,negative=lab[:2],relation=lab[2],hashes=[h(t) for t in n+y]))
    result={}
    for group in ('NY','YN','all'):
        s=[x for x in records if group=='all' or x['group']==group]
        result[group]=dict(n=len(s),relations=Counter(t['relation'] for t in s),types=Counter(''.join(sorted(t['negative'])) for t in s),
                 F_both=sum(x['negative']=='FF' for x in s))
    print(result)
    save('checks/contrast.json',dict(results=result,records=records,pins=seen))
if __name__=='__main__':
    readset=set(read(G/'rows.json'))
    main()
