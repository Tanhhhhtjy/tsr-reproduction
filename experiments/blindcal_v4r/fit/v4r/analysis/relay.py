"""Finite v4r continuation. No execution can start without a verified, returned, passing D4."""
from pathlib import Path
import datetime,sys,os,subprocess,json,hashlib,fcntl
J=Path(__file__).resolve().parents[1];R=J/'run';D=J.parents[1]/'d4';A=J/'analysis'
PD='3306a1fe2869718506a82e9c4ee5cac36344621fe0f7095b6b69a85a60e5c93a'
PF='06a080bcc35de1f1d228f32d7b73c2930c0f06b939f3c2c8fce803fd0192fe22'
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check_d4(d):
    assert d['protocol']==PD and d['fit_protocol']==PF
    assert d['verified'] and d['full_handoff_check'] and d['resource']['own_exit_status']==[0,0]
    assert d['route']=='FIT_AFTER_CONFIRMED_HANDOFF' and not d['failed'] and d['discarded']
    assert d['disposable_steps']==48 and d['formal_at_decision']==0 and not d['unmeasured']
    assert set(d['gates'])==set(('G1','G2','G3'))
    assert all(g and all(x is True for x in g.values())for g in d['gates'].values())
def advance(mode,n,t):
    assert 2<=n<=6 and t['mode']==mode and t['segment']==n
    assert t['full_handoff_check'] and t['protocol']==PF and not t['reason']
    assert t['exits']==[0,0] and 0<t['seconds']<=2100 and t['available']>=220
    assert abs(t['seconds']/1800-t['card_hours'])<1e-9
    out=t['outcome']
    mapping=dict(cache=dict(STOP_Q=('stop',None),STOP_HUMAN=('stop',None),CACHE_FINISHED=('train','admit'),SEGMENT_LIMIT=('cache',None)),
                 train=dict(TRAIN_PAUSED=('train',None),TRAINED=('measure','endpoint')),
                 measure=dict(SEGMENT_LIMIT=('measure',None),MEASURE_FINISHED=('done','score')))
    assert out in mapping[mode],out
    return mapping[mode][out]
def log(tag,**kw):
    msg=dict(tag=tag,time=datetime.datetime.now().astimezone().isoformat(),**kw)
    with (A/'relay.jsonl').open('a') as f:
        f.write(json.dumps(msg,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
    print(json.dumps(msg,sort_keys=True),flush=True)
def call(tag,cmd):
    cmd=[str(x)for x in cmd];log(tag+'-begin',command=cmd)
    with (A/(tag+'.log')).open('ab') as out:
        x=subprocess.run(cmd,cwd=J,stdout=out,stderr=subprocess.STDOUT)
    log(tag+'-end',exit=x.returncode)
    x.check_returncode()
def rig():
    assert os.environ['CUDA_VISIBLE_DEVICES']=='' and not os.environ.get('AGENTIC_GPU_APPROVED')
    assert all(os.environ.get(k)=='1'for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','TORCH_NUM_THREADS'])
    assert PD==sha(D/'protocol.json') and PF==sha(J/'protocol.json')
    assert sha(D/'analysis/run-window.sh')==load(D/'analysis/index.json')['analysis/run-window.sh']
    assert sha(D/'summary.json')==sha(D.parent/'D4_SUMMARY.json')
    check_d4(load(D/'summary.json'))
    assert load(D/'analysis/verified.json')['eligible']
    call('d4-verified',[sys.executable,'-IBu',D/'analysis/check_delivery.py'])
def main():
    assert sys.argv[1:]==['--continue-authorized-run']
    lock=(A/'relay.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    rig()
    mode='cache';exec_cpu=[sys.executable,'-IBu'];total=load(D/'lease-final.json')['card_hours']
    for num in range(2,7):
        base=R/'segments'/f'{num:02d}';lease=base/'lease-final.json'
        if not lease.exists():
            assert not any((base/'devices').glob('*-exit.json')) and not (base/'devices/granted.json').exists()
            assert not (R/'blocked.json').exists()
            call('segment-'+str(num),['bash',D/'analysis/run-window.sh',mode,num])
        s=load(lease)
        assert s==load(base/'resource-ledger.json')
        mode,hook=advance(mode,num,s);total+=s['card_hours']
        log('returned',segment=num,receipt=sha(lease),outcome=s['outcome'],cumulative_card_hours=total,hook=hook,upcoming=mode)
        if mode=='stop':
            assert (R/'blocked.json').is_file()
            log('stop',outcome=s['outcome'],receipt=sha(R/'blocked.json'));return
        if hook:
            durable=dict(admit=J/'fit-admission.json',endpoint=R/'evaluation/access.json',score=R/'evaluation/decision.json')[hook]
            if not durable.exists():
                call('cpu-'+hook,exec_cpu+([J/'src/score_post.py']if hook=='score'else [J/'src/operation.py',hook]))
            assert durable.exists()
            if hook=='admit':assert load(J/'fit-admission.json')['verified']
            if hook=='endpoint':assert load(durable)['source_arms']==['final-384']
            if hook=='score':assert load(durable)['complete']
            log('cpu-receipt',name=hook,pin=sha(durable))
        if mode=='done':
            log('complete',outcome=load(R/'evaluation/decision.json')['route']);return
    raise RuntimeError('Segment budget used. No additional acquisition allowed.')
if __name__=='__main__':main()
