"""Python 3.8+ standard library only. Run in the same folder as paired-cells.csv or pass its path."""
import csv, json, math, sys
from pathlib import Path
from collections import Counter
LABELS={'SELECTED','MISSED','EMPTY','UNRESOLVED','NEGATIVE'}
GROUPS=('concept','plan','creative')
def calculate(rows):
    total=sum(rows.values())
    assert total>0
    out={}
    for key,positive in [('cover',{'SELECTED','MISSED'}),('choose',{'SELECTED'}),('miss',{'MISSED'})]:
        tab=Counter()
        for (left,right),n in rows.items():
            tab[(left in positive,right in positive)] += n
        old,new=tab[True,False],tab[False,True]
        discord=old+new
        p=min(1.,2*sum(math.comb(discord,j) for j in range(min(old,new)+1))/2**discord)
        out[key]={'n':total,'both':tab[True,True],'h':old+tab[True,True],'b':new+tab[True,True],
                'loss':old,'gain':new,'net':new-old,'neither':tab[False,False],
                'delta_pp':100*(new-old)/total,'p_two_sided':p,'positive':new>old and p<=0.05}
    assert out['cover']['net']==out['choose']['net']+out['miss']['net']
    return out
def replay(file):
    by={i:Counter() for i in GROUPS}
    with Path(file).open('r',encoding='utf-8',newline='') as f:
        lines=csv.reader(f)
        assert next(lines)==['stratum','M1','Mf1','questions']
        for stratum,old,new,n in lines:
            assert old in LABELS and new in LABELS and int(n)>0 and not by[stratum][old,new]
            by[stratum][old,new]=int(n)
    out={k:calculate(v) for k,v in by.items() if v}
    out['paired']=calculate(sum(by.values(),Counter()))
    return out
if __name__=='__main__':
    p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name('paired-cells.csv')
    print(json.dumps(replay(p),indent=2,sort_keys=True))
