"""Detached observer, independent terminal check and resource/ETA receipts."""
from paths import *
import math,statistics,traceback
from supervisor import ledger
from reporting import write_report
def alive(pid):
    try:
        cmd=(Path('/proc')/str(pid)/'cmdline').read_bytes()
        return b'src/driver.py' in cmd and os.getsid(pid)==pid
    except (FileNotFoundError,ProcessLookupError):return False
def metrics(path):
    rows=read(path);ds=[r['diag'] for r in rows];cs=[d['cosine'] for d in ds if d['cosine'] is not None]
    ratio=statistics.median(d['ratio'] for d in ds);cos=statistics.median(cs) if cs else None
    factors=[d['clip'] for d in ds];saturated=[v for d in ds for v in d['saturation']['grad_norms']]
    return dict(count=len(ds),ratio_median=ratio,cosine_median=cos,coactive=len(cs),clip_below_quarter=sum(f<.25 for f in factors),
                flags=dict(nonfinite=not all(math.isfinite(v) for v in [*cs,*factors,*[d['ratio'] for d in ds]]),zero_supervised_signal=any(not any(d['norms'][k]>0 for d in ds) for k in ['human','program']),strong_cancellation=ratio<.20,negative_supervised_cosine=cos is not None and cos<-.25,clip_dominates=sum(f<.25 for f in factors)>=24,saturated_signal_zero=bool(saturated and not any(g>0 for g in saturated))))
def summarize():
    s=read(RUN/'summary.json');assert s['terminal'] and s['protocol']==PIN
    assert filehash(OLD/'training/kernelcheck/result.json')==read(RUN/'protocol-final.json')['prior_terminal_sha256']
    stages=s['stages'];checks={};msg=[]
    gate=RUN/'checks/numerical-admission.json'
    if gate.exists():
        g=read(gate);assert g['protocol']==PIN and g['old_hard']==64 and g['new_hard']==128 and g['verified_cache']==11850 and g['anchors']==120
        checks['numerical']=g;msg.append('缓存 11,850 个方向、KL 教师锚 120 个复用。原 64 及新增 128 个方向的同路径重放逐位一致。')
    for tag in ('kernelcheck','kernelcheck_split'):
        d=RUN/'training'/tag
        if (d/'numerical-replay.json').is_file():
            rep=read(d/'numerical-replay.json');assert len(rep)==32
            for c in rep:
                for i,t in enumerate(c['temperatures']):
                    assert t['outside']==(abs(t['cache_gap'])>g['limits'][i]) and t['flip']==((t['cache_gap']>0)-(t['cache_gap']<0)!=(t['full_gap']>0)-(t['full_gap']<0))
                    assert t['passed']==(not t['outside'] or not t['flip'])
        if (d/'gradients.json').is_file():
            m=metrics(d/'gradients.json');checks[tag]=m
            if tag in stages and stages[tag]['result'].get('reason')=='梯度复核线触发':
                assert m['count']==32 and m['flags']==stages[tag]['result']['flags'] and any(m['flags'].values())
            msg.append(f"{tag} 梯度见证 {m['count']}/32，合成梯度范数比中位数 {m['ratio_median']:.6f}，双排序梯度余弦中位数 {m['cosine_median']}，剪裁系数 <0.25 的块数 {m['clip_below_quarter']}。")
    for tag in ('cold','cold_split'):
        d=RUN/'training'/tag
        if (d/'observed.json').is_file():
            exp=read(RUN/'training'/tag.replace('cold','kernelcheck')/'expected-next.json')
            hit=read(d/'observed.json')==exp
            assert (stages[tag]['result']['route']=='COLD_PASS')==hit;checks[tag]=hit
    for tag in ('drift','drift_split'):
        d=RUN/'training'/tag/'drift.json'
        if d.exists():
            a=read(d)['metrics'];flags=[a['valid']<64,a['large_program_edits']>=8,a['base_compatible']-a['online_compatible']>=4,any(x>8 for x in a['mean_length_changes'].values())]
            route=('STOP_D0_ZERO_FIT' if tag.endswith('_split') else 'RECHECK_SPLIT_FROM_ZERO') if any(flags) else ('ALLOW_FROM_ZERO_SPLIT' if tag.endswith('_split') else 'ALLOW_FROM_ZERO_ORIGINAL')
            assert stages[tag]['result']['route']==route;checks[tag]=dict(checked=True,metrics=a)
            msg.append(f"{tag} 有效方向 {a['valid']}/64，大编辑程序方向 {a['large_program_edits']}/32，路由 {route}。")
    steps=sorted((RUN/'fit/steps').glob('*.json'))
    for i,p in enumerate(steps,1):
        st=read(p);assert st['step']==i and math.isclose(st['loss'],math.fsum(v['coef']*v['loss'] for v in st['terms']),abs_tol=1e-10)
    assert len(steps)==s['formal_steps']
    if s['route'].startswith('STOP_D0'):assert not steps
    if len(steps)==1277:assert filehash(RUN/'fit/terminal-adapter/adapter_model.safetensors')==stages['fit']['result']['adapter']
    panel={k:a['status'] for k,a in s['panels'].items()}
    if any(v not in ('NOT_MEASURED','INCOMPLETE') for v in panel.values()):assert read(RUN/'checks/independent-panel-gates.json')['protocol']==PIN
    book=ledger();new=book['gpu_seconds'];assert all(r['started_on_empty_uuid'] and not r['foreign_before'] and (r['end'] or s['route']=='INCOMPLETE') for r in book['leases'])
    assert math.isclose(new,s['gpu_seconds']);old=read(OLD/'resource-ledger.json')['gpu_seconds']
    diag=sum(r['card_seconds'] for r in read(HOME/'kernelcheck-diagnosis/resource-ledger.json'))+sum(r['card_seconds'] for r in read(NUM/'resource-ledger.json'))
    save(RUN/'checks/terminal-independent.json',dict(verified=True,route=s['route'],formal_steps=len(steps),panels=panel,checks=checks,old_gpu_seconds=old,resume_gpu_seconds=new,diagnostics_seconds=diag,total_with_diagnostics_seconds=old+new+diag,external_api=0,protocol=PIN))
    save(RUN/'checks/commands-and-evidence.json',dict(launch=read(RUN/'launch.json'),leases=book['leases'],script_hashes={p.name:filehash(p) for p in SRC.glob('*.py')},stage_hashes={p.name:filehash(p) for p in (RUN/'stages').glob('*.json')}))
    dest=RUN/'REPORT.md';body=dest.read_text().split('\n## 独立终核')[0]
    dest.write_text(body+'\n## 独立终核\n\n'+'\n\n'.join(msg)+f'\n\n本次恢复 {new/3600:.4f} 卡时，原运行 {old/3600:.4f} 卡时；另计两次数值诊断 {diag/3600:.4f} 卡时。\n\n[末态独立核验](checks/terminal-independent.json) · [命令与证据](checks/commands-and-evidence.json)\n')
