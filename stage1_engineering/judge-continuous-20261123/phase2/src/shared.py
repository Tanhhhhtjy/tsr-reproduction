import sys,time,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
def run():
    isolate('shared')
    pin(DEC,'521a3430cea00721c18b7abaa08140bf202d71c1b286014bd1c2bf1719997fcb')
    status=load(FIRST/'status.json')
    h=pin(FIRST/'summary.json',status['summary_sha256'])
    summary=load(FIRST/'summary.json');v=load(FIRST/'final-verification.json')
    assert v['verified'] and v['summary_sha256']==h and summary['fits']==['O','L'] and summary['tsr_candidate'] is None
    assert v['budget']['fits_started']==2 and summary['api_calls']==0 and v['budget']['gpu_hours_used']==summary['gpu_hours']
    hours=(sum(x['seconds'] for x in summary['charges'])+load(W/'preflight/exit.json')['wall_s'])/3600
    assert hours==summary['gpu_hours'] and round(hours,4)==2.0185
    baseline=load(FIRST/'checks/shared.json')
    for name,digest in baseline['original_evidence'].items():pin(OLD/name,digest)
    for name,digest in load(W/'preflight/static.json')['inputs'].items():pin(name,digest)
    for i,hv in enumerate(load(OLD/'cache-verification.json')['receipt_sha256_by_position']):pin(OLD/'replay'/f'{i:04}.json',hv)
    lock=load(FIRST/'checks/measurement-lock.json')
    for name,hv in lock['scorers'].items():pin(FIRST/'src'/name,hv)
    for name,k in [('public-asset-history','history'),('public-prompt-screen','screen')]:
        p=FIRST/'checks'/(name+'.json');pin(p,lock[k]);shutil.copyfile(p,OUT/'checks'/p.name)
    prior={str(p.relative_to(FIRST)):sha(p) for p in (FIRST/'status.json',FIRST/'summary.json',FIRST/'final-verification.json',FIRST/'report-receipt.json',FIRST/'checks/shared.json')}
    for name in ('O','L'):
        d=FIRST/'runs'/name
        for k in ('development.json','fit-verification.json','committed.json'):prior[str((d/k).relative_to(FIRST))]=sha(d/k)
        cp=load(d/'committed.json');pin(d/cp['path']/'adapter_model.safetensors',cp['hashes']['adapter_model.safetensors'])
    put(OUT/'checks/shared.json',dict(passed=True,imported_fit_count=2,imported_fits=summary['fits'],imported_gpu_hours=hours,imported_api_calls=0,imported_tsr_openings=0,first_group=prior,original_evidence=baseline['original_evidence'],protocol=sha(DEC),weights=sha(OUT/'checks/weights.json'),historical_result='GROUP_FRONTIER_REVIEW'))
if __name__=='__main__':run()

