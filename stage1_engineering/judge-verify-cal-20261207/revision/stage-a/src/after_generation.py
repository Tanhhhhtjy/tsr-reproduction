"""Wait for the original lease to finish, then allow eight anchor directions, then CPU-only measurements."""
from pathlib import Path
import sys,subprocess,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
sys.path.insert(0,str(Path(__file__).resolve().parent))
from driver import snapshots,idle
def main():
    parent=int(sys.argv[1]);am=read(REV/'amendment/freeze.json')
    assert sha(REV/'amendment/protocol.json')==am['protocol']
    for k,h in read(REV/'amendment/protocol.json')['additions'].items():assert sha(REV/k)==h,k
    while Path('/proc',str(parent)).exists():time.sleep(5)
    state=read(P/'progress.json')
    assert state['stage']=='all_raw_sealed' and state['done']==1454
    a=P/'anchors'
    def record(stage,extra):
        book=read(P/'resource-ledger.json')
        if (a/'lease-monitor.json').exists():
            add=read(a/'lease-monitor.json');book['leases']+=add['leases'];book['total_seconds']+=add['total_seconds']
        write(REV/'resource-ledger.json',dict(**book,card_hours=book['total_seconds']/3600))
        write(REV/'progress.json',dict(utc=utc(),stage=stage,original_done=1454,anchor_done=extra.get('done',0),anchor_total=8,protocol=am['protocol'],card_hours=book['total_seconds']/3600,remaining_seconds_at_observed_direction_rate=extra.get('remaining_seconds_at_observed_direction_rate'),active_uuids=extra.get('active_uuids',[]),next='Complete full independent CPU verification before routing'))
    while not any(idle(s) for s in snapshots().values()):
        record('A_anchor_waiting_free_UUID',{});time.sleep(8)
    record('A_anchor_generation',{})
    with (a/'logs/driver.log').open('a') as log:
        proc=subprocess.Popen([str(PY),'-IB',str(a/'src/driver.py')],stdout=log,stderr=subprocess.STDOUT)
        while proc.poll() is None:
            record('A_anchor_generation',read(a/'progress.json') if (a/'progress.json').exists() else {});time.sleep(3)
        assert proc.returncode==0,proc.returncode
    assert read(a/'progress.json')['done']==8
    record('A_CPU_verification',dict(done=8))
    with (P/'logs/cpu-verification.log').open('a') as out:
        subprocess.run(['bash',str(P/'src/finish_cpu.sh')],stdout=out,stderr=subprocess.STDOUT,check=True)
if __name__=='__main__':main()
