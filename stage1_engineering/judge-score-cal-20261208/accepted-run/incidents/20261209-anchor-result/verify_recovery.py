"""Reconcile the resumed worker, real outputs and retained inputs; CPU-only."""
from collections import Counter
from pathlib import Path
import json,sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'src'))
from paths import *
incident=read(here/'incident.json');old=read(here/'before/resource-ledger.json');prior={v['lease'] for v in old['leases']}
for name,h in incident['retained_inputs'].items():assert filehash(RUN/name)==h,name
new=[read(p) for p in sorted((RUN/'leases').glob('*.json')) if p.stem not in prior]
assert new and new[0]['stage']=='anchors' and not {'witness','cache','rerun-witness','rerun-cache'}&{l['stage'] for l in new}
rec=read(RUN/'training/anchors/result.json');run=read(RUN/'summary.json')
assert rec['protocol']==PIN and rec['initial']==spec()['model']['fresh_initial_cpu_trainable_hash'] and rec['uuid'] in {l['uuid'] for l in new if l['stage']=='anchors'}
out=dict(at=utc(),protocol=PIN,first_resumed_stage=new[0]['stage'],all_retained_hashes_equal=True,cache_gpu_leases_after_resume=0,anchors=rec['route'],terminal=run['terminal'],route=run['route'])
if rec['route']=='ANCHORS_PASS':
    path=RUN/'training/teacher/index.json';data=read(path);assert filehash(path)==rec['teacher_sha'] and rec['n']==len(data)==120
    assert all(a['kl']==0 and a['sensitivity']>0 for a in data)
    assert Counter(a['stream'] for a in data)==dict(open_kl=96,dialogue=24)
    oldindex=read(here/'before/training/teacher/index.json')
    def indexed(rows):return {(r['stream'],r['key']):(r['row_hash'],r['length']) for r in rows}
    out.update(actual_anchor_count=len(data),zero_kl_rows=sum(r['kl']==0 for r in data),same_native_logits_as_original_attempt=indexed(oldindex)==indexed(data),anchor_result_sha256=filehash(RUN/'training/anchors/result.json'))
k=RUN/'training/kernelcheck'
if (k/'result.json').exists() and (k/'teacher-force64.json').exists():
    stats=read(k/'teacher-force64.json');result=read(k/'result.json')
    keys={v['key']:v for v in stats if 'key' in v}
    expected=set(read(SUP/'witness-keys.json')['replay'])
    plan=read(RUN/'fit-inputs/original.json')
    assert set(keys)=={key for key in expected if plan['rows'][key]['rowfile']}
    for key,v in keys.items():assert v['pass_row']==all(d[0]<=.02 and d[1]<=.001 for d in v['diff'])
    failed=[v for v in stats if not v['pass_row']]
    if failed:assert result['route']=='STOP_D0_ZERO_FIT' and result['failed']==failed
    counts=dict(scored=len(keys),missing=len(expected)-len(keys),row_failures=sum(not v['pass_row'] for v in keys.values()),
         u_tau1=sum(v['diff'][0][0]>.02 for v in keys.values()),u_tau3=sum(v['diff'][1][0]>.02 for v in keys.values()),Z=sum(any(pair[1]>.001 for pair in v['diff']) for v in keys.values()),pair_sign_changes=sum(v.get('sign_mismatch',False) for v in stats))
    out.update(kernelcheck=result['route'],teacher_force_counts=counts,teacher_force_observations_sha=filehash(k/'teacher-force64.json'))
save(here/'verified-recovery.json',out);print(out)