def main():
    pid=int(sys.argv[1])
    while True:
        sm=RUN/'summary.json';progress=RUN/'progress.json'
        if sm.exists() and read(sm).get('terminal'):break
        if not alive(pid):
            save(RUN/'resource-ledger.json',ledger());write_report('driver-lost',dict(route='INCOMPLETE',reason='detached driver lost'),True);break
        if progress.exists():
            a=read(progress);st=a.get('stage','');part=a.get('detail',{});estimate=a.get('stage_remaining_seconds')
            if st.startswith(('fit','drift','kernelcheck')):
                if st.startswith('kernelcheck'):
                    f=RUN/'training'/st/'gradients.json'
                    if f.exists():
                        gr=read(f);estimate=statistics.mean(r['seconds'] for r in gr)*(32-len(gr)) if gr else None
                else:
                    folder=RUN/'fit' if st=='fit' else RUN/'training'/st;roll=[read(f)['seconds'] for f in sorted((folder/'steps').glob('*.json'))[-16:]]
                    if roll and part.get('step'):estimate=statistics.mean(roll)*max(0,part.get('total',0)-part['step'])
            save(RUN/'eta.json',dict(utc=utc(),stage=st,estimated_remaining_stage_seconds=estimate,inherited_postcache_estimate_hours=read(RUN/'preflight/cache.json')['estimated_remaining_hours']))
        time.sleep(8)
    try:summarize()
    except Exception as e:
        save(RUN/'checks/terminal-verification-error.json',dict(error=repr(e),traceback=traceback.format_exc()));raise
if __name__=='__main__':main()
