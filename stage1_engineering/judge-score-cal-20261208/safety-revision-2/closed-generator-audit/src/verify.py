"""Offline integration tests. Use hashes for real rows and invented fixtures for callback tests."""
from copy import deepcopy
from collections import Counter
from prepare import OUT, V2, SUP, read, pin, votes_permit, save
from restored_guard import Admission
from packet import checksum

def deny(fn):
    try: fn()
    except (PermissionError,ValueError):return
    raise AssertionError('unexpected grant')

def main():
    p=read(OUT/'protocol-supplement.json'); prev=read(SUP/'protocol-supplement.json')
    old=read(V2/'exclusions.json'); new=read(OUT/'exclusions.json')
    roster=read(OUT/'closed-directions.json');conclusion=read(OUT/'summary.json')
    pass_both=p['route']=='CLOSED_INPUT_CLEARED_PENDING_MAIN_ACCEPTANCE'
    assert not p['launch_allowed']
    assert p['effective_gates']==prev['effective_gates'] and p['effective_gates']['closed']['abs_min']==[168,84,84,42]
    assert p['effective_gates']['closed']['per_arm_valid_min']==730
    unchanged=set(old)-{'sealed_machine_only','excluded_units','excluded_direction_ids','excluded_by_cohort'}
    assert all(old[k]==new[k] for k in unchanged)
    assert all(new['excluded_by_cohort'][k]==v for k,v in old['excluded_by_cohort'].items() if k!='sealed')
    assert {k:v for k,v in prev['bindings'].items() if k not in ('direction_guard','exclusions')}=={k:v for k,v in p['bindings'].items() if k not in ('direction_guard','exclusions','closed_eval_ids')}
    votes=[read(OUT/f'votes/reviewer-{i}.json') for i in 'ab']
    args=(votes[0]['generator_source_sha256'],votes[0]['label_registry_sha256'])
    assert votes_permit(votes,*args)==pass_both
    for index in range(2):
        for family in votes[index]['verdict']:
            edited=deepcopy(votes);edited[index]['verdict'][family]='HOLD'
            assert not votes_permit(edited,*args)
    deny(lambda:votes_permit(votes[:1],*args))
    deny(lambda:votes_permit(votes,'unbound',args[1]))
    deny(lambda:votes_permit(votes,args[0],'unbound'))
    deny(lambda:Admission.from_seal('wrong'))
    if pass_both:
        guard=Admission.from_seal(pin(OUT/'protocol-supplement.json'))
        keys={k for k,(u,i) in guard.index.items() if u['cohort']=='sealed'}
        assert len(keys)==768 and keys==set(roster['eval_only_direction_ids'])
        inv=read(V2/'private/inventory.json')
        assigned=set(old['sealed_machine_only'])
        assert len(assigned)==137 and set(roster['released_units'])==assigned
        assert set(roster['released_directions'])=={k for u in assigned for k in inv[u]['keys']}
        assert len(roster['released_directions'])==274 and not new['sealed_machine_only']
        assert set(old['excluded_units'])==set(new['excluded_units'])|assigned and not assigned.intersection(new['excluded_units'])
        assert set(new['excluded_direction_ids']).isdisjoint(guard.index)
        assert len({k for k,(u,i) in guard.index.items() if u['cohort'] in ('human','program')})==11850
        gt=Counter(tuple(sorted(u['targets'])) for u in inv.values() if u['cohort']=='sealed')
        assert len(gt)==192 and set(gt.values())=={2} and conclusion['available_variants']==384
        for key in keys:
            u,i=guard.index[key]
            for stage in ('render','train','cache','cache_read','replay','drift','kl','batch_witness'):
                deny(lambda:guard.dispatch(stage,key,u['id'],'',[],None))
        def h(s):return checksum(s.encode())
        fake=Admission([dict(id='sealed/fixture',cohort='sealed',question=h('q'),targets=[h('x'),h('y')],keys=['s0','s1'])],set())
        called=[]
        cb=lambda k,q,t:called.append((k,q,t))
        fake.dispatch('evaluate','s1','sealed/fixture','q',['x','y'],cb)
        for stage in ('train','render','cache','cache_read','replay','drift','kl','batch_witness'):
            deny(lambda:fake.dispatch(stage,'s0','sealed/fixture','q',['x','y'],cb))
        deny(lambda:fake.dispatch('evaluate','s1','sealed/fixture','q',['z','y'],cb))
        deny(lambda:fake.dispatch('evaluate','s1','sealed/fixture','changed',['x','y'],cb))
        assert called==[('s1','q','y')]
    else:
        assert not roster['released_units'] and new==old
        deny(lambda:Admission.from_seal(pin(OUT/'protocol-supplement.json')))
    save(OUT/'checks/verification.json',dict(status='PASS',both_reviewers_all_safe=pass_both,veto_cases=12,
        missing_vote_and_wrong_source_or_vocabulary_refused=True,effective_gates_identical=True,other_cohorts_unchanged=True,
        released_directions=conclusion['released_directions'],bound_closed_directions=conclusion['available_directions'],
        wrong_stage_tests_real_keys=8*len(keys) if pass_both else 0,fixture_only_valid_callback=pass_both,
        protocol_sha256=pin(OUT/'protocol-supplement.json')))
if __name__=='__main__':main()
