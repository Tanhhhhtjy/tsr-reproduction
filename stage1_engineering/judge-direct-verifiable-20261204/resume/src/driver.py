"""Sole official entry. Decisions form an immutable chain; incomplete runs resume in place."""
import argparse,fcntl,subprocess,re,shutil,traceback
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
from packages import verify_archive,prepare_grade,prepare_fit_inputs
from budget import ledger,forecast
from lease import device,claimable
from audit import decision,intact_raw
from verify_fit import admission,terminal

def parse_uuid(value):
    if not re.fullmatch(r'GPU-[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}',value):raise argparse.ArgumentTypeError('supply one complete physical GPU UUID')
    return value
def completed(stage):
    marker=F/'decisions'/(stage+'.json')
    if not marker.exists():return None
    rec=read(marker);assert rec['stage']==stage and rec['protocol']==PIN
    for k,h in rec['evidence'].items():assert sha(F/k)==h
    i=ORDER.index(stage);ancestor=sha(F/'decisions'/(ORDER[i-1]+'.json')) if i else PIN
    assert rec['parent']==ancestor
    return rec
def next_action(decisions):
    for s in ORDER:
        if s not in decisions:return s
        route=decisions[s]['route']
        if route!='NEXT':return route
    raise RuntimeError('last gate missing final route')
def settle_orphans():
    # The supervisor inherits the exclusive flock. Acquiring that lock proves no
    # live supervisor holds this run. A killed supervisor's worker has PDEATHSIG.
    boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    for f in (F/'leases').glob('*.json'):
        r=read(f)
        if r.get('end'):continue
        _,pids=device(r['uuid'])
        if r.get('worker_pid') in pids:raise RuntimeError('unsettled GPU worker; no parallel resume')
        delta=time.monotonic()-r['start_monotonic'] if r['boot']==boot else time.time()-r['start_epoch']
        if delta<0:raise RuntimeError('uncertain prior lease clock')
        r.update(end=utc(),charged_seconds=max(delta,r.get('last_charged_seconds',0.)),exit_code=None,error='supervisor interrupted; charged conservative upper bound through reconciliation')
        write(f,r)
    write(F/'resource-ledger.json',ledger())
def finish(route,stage,reason=None):
    book=ledger()
    measured={s:read(F/'decisions'/(s+'.json'))['route'] if (F/'decisions'/(s+'.json')).exists() else 'UNMEASURED' for s in ORDER}
    core=dict(protocol=PIN,route=route,stage=stage,reason=reason,stages=measured,fit_count=int((F/'checkpoints/fit-origin.json').exists()),committed_step=max((int(f.parent.name) for f in (F/'checkpoints').glob('*/commit.json') if f.parent.name.isdigit()),default=0),gpu_seconds=book['gpu_seconds'],hard_cap=28800,api_calls=0,api_usd=0)
    write(F/'resource-ledger.json',book);write(F/'summary.json',core);write(F/'route.json',dict(route=route,stage=stage,reason=reason,protocol=PIN));write(F/'progress.json',dict(time=utc(),**core));write(F/'ETA.json',dict(at=utc(),state=route,projected_completion=None,charged_gpu_seconds=book['gpu_seconds']))
    lines=['# Qwen-DirectVerifiable-Cal 执行回执','',f"**{route}**。当前阶段为 `{stage}`。",'',f"已用 {book['gpu_seconds']:.2f} / 28,800 GPU 秒，正式拟合 {core['fit_count']} 次，已提交步骤 {core['committed_step']}，API 调用 0 次。",'']
    if reason:lines.extend([f'技术状态为 {reason}。',''])
    for s in ORDER:
        f=F/'decisions'/(s+'.json')
        lines.append(f"- [{s}](decisions/{s}.json)　{measured[s]}" if f.exists() else f'- {s}　未测')
    if (F/'decisions/terminal-held.json').is_file():
        result=read(F/'decisions/terminal-held.json')['metrics']
        if 'counts' in result:lines+=['',f"闭式双变体正确源数为 {result['counts']}，相对 raw/Cal 的净增分别为 "+'、'.join(str(x['net']) for x in result['paired_vs_raw_cal'])+'。']
    if (F/'decisions/regression.json').is_file():
        result=read(F/'decisions/regression.json')['metrics']['metrics']
        lines+=['',f"公开门的机械、短胜、近等长、长胜、严格分差数分别为 "+'、'.join(str(result[k]) for k in ('mechanical','short','near','long','strict'))+f"。相对 raw/Cal 的区间下界为 {result['base_lo']} 和 {result['cal_lo']}。"]
    if (F/'decisions/pool.json').is_file():
        result=read(F/'decisions/pool.json')['metrics']
        lines+=['',f"自产池合法 {result['legal']}/16，合法且跨度达标 {result['wide']}/16。"]
    lines+=['','[资源账本](resource-ledger.json) · [门控结果](summary.json) · [命令](commands.jsonl)']
    draft=F/'REPORT.md.partial';draft.write_text('\n'.join(lines)+'\n');draft.replace(F/'REPORT.md')
