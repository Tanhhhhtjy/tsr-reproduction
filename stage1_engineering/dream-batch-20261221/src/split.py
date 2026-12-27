"""Accounting only. Split a single cross-generation contrast without fitting a new slope."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bind import *
from fractions import Fraction as F
import numpy as np
read(A/'SPLIT.md','6349cc53070269f677e4f22059cdfd361907a000cc1e9b341dcf60d928effab6')
g=json.loads(read(C/'global.json','e240d256add243d4ce1c53c4bbacd488a8b2a74adfd46d637275d885e0c7a043'))
l=json.loads(read(C/'local.json','a1d9f79386506d35a9fbeeb857a5a7c7f777c8dc9393742a026784ea688b3da9'))
pairs=json.loads(read(C/'adjacent.json',g['details']))['Mf1']['pairs']
blocks=json.loads(read(C/'blocks.json',get('binding')['rows']))['Mf1']
def vec(name):return np.array([r[name]for r in pairs],float)
def regression():
    Z=np.column_stack([np.ones(len(pairs))]+[vec(k)for k in ('gap','ht','rt','abs_gap')])
    Q,_=np.linalg.qr(Z,mode='reduced')
    def resid(x):return x-Q@(Q.T@x)
    y=resid(vec('loss4')/10000);x=resid(vec('n'))
    assert np.allclose(vec('added')+vec('replaced'),vec('n'))
    b={k:float(np.dot(resid(vec(k)),y)/np.dot(x,x))for k in ('added','replaced','n')}
    assert abs(b['added']+b['replaced']-b['n'])<1e-13
    assert abs(b['n']-g['arms']['Mf1']['comparison']['fit']['all']['delta_loss_per_cross'])<1e-12
    return dict(parts=b,fractions={k:b[k]/b['n']for k in ('added','replaced')})
def pieces(mode):
    z=l['arms']['Mf1'][mode]
    def key(x):
        if mode=='simple':return ()
        return (x['hi'],x['lo'],(x['letters']>100)-(x['letters']< -100))
    out={}
    for col in ('added','replace_R','same'):
        outs=[]
        for j,row in enumerate(blocks):
            data=row['records']; ranks=[x for x in data if not x['rank']]
            local=sum(x['kind']==col for x in ranks)
            exp=F(0)
            for entry in ranks:
                match=[x for x in data if key(x)==key(entry)]
                exp+=F(sum(x['kind']==col for x in match),len(match))
            w=row['k']-F(z['weights']['k_total'][j//41],41)
            outs.append(dict(k=row['k'],observed=local,exp=exp,value=w*(local-exp)))
        b=[]
        for k in range(5):
            a=[v for v in outs if v['k']==k]
            b.append(dict(k=k,observed=sum(v['observed']for v in a),expected=float(sum(v['exp']for v in a)),contribution=float(sum(v['value']for v in a))))
        contrib=sum(w['value'] for w in outs)
        out[col]=dict(by_k=b,T=float(contrib),share_of_cross=float(contrib)/z['excess'])
    assert abs(out['added']['T']+out['replace_R']['T']-z['excess'])<1e-11
    assert abs(sum(x['T']for x in out.values()))<1e-11
    return out
parts=regression();local={k:pieces(k)for k in ('simple','strata')}
print('global',parts)
for k in local:
    for s,v in local[k].items():
        print(k,s,v['T'],v['share_of_cross'],'4 of 4',v['by_k'][4])
print('parts',put('parts',dict(global_account=parts,local=local,pins=pins,code=src('split.py'))))

