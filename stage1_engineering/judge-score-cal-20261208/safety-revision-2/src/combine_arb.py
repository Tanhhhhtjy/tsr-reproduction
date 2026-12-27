"""Carry forward actual C votes; re-key only actual adjudications, retaining signed provenance."""
from common import *
from review_io import once,release,load_votes
def main():
    d=OUT/'rounds/r1'
    if not (d/'alignment.json').exists():return
    a,b=load_votes('r1','a'),load_votes('r1','b');diff={k for k in a if a[k]!=b[k]}
    if not diff:return
    tags=['r1-priority']+[p.name for p in sorted((OUT/'rounds').glob('r1-mid*'))]
    adjudicated={};submissions={}
    for tag in tags:
        folder=OUT/'rounds'/tag
        if not (folder/'decisions.json').exists():return
        for side,final in [('a',a),('b',b)]:assert all(final[k]==v for k,v in read(folder/f'own-{side}.json').items())
        if (folder/'release-c.json').exists():
            v=load_votes(tag,'c');assert v.keys()<=diff and not adjudicated.keys()&v.keys()
            adjudicated.update(v);submissions[tag]=fh(OUT/'votes'/f'{tag}-c.json')
    left=diff-set(adjudicated)
    if left:
        tag='r1-remainder';release(tag,'c',left)
        if not (OUT/'votes'/f'{tag}-c.json').exists():return
        v=load_votes(tag,'c');assert v.keys()==left;adjudicated.update(v);submissions[tag]=fh(OUT/'votes'/f'{tag}-c.json')
    assert adjudicated.keys()==diff
    mp=read(OUT/'private/r1-c.json');assert set(mp.values())==diff
    once(OUT/'votes/r1-c.json',{i:adjudicated[k] for i,k in mp.items()})
    once(d/'c-provenance.json',dict(joined=fh(OUT/'votes/r1-c.json'),sources=submissions,total=len(diff)))
if __name__=='__main__':main()
