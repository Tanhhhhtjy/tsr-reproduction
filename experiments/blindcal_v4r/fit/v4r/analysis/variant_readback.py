"""Post-decision description from saved predictions. Never derives answers or changes a score."""
from pathlib import Path
from collections import Counter, defaultdict
import sys
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parent/'src'))
import fit_common as c
from panel_episode import expected

def compare():
    c.clear_devices()
    d=c.RUN/'evaluation'
    final=c.read(d/'decision.json')
    assert final['complete'] and final['independent']['official_vs_frozen']=='agree'
    def checked(name):return c.check_frozen(d/name,final['digests'][name])
    signed=checked('authorized-join.json')
    seal=checked('seals/outputs.json')
    assert signed['seal']==c.idh(seal)
    work=c.check_frozen(d/'work.json',c.read(d/'registry.json')['sha'])
    rows=checked('judgments.json')
    reads=c.read(d/'panel-readings.json')
    assert c.idh(reads)==seal['outputs'] and c.idh(work['pairs'])==seal['edges']
    groups=defaultdict(list)
    for k,x in rows.items():
        if x['kind']!='closed':continue
        label=signed['archive']['labels'][k]
        edge=work['pairs'][k];qid=edge['qid']
        assert x['winner']==label['winner'] and x['source']==label['source']
        note=work['notes'][qid]
        ref=note['value']if x['route']=='Reference'else None
        a,b=[reads[expected(qid,k,j)]['claims']for j in range(2)]
        assert (a is None and b is None) if ref is None else (a==b[::-1])
        ids=tuple(c.th(work['candidates'][item]['text']) for item in edge['cids'])
        assert len(set(ids))==2
        chosen=None if x['delta'] in (None,0)else ids[int(x['delta']<0)]
        outcome=ids[x['winner']]
        hit=[ids[j] for j,z in enumerate(a or [])if z and z!='NONE' and z==ref]
        match=hit[0]if len(hit)==1 else None
        assert (chosen==outcome)==x['pass_view']
        groups[x['source']].append(dict(family=label['family'],ref=ref,ids=set(ids),winner=outcome,
            chosen=chosen,correct=x['pass_view'],claims=dict(zip(ids,a or [])),match=match))
    assert len(groups)==192
    out=defaultdict(Counter)
    for aa in groups.values():
        l,r=aa
        assert l['family']==r['family']
        same=l['ids']==r['ids']
        both_obj=all(v['ref'] is not None for v in aa)
        equal=both_obj and l['ref']==r['ref']
        flip=same and l['winner']!=r['winner']
        fixed=flip and l['chosen'] is not None and l['chosen']==r['chosen']
        unique=both_obj and all(v['match'] is not None for v in aa)
        replicated=unique and all(v['match']==v['chosen'] for v in aa)
        const=equal and both_obj and same and l['claims']==r['claims']
        n=sum(v['correct']for v in aa)
        for g in ('all',l['family']):
            out[g].update(sources=1,identical_pair=int(same),opposite_gold_same_texts=int(flip),
                two_reference=int(both_obj),equal_reference=int(equal),same_choice_despite_flip=int(fixed),
                identical_claims_and_reference=int(const),constant_match_flow=int(const and replicated and fixed),
                wrong_side_only=sum(v['match']is not None and v['match']!=v['winner'] for v in aa),
                errors_following_wrong_side=sum(v['match']is not None and not v['correct'] and v['match']==v['chosen']for v in aa),
                neither_correct=int(n==0),one_correct=int(n==1),two_correct=int(n==2))
    total=out['all']
    assert total['two_correct']==checked('panels.json')['closed'][0]
    assert total['one_correct']+2*total['two_correct']==final['diagnostics']['closed_views_correct']
    eq=c.read(H/'reference_consistency.json')['by_view'].get('loser_only',{})
    assert total['wrong_side_only']==eq.get('views',0)
    return dict(decision=c.hashfile(d/'decision.json'),scope='Descriptive only. Equality is literal on model-emitted strings. No new label access, rescoring, threshold, or causal decomposition.',
                by_source=out)
if __name__=='__main__':
    z=compare()
    c.write(H/'variant_readback.json',z)
    for name,cnt in sorted(z['by_source'].items()):print(name,*cnt.values())
    print(list(z['by_source']['all']))
