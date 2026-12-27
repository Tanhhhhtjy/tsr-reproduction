"""Verify the frozen CPU inputs before starting the offline GPU pipeline."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *

def main():
    isolate('lock')
    pin(DEC,'93d7c840c3df0701c3633817721e776bae7142f6a520e316f5f5b249e2254a65')
    parent=W/'parent-generation/generation-summary.json'
    pin(parent,'64e1028a693cb720a788e050b93e97b6ca5cc93c7f93bf2a222adc3c93a81d83')
    result=load(parent)
    assert result['new_fits']==result['new_TSR_candidates']==result['external_api_calls']==0
    assert result['cumulative_fits']==['O','L','L2','P']
    phase=load(PH3/'summary.json')
    assert phase['outcome']=='RETENTION_INCONCLUSIVE' and not phase['sealed'] and not phase['tsr_candidate']
    # Includes all four original model shards, the source, schedule and validation software pins.
    for path,h in load(W/'preflight/static.json')['inputs'].items():pin(Path(path),h)
    for name,h in phase['adapter'].items():pin(TEACHER/name,h)
    pin(SRC/'adapter.py',load(PH3/'checks/equivalence.json')['serving_code'])
    manifest=load(OLD/'cache-verification.json')
    assert manifest['passed'] and manifest['counts']==dict(natural_stop=1191,cap_hit=83,empty_eos=0,safety_excluded=3)
    accepted=[]
    for i,h in enumerate(manifest['receipt_sha256_by_position']):
        p=OLD/'replay'/f'{i:04}.json';pin(p,h)
        if load(p)['status']=='natural_stop':accepted.append(i)
    assert accepted==manifest['natural_positions_in_order'] and len(accepted)==1191
    schedule=load(B/'schedule.json')
    ids=schedule['train_pair_order'];assert len(ids)==len(set(ids))==5108
    assert set(ids).isdisjoint(schedule['validation_direct'])
    sources=[DEC,parent,PH3/'summary.json',PH3/'runs/PL/development.json',PH3/'checks/equivalence.json',
        B/'config.json',B/'model-integrity.json',B/'src/common.py',B/'src/preflight.py',B/'schedule.json',B/'index.json',
        B/'sources/preference.jsonl.gz',OLD/'src/runtime.py',OLD/'cache-verification.json']
    for name in ['public-asset-history.json','public-prompt-screen.json']:
        p=PH3/'checks'/name
        (OUT/'checks'/name).write_bytes(p.read_bytes())
        sources.append(p)
    policy=dict(judgment_KL=.5,replay_CE=.5,temperature=1,lr=1e-5,steps=1277,epochs=1,seed=20261123,
        EOS_context='PL higher-logit A/B verdict per order; exact tie A; no human winner used',
        reduction='mean of 2 position KLs, then 8 order views; replay mean over assistant tokens including EOS')
    record=dict(protocol=sha(DEC),imported_gpu_hours=result['gpu_hours']['cumulative'],imported_fits=result['cumulative_fits'],
        source_hashes={str(p):sha(p) for p in sources},teacher_files=phase['adapter'],training=policy,replay_counts=manifest['counts'],
        steps_by_epoch=1277,natural_unique=1191,repeat_count=86,imported_tsr=0,api_usd=0)
    put(OUT/'checks/shared.json',record)
    put(OUT/'progress.json',dict(action='verified frozen inputs',arm=ARM,step=0,gpu_uuid=None,gpu_hours_used=record['imported_gpu_hours'],fits_started=record['imported_fits'],latest_error=None,next_automatic_action='cache teacher',api_calls=0))
if __name__=='__main__':main()
