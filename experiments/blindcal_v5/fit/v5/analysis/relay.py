"""Finite v5 continuation. No execution can start without a verified, returned, passing D5."""
from pathlib import Path
import datetime,sys,os,subprocess,json,hashlib,fcntl
J=Path(__file__).resolve().parents[1];R=J/'run';D=J.parents[1]/'d5';A=J/'analysis'
PD=json.loads((D/'freeze.json').read_bytes())['protocol']
PF=json.loads((J/'freeze.json').read_bytes())['protocol']
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check_d5(d):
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
    assert load(J/'protocol.json')['d5']==PD
    assert sha(D/'summary.json')==sha(D.parent/'D5_SUMMARY.json')
    check_d5(load(D/'summary.json'))
    assert load(D/'analysis/verified.json')['eligible']
    call('d5-verified',[sys.executable,'-IBu',D/'analysis/check_delivery.py'])
def main():
    assert len(sys.argv)==2
    permit=Path(sys.argv[1]).resolve()
    assert permit.parent==D/'grants'
    num=load(permit)['segment']
    assert 2<=num<=6
    lock=(A/'relay.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    rig();mode='cache';cumulative=load(D/'lease-final.json')['card_hours']
    for idx in range(2,num+1):
        base=R/'segments'/f'{idx:02d}'
        ledger=base/'lease-final.json'
        if idx==num:
            assert not ledger.exists() and not (base/'devices/granted.json').exists()
            assert load(permit)['mode']==mode and not (R/'blocked.json').exists()
            call('segment-'+str(idx),[sys.executable,'-IBu',D/'analysis/transport.py',mode,idx,permit])
        data=load(ledger)
        assert data==load(base/'resource-ledger.json')
        mode,hook=advance(mode,idx,data);cumulative+=data['card_hours']
        if idx==num:log('returned',segment=num,receipt=sha(ledger),outcome=data['outcome'],cumulative_card_hours=cumulative,hook=hook,upcoming=mode)
        if mode=='stop':
            assert idx==num and (R/'blocked.json').exists()
            call('admission-stop',[sys.executable,'-IBu',A/'summary.py'])
            call('stop-report',[sys.executable,'-IBu',A/'render_report.py'])
            log('stop',receipt=sha(R/'blocked.json'));return
        if hook:
            durable=dict(admit=J/'fit-admission.json',endpoint=R/'evaluation/access.json',score=R/'evaluation/decision.json')[hook]
            if idx==num:
                assert not durable.exists()
                try:call('cpu-'+hook,[sys.executable,'-IBu']+([J/'src/score_post.py']if hook=='score'else [J/'src/operation.py',hook]))
                except subprocess.CalledProcessError:
                    if hook!='admit' or not (R/'blocked.json').exists():raise
                if hook=='admit' and (R/'blocked.json').exists():
                    call('admission-stop',[sys.executable,'-IBu',A/'summary.py'])
                    call('stop-report',[sys.executable,'-IBu',A/'render_report.py'])
                    log('stop',receipt=sha(R/'blocked.json'));return
            assert durable.exists()
            if hook=='admit':assert load(durable)['verified']
            if hook=='endpoint':assert load(durable)['source_arms']==['final-384']
            if hook=='score':assert load(durable)['complete']
            if idx==num:log('cpu-receipt',name=hook,pin=sha(durable))
        if mode=='done':
            assert idx==num
            call('finish-cpu',['bash',A/'finish-cpu.sh'])
            call('render',[sys.executable,'-IBu',A/'render_report.py'])
            log('complete',outcome=load(R/'evaluation/decision.json')['route']);return
    log('return-to-queue',next_mode=mode,cumulative_card_hours=cumulative,remaining=6-num)
    assert num<6,'No further lease permitted.'
if __name__=='__main__':main()
