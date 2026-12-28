"""Post-return, CPU-only verification for an upstream Wave 2 launched by a different parent.
The pre-run PID test remains in lease-final.json. Registration and academic gates untouched.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
def audit():
    clear_devices()
    expected=verify_pin()['handoff']
    dp=D/'devices';owner=read(dp/'owner-proof.json');sample=owner['sample'];original=read(D/'lease-final.json')
    assert owner['protocol']==original['protocol']==pin()
    assert original['telemetry']==hashfile(dp/'post.jsonl')
    lines=(dp/'post.jsonl').read_bytes().splitlines()
    assert [json.loads(x)for x in lines if sha(x)==owner['post_line_hash']]==[sample]
    recs={n['pid']:n for n in owner['nodes']}
    chains={u:sample['pids'][u][0]for u in UIDS}
    wave_root=Path(expected['admission']).parents[3]
    assert wave_root.name=='wave2_metarsi_continual'
    for u,ids in chains.items():
        assert len(ids)==6 and sample['pids'][u]==[ids]
        assert all(recs[i]['ppid']==j and recs[i]['start_ticks']>=recs[j]['start_ticks'] for i,j in zip(ids,ids[1:]))
        assert all(Path(recs[i]['cwd']).is_relative_to(wave_root.parent)for i in ids)
        for pid,target in zip(ids[-3:],[wave_root/'source/pair.py',wave_root/'wave.py',wave_root.parent/'master_queue_0_1.py']):
            assert str(target) in recs[pid]['scripts']
    parent_chain=chains[UIDS[0]][-3:]
    assert chains[UIDS[1]][-3:]==parent_chain and not set(chains[UIDS[0]][:3])&set(chains[UIDS[1]][:3])
    assert original['exits']==[0,0]and original['no_own_pids_after']and original['ram_at_exit_GiB']>=220 and original['both_vacant_observed']
    selected=original['selection'];assert selected['wave2']['selected'] and selected['wave2']['selected_hashes']==sample['wave2']['selected_hashes']
    rows=[json.loads(x)for x in lines]
    attached=[z for z in rows if 'pids'in z and all(z['pids'][u]==[chains[u]]for u in UIDS)and z['wave2']['selected']and z['wave2']['selected_hashes']==sample['wave2']['selected_hashes']]
    mem=[z for z in attached if all(z['used'][u][0]>=512 for u in UIDS)]
    busy=[z for z in mem if all(z['used'][u][1]>0 for u in UIDS)]
    assert busy and selected['wall']<=attached[0]['wall']<=mem[0]['wall']<=busy[0]['wall']
    def instant(r):return {k:r[k]for k in ['utc','since_return','used','ram']}
    return dict(verified_wave2_resume=True,original_pid_match=original['resumed'],expected_parent=expected['upstream_parent'],
        observed_pair_wave_master=parent_chain,original_owner_criterion_preserved=True,active_samples=len(busy),
        selected=instant(selected),first_both_own=instant(attached[0]),first_device_memory=instant(mem[0]),first_busy=instant(busy[0]),
        gpu_MiB_observed_peak=[max(z['used'][u][0] for z in mem) for u in UIDS],protocol=pin(),
        owners=hashfile(dp/'owner-proof.json'),original_lease=hashfile(D/'lease-final.json'),admission_sha=sample['wave2']['sha'],
        note='Post-hoc attribution using a single live /proc tree snapshot and exact PID chains in contemporaneous GPU logs. No job completion inferred.')
if __name__=='__main__':
    v=audit()
    out=D/'handoff-supplement.json'
    if '--record' in sys.argv:write(out,v)
    assert read(out)==v
    print(compact(v))
