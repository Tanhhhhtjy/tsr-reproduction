"""Record pilot terminal stage receipts; never starts expansion or fitting."""
import subprocess,sys,time
from io_util import *
D=P/'pilot'
def main():
    while True:
        status=read(P/'progress.json')
        ledger=read(P/'resource-ledger.json')
        if status.get('unique_draws')==2304 and ledger.get('leases') and all(r.get('end') for r in ledger['leases']):break
        if ledger['leases'] and all(r.get('end') for r in ledger['leases']) and any(r.get('reason') in ('supervisor_exit','technical_error') for r in ledger['leases'][-5:]):
            raise RuntimeError('driver ended before full manifest; inspect leases')
        time.sleep(12)
    for exe in ('pilot_assess.py','verify_pilot.py'):
        run=subprocess.run([str(PY),'-B',str(P/'runtime'/exe)],env=dict(os.environ,CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1'))
        if run.returncode:raise RuntimeError(exe+' failed')
    coverage=read(D/'coverage.json');ledger=read(P/'resource-ledger.json')
    put(P/'progress.json',dict(stage='D0_PILOT_BLIND_REVIEW' if coverage['qualified']>=32 else 'STOP_D0_LT32',utc=utc(),protocol=protocol(),unique_draws=2304,planned_draws=2304,coverage=coverage,verification=hash_file(D/'verification.json'),formal_fits=0,leased_seconds=ledger['total_seconds'],active_uuids=[],next_action='independent blind votes and terminal pilot decision',remaining_sampling_seconds=0))
if __name__=='__main__':main()
