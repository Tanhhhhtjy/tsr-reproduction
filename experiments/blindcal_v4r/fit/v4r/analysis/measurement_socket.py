"""Final evaluation only, via the approved Wave 5 / Wave 7 one-shot socket. Invoked once with the donor's live socket and PID."""
from pathlib import Path
import os,sys,time,fcntl,subprocess
sys.path.insert(0,str(Path(__file__).parent))
from relay import rig,J,A,D,R,load,sha,advance,log,call
from summary import units
import bridge_lease as bridge
def authenticate(addr,pid):
    assert addr.startswith('tsr-') and 5<=len(addr)<=105 and '/'not in addr
    path=Path('/proc')/str(pid)
    assert pid>1 and path.stat().st_uid==os.getuid()
    cmd=(path/'cmdline').read_bytes().split(b'\0')
    assert any(b'plasticity'in x for x in cmd)
    rows=[a.split()for a in Path('/proc/net/unix').read_text().splitlines() if a.endswith(' @'+addr)]
    assert len(rows)==1 and rows[0][3]=='00010000' and rows[0][4]=='0001'
    fac='socket:['+rows[0][6]+']'
    assert any(os.readlink(x)==fac for x in (path/'fd').iterdir() if x.is_symlink())
    # The pinned controller independently enforces SO_PEERCRED and requires a literal READY/GO.
    return rows[0][6]
def ready():
    check=units(True)
    assert len(check['all_legs'])==5 and check['state']=='measure'
    assert load(R/'evaluation/access.json')['source_arms']==['final-384']
    assert not (R/'evaluation/decision.json').exists()and not (R/'segments/06/devices/granted.json').exists()
    assert load(R/'cursor.json')['stage'] in ('postq','postc','postb')
    audit=load(R/'independent-training.json');auth=load(R/'evaluation/access.json')
    assert audit['optimizer_steps']==384 and audit['audited_receipts']==768
    assert audit['last']==auth['digest'] and auth['independent']==sha(R/'independent-training.json')
    assert auth['training_segment']=='05' and auth['fit_done'] and auth['lease_return'] and auth['evaluation_only']
    assert auth['protocol']==sha(J/'fit-admission.json')
    tr=R/'training/formal'
    assert auth['adapter']==sha(tr/'last/adapter_model.safetensors') and auth['snapshot']==sha(tr/'snapshots/384/receipt.json')
    assert auth['steps']==[sha(tr/'steps'/f'384-{k}.json') for k in (0,1)]
    assert load(R/'evaluation/seals/first-input.json')['count']==739 and load(R/'cursor.json')['stage']=='postq'
    assert not any((R/'segments/06/devices').glob('*-exit.json')) and not (R/'blocked.json').exists()
    return check
def main():
    assert len(sys.argv)==3
    addr=sys.argv[1];peer=int(sys.argv[2])
    fd=(A/'relay.lock').open('a');fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    busy=(D/'logs/segments/controller-6.lock').open('a');fcntl.flock(busy,fcntl.LOCK_EX|fcntl.LOCK_NB)
    rig();ledger=ready()
    permit=bridge.credentials(addr,peer)
    bridge.route(time.time())
    path=bridge.g.FOLLOWUP
    receipt=load(path/'status.json')
    assert receipt['state']=='running' and receipt['wave'] in (5,7) and receipt['pid']==bridge.MASTER and receipt['pool']==[0,1]
    inode=authenticate(addr,peer)
    log('authorized-readiness',study='D4/v4r',stage='measure',donor=peer,inode=inode,authorization=permit,
        waiting_wave=receipt['wave'],endpoint=sha(R/'evaluation/access.json'),launcher=sha(Path(__file__)))
    call('socket-06',[sys.executable,'-IBu',A/'bridge_lease.py','measure',6,addr,peer])
    leg=load(R/'segments/06/lease-final.json')
    nxt,hook=advance('measure',6,leg)
    log('returned',segment=6,receipt=sha(R/'segments/06/lease-final.json'),outcome=leg['outcome'],
        cumulative_card_hours=ledger['gpu_hours']+leg['card_hours'],hook=hook,upcoming=nxt)
    if nxt!='done' or hook!='score':raise RuntimeError('Final lease finished without a complete seal, no additional run permitted.')
    call('cpu-score',[sys.executable,'-IBu',J/'src/score_post.py'])
    x=load(R/'evaluation/decision.json');assert x['complete']
    log('complete',outcome=x['route'])
if __name__=='__main__':main()