def run(uuid,fd):
    write(F/'progress.json',dict(time=utc(),stage='admission',action='CPU provenance and prior ledger verification',active_gpu=None))
    arch=verify_archive();settle_orphans();launch=F/'checks/launch.json'
    book=ledger()
    if launch.exists() and book['leases']:assert read(launch)['uuid']==uuid,'previous lease requires its original UUID'
    if not launch.exists() or not book['leases']:write(launch,dict(uuid=uuid,protocol=PIN,runtime=arch['runtime']))
    seal(F/'checks/inputs-ready.json',arch)
    decisions={};stage='admission'
    for stage in ORDER:
        assert next_action(decisions)==stage
        prior=completed(stage)
        if prior:
            if stage in GENERATIONS:intact_raw(stage)
            decisions[stage]=prior
        else:
            if stage in GENERATIONS:prepare_grade(stage)
            if stage=='anchors':prepare_fit_inputs()
            if stage=='fit':
                permit=admission(uuid);seal(F/'checks/fit-admission.json',permit)
            # A completed lease survives coordinator interruption before CPU seal.
            good=any(x['stage']==stage and x.get('exit_code')==0 and not x.get('error') for x in ledger()['leases'])
            if not good:
                cmd=[str(PY),'-IB',str(SRC/'lease.py'),stage,uuid]
                event(F/'commands.jsonl',argv=cmd,stage=stage,action='launch-serial-supervisor')
                logfile=F/'logs'/f'supervisor-{stage}-{time.time_ns()}.log'
                with logfile.open('x') as out:
                    worker=subprocess.run(cmd,pass_fds=(fd,),start_new_session=True,stdout=out,stderr=subprocess.STDOUT)
                event(F/'commands.jsonl',stage=stage,exit_code=worker.returncode,log=str(logfile.relative_to(F)))
                if worker.returncode:
                    raise RuntimeError('lease failed: '+str(logfile.relative_to(F))+'; '+logfile.read_text()[-300:])
            write(F/'progress.json',dict(time=utc(),stage=stage,action='independent CPU verification',gpu_seconds=ledger()['gpu_seconds'],active_gpu=None))
            ev=[];metrics={};route='NEXT'
            if stage in GENERATIONS:
                route,metrics=decision(stage);ev += [F/'checks'/(stage+x+'.json') for x in ('-values','-seal')]
                if stage=='terminal-held':ev.append(F/'checks/closed-source-results.json')
            elif stage=='anchors':
                from verify_fit import teachers
                ts=teachers(uuid);metrics={'verified_teachers':len(ts),'initial_KL_each':0.};ev.append(F/'teacher/index.json')
            elif stage=='smoke':
                metrics=read(F/'smoke/peak.json');assert metrics['headroom']>=2**30;ev+=[F/'smoke'/s for s in ('gradients.json','peak.json','continuous.json','checkpoint-time.json')]
            elif stage=='restore':
                permit=admission(uuid);seal(F/'checks/fit-admission.json',permit);metrics=permit
                ev.extend([F/'checks/fit-admission.json',F/'smoke/restored.json'])
            else:
                metrics=terminal(uuid);ev.extend([F/'checkpoints/1277/commit.json',F/'checks/step-audit.json'])
            i=ORDER.index(stage);parent=sha(F/'decisions'/(ORDER[i-1]+'.json')) if i else PIN
            rec=dict(protocol=PIN,stage=stage,route=route,metrics=metrics,parent=parent,evidence={str(f.relative_to(F)):sha(f) for f in ev},time=utc())
            seal(F/'decisions'/(stage+'.json'),rec);decisions[stage]=rec
        if decisions[stage]['route']!='NEXT':
            finish(decisions[stage]['route'],stage);return
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--gpu-uuid',required=True,type=parse_uuid);args=parser.parse_args()
    assert sys.flags.optimize==0 and os.environ.get('CUDA_VISIBLE_DEVICES')==''
    os.umask(0o077)
    for d in ('checks','leases','working','logs','teacher','smoke','steps','checkpoints','decisions'):
        (F/d).mkdir(exist_ok=True,parents=True)
    with (F/'driver.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        event(F/'commands.jsonl',argv=sys.argv,action='driver-enter',python=sys.executable)
        try:
            release=read(BUNDLE/'checks/cpu-verification.json')
            assert release['status']=='CPU_FIXTURES_PASSED' and release['protocol']==PIN
            assert release['runtime_sha256']==sha(BUNDLE/'checks/source-hashes.json') and release['old_formal']==read(BUNDLE/'checks/formal-before.json')
            run(args.gpu_uuid,lock.fileno())
        except Exception as e:
            log=F/'logs'/f'incomplete-{time.time_ns()}.log';log.write_text(traceback.format_exc())
            stage=next((s for s in ORDER if not (F/'decisions'/(s+'.json')).exists()),'verification')
            finish('INCOMPLETE',stage,str(e)+' ['+str(log.relative_to(F))+']')
            raise
if __name__=='__main__':main()
