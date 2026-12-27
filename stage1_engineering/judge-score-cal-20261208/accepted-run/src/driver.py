from paths import *
from tasks import tasks
from supervisor import pool,ledger
from reporting import write_report,recount
import subprocess,fcntl,traceback

def cpu(script,*args):
    with (RUN/'logs'/(script+'.log')).open('a') as stream:
        subprocess.run([str(PY),'-B',str(SRC/(script+'.py')),*args],stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,check=True)

def batch_decision(cfg):
    sys.path.insert(0,str(HOME/'src'))
    from replay import choose_batch
    banks={i:{} for i in (1,2,4,8)};dst=RUN/'raw/witness'
    for job in cfg['groups']:
        b=job['b'];f=dst/job['id']
        if (dst/f'oom-B{b}.json').exists():banks[b]=None;continue
        assert read(f/'done.json')['keys']==job['keys']
        for k in job['keys']:banks[b][k]=read(f/k/'receipt.json')
    b,miss=choose_batch(read(V2/'batch-witness.json'),banks[1],{i:banks[i] for i in (2,4,8)})
    rec=dict(chosen=b,matched={str(i):256-len(m) if m is not None else None for i,m in miss.items()},misses=miss,utc=utc(),next='cache')
    save(RUN/'checks/batch-result.json',rec);return rec

def main():
    lock=(RUN/'driver.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    resume=sys.argv[1:]==['--resume-cache-timeout']
    anchors_resume=sys.argv[1:]==['--resume-anchors-result']
    if anchors_resume:
        incident=RUN/'incidents/20261209-anchor-result'
        record=read(incident/'incident.json')
        assert record['protocol']==PIN and filehash(RUN/'summary.json')==filehash(incident/'before/summary.json')
        previous=read(RUN/'summary.json')
        assert previous['terminal'] and previous['route']=='INCOMPLETE' and previous['formal_steps']==0
        assert not any((RUN/'fit/steps').glob('*.json')) and not any((RUN/'fit/checkpoints').glob('*/commit.json'))
        assert not (RUN/'training/anchors/result.json').exists()
        assert all(filehash(RUN/name)==h for name,h in record['retained_inputs'].items())
        assert all(filehash(RUN/name)==h for name,h in record['repair_sha256'].items())
        assert read(incident/'cpu-tests.json')['passed']
    elif resume:
        incident=RUN/'incidents/20261208-smi-timeout'
        assert filehash(RUN/'summary.json')==filehash(incident/'before/summary.json')
        prev=read(RUN/'summary.json')
        assert prev['terminal'] and prev['route']=='INCOMPLETE' and prev['formal_steps']==0 and not any((RUN/'fit/steps').glob('*.json'))
        assert read(RUN/'logs/driver-error.json')['type']=='TimeoutExpired'
        checked=read(incident/'verified-before-resume.json')
        assert checked['protocol']==PIN and checked['manifest_sha256']==filehash(incident/'sealed-files.json')
        assert filehash(RUN/'checks/batch-result.json')==filehash(incident/'before/checks/batch-result.json')
        assert read(incident/'cpu-tests.json')['passed']
        assert filehash(SRC/'supervisor.py')==read(incident/'incident.json')['repair_sha256']['src/supervisor.py']
    elif (RUN/'summary.json').exists() and read(RUN/'summary.json').get('terminal'):
        raise SystemExit('sealed terminal result')
    try:
        spec(); f=read(RUN/'checks/launch-freeze.json');assert f['final_protocol']==PIN
        save(RUN/'launch.json',dict(protocol=PIN,pid=os.getpid(),sid=os.getsid(0),utc=utc(),command=sys.argv,inventory=read(RUN/'checks/asset-admission.json')['model_manifest']))
        if anchors_resume:
            superseded=incident/'superseded';superseded.mkdir()
            for name in ('terminal-independent.json','commands-and-evidence.json'):
                assert filehash(RUN/'checks'/name)==filehash(incident/'before/checks'/name)
                (RUN/'checks'/name).rename(superseded/name)
            for name in ('anchors','teacher'):
                (RUN/'training'/name).rename(superseded/name)
            write_report('anchors-resumed',dict(next='anchors',incident=str(incident.relative_to(RUN)),reused_cache=11850,reused_online_repeats=64))
            cpu('postcache_campaign','--from-anchors');recount()
            return
        if resume:
            b=read(RUN/'checks/batch-result.json')
            assert b['chosen']==1
            for name in ('terminal-independent.json','commands-and-evidence.json'):
                dest=incident/'superseded'/name;dest.parent.mkdir(exist_ok=True)
                assert filehash(RUN/'checks'/name)==filehash(incident/'before/checks'/name)
                (RUN/'checks'/name).rename(dest)
            recount();write_report('cache-resumed',dict(next='cache',prior_stop='technical',previous_unique=checked['unique_training'],remaining=checked['remaining'],incident=str(incident.relative_to(RUN))))
        else:
            recount();write_report('input',dict(next='witness',cache_target=11850,n_witness=256,eta='四卡，原计划约14–24小时，缓存完毕后更新'))
            cfg=tasks('witness','witness',[1,2,4,8]);pool('witness',cfg);b=batch_decision(cfg)
            recount();write_report('witness',b)
            cpu('pack_training','bank')
        cfg=tasks('cache','bank',[b['chosen']]);pool('cache',cfg)
        cpu('replay_bank');recount()
        rec=read(RUN/'preflight/cache.json');stopped=rec['route']!='CACHE_PASS';write_report('cache',rec,stopped)
        if stopped:return
        cpu('postcache_campaign');recount()
    except Exception as exc:
        save(RUN/'logs/driver-error.json',dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc(),utc=utc()))
        recount();write_report('technical',dict(route='INCOMPLETE',reason=str(exc),next='recover against sealed receipts'),True);raise
if __name__=='__main__':main()
