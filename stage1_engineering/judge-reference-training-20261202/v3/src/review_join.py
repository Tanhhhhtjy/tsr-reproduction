"""Post-freeze private join. This command is never invoked by static preflight."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from eligibility import *
def join(submissions,accepted_sha):
    if sha(V/'protocol.json')!=accepted_sha:raise ValueError('INCOMPLETE unfrozen protocol')
    pub,obj=read(P/'public.json'),read(P/'objective.json')
    expected={r['id']:h(r['question']) for r in pub+obj}
    sealed=read(E/'packets.json')
    ballots=[];identities=set()
    for role in ('a','b'):
        pkt=P/f'staged-{role}.jsonl';mp=P/f'map-{role}.jsonl'
        if sha(pkt)!=sealed['info'][role]['packet'] or sha(mp)!=sealed['info'][role]['mapping'] or {r['id']:r['question_sha256'] for r in lines(mp)}!=expected:raise ValueError('INCOMPLETE private identity map')
        votes,receipt=submissions[role]
        identity=receipt['independent_reviewer_id']
        if not isinstance(identity,str) or not identity.strip() or identity in identities or receipt.get('fresh_and_independent') is not True:
            raise ValueError('INCOMPLETE reviewer provenance')
        identities.add(identity)
        ballots.append(align(pkt,mp,votes,receipt,accepted_sha))
    a,b=ballots;stats=assess(pub,obj,a,b)
    if not (stats['public_gate'] and stats['attribute_gate'] and stats['program_joint']==492):
        return dict(state='STOP_D0',stats=stats)
    eligibility_rows={k:eligibility(a[k],b[k]) for k in expected}
    try: selections={s:choose(pub,eligibility_rows,s) for s in QUOTAS}
    except ValueError as e:
        return dict(state='STOP_D0',reason=str(e),stats=stats)
    return dict(state='READY_TARGET_PREPARATION_ONLY',stats=stats,selected=selections,training_boundary_cases=disputes(pub,a,b))
