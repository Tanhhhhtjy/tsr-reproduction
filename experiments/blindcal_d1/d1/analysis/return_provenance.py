"""Separate read-only owner witness for a changed upstream controller. Never touches CUDA or the donor queue."""
from pathlib import Path
import sys,os,statistics
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
def current(pid):
    folder=Path('/proc')/str(pid)
    status=(folder/'status').read_text()
    cmd=(folder/'cmdline').read_bytes()
    scripts=[s.decode()for s in cmd.split(b'\x00')if s.endswith(b'.py')and (b'wave2_metarsi_continual/' in s or b'master_queue_0_1.py'in s or b'worker_main.py'in s)]
    return dict(pid=pid,ppid=int(status.split('PPid:')[1].split()[0]),start_ticks=int((folder/'stat').read_text().rsplit(')',1)[1].split()[19]),cwd=os.readlink(folder/'cwd'),scripts=scripts,cmd_sha=sha(cmd))
def collect():
    clear_devices();verify_pin()
    dp=D/'devices'
    line=(dp/'post.jsonl').read_bytes().splitlines()[-1];s=json.loads(line)
    assert all(len(s['pids'][u])==1 for u in UIDS)
    groups=[s['pids'][u][0]for u in UIDS]
    recs=[current(pid) for pid in sorted(set(sum(groups,[])))]
    write(dp/'owner-proof.json',dict(protocol=pin(),utc=utc(),post_line_hash=sha(line),sample=s,read_from='/proc',nodes=recs))
if __name__=='__main__':collect()
