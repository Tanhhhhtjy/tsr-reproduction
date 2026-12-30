"""STOP_D5: close pending Fit, check actual receipts, emit no evaluation or training claims."""
from pathlib import Path
import sys
A=Path(__file__).resolve().parent;sys.path.insert(0,str(A));sys.path.insert(1,str(A.parent/'src'))
from base import *
import check_freeze
J=FIT/'v5'
def main():
    clear_devices();p=check_freeze.check()
    root=D.parent;x=read(root/'D5_SUMMARY.json');withdrawn=list(range(2,7))
    assert x==read(D/'summary.json') and x['route']=='STOP_D5' and x['verified']
    assert x['failed']==['G1.double>=40','G1.views>=86']and not x['gates']['G2'] and not x['gates']['G3']
    assert not any((D/'training/steps').iterdir())and not any((J/'run/training/formal/steps').iterdir())
    assert not (J/'run/cursor.json').exists() and not (J/'fit-admission.json').exists()
    assert not list((J/'run/segments').glob('[0-9][0-9]'))
    assert not list((D/'grants').glob('0[2-6]*'))
    assert all(not list((D/'raw'/st).glob('*/receipt.json'))for st in STAGES if st!=Q)
    assert not list((J/'run/raw').glob('*/*/receipt.json'))
    assert set(x['counts'])=={'blind'} and x['counts'][Q]['directions']==256
    assert not any(f for f in (D/'training').rglob('*') if f.suffix in ['.pt','.safetensors','.bin'])
    assert read(A/'lease-check-01.json')['reason']=='peer_closed'
    assert not (root/'FIT_V5_SUMMARY.json').exists()and not (root/'FIT_V5_REPORT.md').exists()
    phase=read(A/'lease-check-01.json');proof=read(D/'lease-final.json')
    assert phase['seconds_server']<=2100 and phase['exit']==[0,0]and proof['full_handoff_check']
    assert (A/'verified.json').is_file()
    files=[D/'summary.json',A/'verified.json',A/'g1-breakdown.json',A/'lease-check-01.json',D/'lease-final.json',D/'signals/stop.json',
           D/'seals/check-blind.json',A/'freeze-verification.json',root/'D5_REPORT.md',root/'D5_SUMMARY.json']
    evidence={str(path.relative_to(root)):hashfile(path)for path in files}
    rec=dict(protocol=p['d5'],fit_protocol=p['v5'],route=x['route'],checks=evidence,unused_segments=withdrawn,
        used_segments=[1],timing='GO to both processes exited',gpu_hours=proof['card_hours'],disposable_steps=0,formal_steps=0,
        real_fit_leases=0,fit_started=False,micro_started=False,heldout_panels_opened=False,api=0,registry_entries=1487,old_pins=p['history'])
    write(A/'closed.json',rec)
    at=read(D/'progress.json')['clock']
    save(J/'progress.json',dict(clock=at,status='CANCELLED_BY_STOP_D5',formal_steps=0,fit_gpu_hours=0,
             gpu_windows=0,cache_generated=0,terminal=True,remaining_allowed=0,decision=hashfile(A/'closed.json')))
    print(compact({k:v for k,v in rec.items()if k!='checks'}))
if __name__=='__main__':main()
