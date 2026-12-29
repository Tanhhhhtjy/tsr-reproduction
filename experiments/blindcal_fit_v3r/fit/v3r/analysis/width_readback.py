"""Describe committed pool predictions only, keeping the original 0.30 boundary.
No resampling, ranking, new outcomes or external source reads.
"""
from pathlib import Path
from collections import Counter
import sys
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parent/'src'))
import fit_common as c

def summary():
    c.clear_devices()
    cam=c.read(c.V3/'FIT_SUMMARY.json')
    assert cam['panels_measured']==4
    z=cam['evaluation'];e=z['final'];p=z['metrics']
    assert e['complete'] and e['independent']['official_vs_frozen']=='agree'
    base=c.RUN/'evaluation'
    truth=c.check_frozen(base/'authorized-join.json',e['digests']['authorized-join.json'])
    assert truth['seal']==c.idh(c.read(base/'seals/outputs.json'))
    rows=c.check_frozen(base/'judgments.json',e['digests']['judgments.json'])
    assert len(rows)==1276
    source=truth['archive']
    def slice_for(keys,votes,expected):
        cells={label:Counter()for label in ('wide','narrow','invalid','total')}
        for k in keys:
            r=rows[k]
            x=r['delta']
            category='invalid' if x is None else 'wide' if abs(x)>=.30 else 'narrow'
            vote=votes.get(k,{}).get('votes')
            judge=vote[0] if vote and vote[0]*vote[1]==1 else None
            first = x is not None and r['f'] > 0 and r['r'] > 0
            second = x is not None and r['f'] < 0 and r['r'] < 0
            assert int(first)+int(second)==int(r['order_class']=='opposite')
            for cell in (cells[category],cells['total']):
                cell.update(prefer_first=int(first),prefer_second=int(second))
                cell.update(n=1,same=int(r['order_class']=='same'),opposite=int(r['order_class']=='opposite'),
                            tied=int(r['order_class']=='tie'),invalid=int(x is None),consensus=int(judge is not None),
                            agrees=int(judge is not None and x is not None and x*judge>0))
        for m in cells.values():
            assert m['opposite']==m['prefer_first']+m['prefer_second']
            assert m['n']==m['same']+m['opposite']+m['tied']+m['invalid']
        counts=cells['total']
        for item,prior in dict(n='n',same='strict_same',opposite='flips',tied='ties',invalid='invalid',consensus='consensus',agrees='matches').items():
            assert counts[item]==expected[prior],(item,expected[prior])
        assert (cells['wide']['n'],cells['wide']['opposite'])==(expected['wide'],expected['wide_flips'])
        return cells
    obj={}
    for name,stats,votes in [('pool',p['pool_detail'],source['agreed']),('diverse',p['diverse']['default'],source['diverse']),('brief',p['diverse']['brief'],source['diverse'])]:
        obj[name]=slice_for([k for k,x in rows.items() if x['kind']==name],votes,stats)
    assert [obj[k]['total']['n']for k in ('pool','diverse','brief')]==[315,193,108]
    return dict(decision=c.hashfile(base/'decision.json'),evidence=e['digests']['judgments.json'],fixed_cut=.30,
                note='Descriptive only. Missing directions remain in their own bucket. Positive agreement needs two non-tied votes and a strictly matching score direction.',
                counts=obj)
if __name__=='__main__':
    z=summary()
    c.write(H/'width_readback.json',z)
    print(c.compact(z))
