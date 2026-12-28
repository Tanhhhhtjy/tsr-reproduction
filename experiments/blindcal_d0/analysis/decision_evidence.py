"""Attach frozen gate results to independent read-back and descriptive CPU checks. No new queries."""
import sys, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
def assemble():
    clear_devices();verify_pin()
    tables=D/'tables'
    def take(name):return read(tables/(name+'.json'))
    s=take('primary-stats');v=take('verification');q=take('independent-raw')
    ca=take('claim-diagnostics')['strata'];r=take('reach')['by_group'];p=read(PRIV/'program.json')
    z=take('primary-view');d=take('diagnostics');tr=take('trace-diagnostics')
    l=read(D/'lease-final.json');a=read(D/'review/receipt.json');j=read(D/'seals/audit-draw.json')
    assert v['agreement']and v['thresholds']==[s[k]['passed']for k in ('G1','G2','G3')]
    assert v['replayed_calls']==s['n_calls']==q['digests_checked']==sum(NREQ.values()) and q['all_ids_checked']
    assert {k:t['n']for k,t in q['stages'].items()}==NREQ
    for where,names in [(D/'seals',v['seals']),(tables,v['statistics']),(D,read(D/'checks/pre-run-review.json')['files'])]:
        for name,h in names.items():ensure(hashfile(where/name)==h,name)
    assert {s['protocol'],q['protocol'],v['protocol'],l['protocol'],j['protocol']}=={pin()}
    assert hashfile(D/'review/packet.jsonl')==j['packet']==a['packet']
    assert j['sources']==j['n']==a['n']==32 and j['style']=={k:8 for k in STYLES}
    assert a['votes']==hashfile(D/'review/votes.jsonl')==v['review_archive']
    assert a['manual']==hashfile(D/'analysis/BLIND_REVIEW.md')
    assert l['resumed'] and l['all_five_absent'] and l['exclusive_observed'] and l['both_vacant_observed'] and l['no_own_pids_after']
    assert l['exits']==[0,0]and l['ram_at_exit_GiB']>=220 and all(w['under_one_second']for w in l['worker'].values())
    last=json.loads((D/'devices/readback-compute.jsonl').read_text().strip().splitlines()[-1])
    assert last['owned'] and all(l['upstream_parent'] in last['ancestors'][u] and last['devices'][u][1]>0 for u in UIDS)
    assert s['training_steps']==s['external_api']==l['api_calls']==l['total_models_fitted']==0
    rows=[json.loads(line)for line in (tables/'claim-lines.jsonl').read_text().splitlines()]
    # Verify the lexical upper bound a second way, from stored claims. No parser is run on any new data.
    joint=defaultdict(Counter);fail=Counter();unresolved=[]
    hard=[x for x in rows if x['arm']=='native'and x['hard']]
    assert len(hard)==s['G3']['n']
    for item in rows:
        k=item['k'];arm=item['arm'];cell=z[k][arm];u=p[k]
        aligned=True
        for i,c in enumerate(item['claims']):
            expected=u['claims'][::1-2*i]
            assert c['claims_ordered']==[x.lower()for x in expected]
            if item['arm']=='native' and item['hard']:
                m=re.fullmatch(r'A claims ([A-Za-z0-9]+)[;,. ]+B claims ([A-Za-z0-9]+)[.; ]*',c['first'].strip())
                assert m,(k,c['first'])
                ok=tuple(x.lower()for x in m.groups())==tuple(c['claims_ordered'])
                assert ok==(c['status']=='aligned')
            aligned &= c['status']=='aligned'
        if arm=='native'and item['hard']:
            fail['bad_claim' if not aligned else 'verdict_conflict' if not item['claim_and_verdict_upper']else 'check_text']+=1
            if item['claim_and_verdict_upper']:unresolved.append(k)
        verdict_ok=all(c['verdict']=='correct'for c in item['claims'])
        label='misaligned_or_unclear'if not aligned else 'aligned_verdict_ok'if verdict_ok else 'aligned_verdict_other'
        for sl in ['all',u['style']]:
            ct=joint[arm+'/'+sl+'/'+label]
            ct['n']+=1;ct['correct']+=cell['correct'];ct['flip']+=cell['flip'];ct['invalid']+=cell['order']=='invalid'
    only=ca['native/hard'];assert len(hard)-fail['bad_claim']==only['hard_claim_upper']==s['metrics']['all']['native']['hard_claim_ok']
    assert len(unresolved)==1
    uk=unresolved[0];ru=p[uk]
    assert ru['family']=='studio' and ru['gold']=='44'and divmod(1363+1199,61)==(42,0)
    txt=next(x['claims'][1]['second'] for x in hard if x['k']==uk)
    assert all(t in txt for t in ['1363 + 1199 = 2562','2562 / 61','rounds up to 43','43 + 2 = 45'])
    caveat=dict(view=uk,only_after_claim_and_literal_verdict_checks=True,
        observed='Second order rounds 2562/61 to 43 and adds two, answering 45.',
        check='2562 = 61*42 + 0, so 42+2=44. Post-hoc textual arithmetic check only.')
    ck=next(x for x in p if x.startswith('99df9321387e66'))
    case=p[ck]
    assert case['claims']==['4541','4538']and case['gold']==str(1528+2*1505)
    assert z[ck]['native']==z[ck]['control']and z[ck]['native']['gap']>0 and z[ck]['native']['order']=='same'
    diag=dict(interpretation='post-hoc cross-tab only, no changes to eligibility',cross=joint,
             hard_by_first_failed_check=fail,last_explicit_arithmetic_counterexample=caveat,
             stable_wrong_dual_front=ck,protocol=pin())
    out=dict(status='COMPLETE',route=s['route'],go=all(v['thresholds']),questions='Training-side D0, not a protected evaluation.',
        protocol=pin(),calls=q['stages'],training_steps=0,api_calls=0,formal_panels_read=0,
        G1=s['G1'],G2=s['G2'],G3=s['G3'],g1_counts={k:s['metrics'][k]for k in ['all','legacy','proxy']},
        reference=s['greedy_decomposition'],instrument=s['instrument'],supply=s['supply']['legacy'],
        focus=s['open_witness'],audit=dict(n=a['n'],critical=a['critical'],styles=j['style'],family=j['family']),
        descriptive_only=dict(hard=only,comparator_if_originally_correct_values_fixed={k:r[k]for k in ['all','proxy']},
               sensitivity=tr['source_upper_and_sensitivity'],unchanged_views=d['by_view']['all'],
               explicit_claim_checks=diag),
        recall=dict(agreement=v['agreement'],checked=v['replayed_calls'],max_score_abs_diff=v['max_score_abs_diff'],
                    max_gap_abs_diff=v['max_gap_abs_diff'],scope=v['scope']),
        lease={k:l[k] for k in ['armed','trigger','returned','lease_seconds','allocated_gpu_hours','ram_at_exit_GiB','no_own_pids_after',
             'exits','resumed','resumed_cst','elapsed_to_resumed','exclusive_observed']},
        compute_confirmed_utc=last['utc'],exclusion_sha256=hashfile(D/'PERMANENT_EXCLUSIONS.json'))
    return out
if __name__=='__main__':
    out=assemble()
    if '--write' in sys.argv:
        write(D/'summary.json',out)
        write(D.parent/'D0_SUMMARY.json',out)
    else:
        assert out==read(D/'summary.json')
    print(out['route'],out['go'],out['recall']['agreement'])
    print(compact({k:v for k,v in out['descriptive_only']['explicit_claim_checks']['cross'].items() if '/all/'in k}))
