"""Close the actual branch with raw-readback gate and signed content hashes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
from start import hours,leases

def small(r):
    return {k:v for k,v in r.items() if k!='records'}

def close():
    lock=read(OUT/'locks/input.json')
    instrument=read(OUT/'checks/instrument.json');assert instrument['verified']
    public=None
    if not instrument['passed']:
        assert not (OUT/'checks/public-gpu.json').exists()
        outcome='INSTRUMENT_GATE_FAILED'
    else:
        public=read(OUT/'checks/public.json');assert public['verified']
        if public['passed']:
            raise RuntimeError('Use retention-gate closure following measured retention')
        outcome='PUBLIC_GATE_FAILED'
    charged=leases();assert all(r.get('end') for r in charged) and hours()<=40
    for stage in ['instrument']+(['public'] if public is not None else []):
        assert any(r['stage']==stage and r['exit_code']==0 for r in charged)
    assert all(r['end'] >= r['start'] and r['seconds'] >= 0 for r in charged)
    assert all(a['end'] <= b['start'] for a,b in zip(sorted(charged,key=lambda r:r['start']),sorted(charged,key=lambda r:r['start'])[1:]))
    for p,h in lock['input_sha256'].items():pin(p,h)
    pin(ADAPTER/'adapter_model.safetensors',lock['adapter'])
    main=[OUT/'sample.json',OUT/'locks/input.json',OUT/'locks/implementation.json',OUT/'checks/tokens.json']
    for stage in ['instrument']+(['public'] if public is not None else []):
        main.extend(OUT/'checks'/(stage+suffix+'.json') for suffix in ['', '-gpu'])
    evidence={str(p.relative_to(OUT)):sha(p) for p in main+sorted((OUT/'leases').glob('*.json'))}
    result=dict(outcome=outcome,model='PL-R checkpoint-1277',adapter_sha256=lock['adapter'],protocol_sha256=sha(DECISION),
        instrument=small(instrument),public=small(public) if public else None,retention=None,transfer=None,tsr=None,sealed=False,
        new_fits=0,cumulative_formal_fits=lock['previous_fits'],api_calls=0,api_usd=0,previous_gpu_hours=lock['previous_hours'],
        group_gpu_hours=sum(r['seconds'] for r in charged)/3600,cumulative_gpu_hours=hours(),gpu_hour_limit=40,
        gpu_leases=charged,gate_evidence=evidence,completed_unix=time.time())
    write(OUT/'summary.json',result);write(OUT/'status.json',dict(outcome=outcome,summary_sha256=sha(OUT/'summary.json')))
    progress(outcome,step=instrument['raw_receipts'] if public is None else public['raw_receipts'],gpu_hours=hours(),next_action='return evidence')
if __name__=='__main__':close()
