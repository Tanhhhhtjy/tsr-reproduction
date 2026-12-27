from common import *
import re
v=read(D/'verification.json');l=read(D/'resource-ledger.json');c=read(D/'cal-results.json');w=read(D/'witness-results.json')
assert sha(D/'protocol-draft.json')==read(D/'selection-seal.json')['protocol']==read(D/'limits.json')['protocol']
for r in l:assert r['end'] and r['exit_code']==0
for rel in re.findall(r'\]\(([^)]+)\)',(D/'REPORT.md').read_text()):assert (D/rel).exists(),rel
cpu=read(D/'checks/cpu-precheck.json')
summary=dict(utc=utc(),protocol_sha=sha(D/'protocol-draft.json'),calibration_cutoff_sha=sha(D/'limits.json'),old_run_route='STOP_D0_ZERO_FIT',fit_steps=0,user_approval_required=True,training_allowed=False,recommendation=v['route'],cpu_fixture_count=len(cpu),all_cpu_fixtures_passed=all(cpu.values()),old_verified=v['old_hard'],new_exact=w['n_exact'],limits=read(D/'limits.json')['limits_T1_T3'],calibration=c['global'],witness=w['global'],negative_controls=v['negative_counts'],gpu_hours=v['gpu_hours'],api_calls=0)
spec=read(D/'protocol-draft.json')
supplement=dict(title='ScoreCal supplement for numerical reproducibility',approval='PENDING_USER_DECISION',launch_allowed=False,parent_protocol=spec['parent_protocol_sha256'],prior_decision='STOP_D0_ZERO_FIT',scope='The proposed replacement applies only to the 64-direction teacher-forced comparison predicate. All other readiness, safety, training and scientific gates retain their original bindings.',preregistered_design_sha256=sha(D/'protocol-draft.json'),preregistered_formula=spec['noise_limits'],exact_limits=summary['limits'],limits_file_sha256=sha(D/'limits.json'),sampling_seal=sha(D/'selection-seal.json'),hard_check=spec['hard'],teacher_binding=spec['bindings'],native_Z_absolute_tolerance=.001,cross_path=spec['cross_path_witness'],negative_controls=spec['negative_controls'],future_application='Before any separately approved restart, recheck source hashes, replace only the superseded comparison gate, verify this sealed evidence and run all remaining original preflights. Inside-band pairs keep their labels, weights and scheduling.',measured_disposition=v['route'],verification_sha256=sha(D/'verification.json'))
write(D/'supplement-for-approval.json',supplement)
summary['supplement_for_approval_sha256']=sha(D/'supplement-for-approval.json')
write(D/'summary.json',summary)
manifest={}
for dirname in ['src','checks','logs','raw']:
    for f in sorted((D/dirname).rglob('*')):
        if f.is_file():manifest[str(f.relative_to(D))]=sha(f)
for f in [*D.glob('*.json'),D/'REPORT.md']:
    if f.name!='hashes.json':manifest[f.name]=sha(f)
write(D/'hashes.json',manifest)
