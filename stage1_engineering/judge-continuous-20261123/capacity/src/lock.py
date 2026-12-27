"""Record the previous accepted run and verify every reused teacher block and replay."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

def main():
    isolate('lock')
    pin(DEC,'8e6d8c50de7f11bb1fa20d58c4b69b6da5008c6ea3b6399c6180af8bce21260f')
    status=load(REPAIR/'status.json')
    pin(REPAIR/'summary.json','452fc9c8778c3077f82d066d80e9af2280557e0e51e4f198e323d2c3cee03578')
    pin(REPAIR/'summary.json',status['summary_sha256'])
    prev=load(REPAIR/'summary.json');sh=load(REPAIR/'checks/shared.json')
    assert prev['cumulative_fits']==['O','L','L2','P','PL-R'] and prev['api_usd']==0 and prev['tsr_candidate'] is None
    assert prev['outcome']=='PUBLIC_GATE_FAILED' and prev['policy']==sh['training']
    for p,h in sh['source_hashes'].items():pin(Path(p),h)
    for p,h in load(W/'preflight/static.json')['inputs'].items():pin(Path(p),h)
    cv=load(OLD/'cache-verification.json')
    assert cv['passed'] and cv['counts']=={'natural_stop':1191,'cap_hit':83,'empty_eos':0,'safety_excluded':3}
    for i,h in enumerate(cv['receipt_sha256_by_position']):pin(OLD/'replay'/f'{i:04d}.json',h)
    sources=dict(sh['source_hashes'])
    for name in ('teacher','layout','public-asset-history','public-prompt-screen'):
        f=REPAIR/'checks'/f'{name}.json'
        (OUT/'checks'/f.name).write_bytes(f.read_bytes());sources[str(f)]=sha(f)
    tc=load(OUT/'checks/teacher.json')
    assert tc['verified'] and tc['pairs']==5108 and tc['public_directions']==580 and len(tc['blocks'])==1277
    pin(OUT/'checks/teacher.json',next(r['sha256'] for r in prev['history'] if r['stage']=='teacher-cache'))
    pin(REPAIR/'checks/teacher-public.json',tc['history_sha256'])
    for name,h in tc['blocks'].items():pin(TEACHER_CACHE/name,h)
    for name,h in tc['lineage']['adapter'].items():pin(TEACHER/name,h)
    pin(SRC/'distill.py',tc['lineage']['code']);pin(REPAIR/'src/adapter.py',tc['lineage']['serving'])
    for p in (DEC,REPAIR/'summary.json',REPAIR/'status.json',REPAIR/'checks/teacher-public.json',REPAIR/'checks/shared.json'):
        sources[str(p)]=sha(p)
    put(OUT/'checks/shared.json',dict(protocol=sha(DEC),imported_fits=prev['cumulative_fits'],imported_gpu_hours=prev['gpu_hours'],
        imported_tsr=0,training=prev['policy'],teacher_files=tc['lineage']['adapter'],source_hashes=sources,
        historical_teacher_blocks_verified=1277,verified_judgment_directions=10216,replay_counts=cv['counts']))
    put(OUT/'progress.json',dict(action='verified frozen cache',arm=ARM,step=0,gpu_uuid=None,gpu_hours_used=prev['gpu_hours'],
        next_automatic_action='construct k/o factors, check equivalence and smoke',fits_started=prev['cumulative_fits'],latest_error=None,api_calls=0))
if __name__=='__main__':main()
