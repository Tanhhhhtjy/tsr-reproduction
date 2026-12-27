"""Detached end-of-run verifier and human report. Never imports a model."""
from paths import *
import collections,math,subprocess
def driver_is_alive(launch):
    try:
        proc=Path('/proc')/str(launch['pid'])
        args=(proc/'cmdline').read_bytes().split(b'\0')
        return os.getsid(launch['pid'])==launch['sid'] and any(a.endswith(b'src/driver.py') for a in args)
    except (FileNotFoundError,ProcessLookupError):return False
def summarize():
    summary=read(RUN/'summary.json');assert summary['terminal']
    book=read(RUN/'resource-ledger.json');leases=[read(f) for f in (RUN/'leases').glob('*.json')]
    assert all(l['started_on_empty_uuid'] and not l['foreign_before'] for l in leases)
    unresolved=[l['lease'] for l in leases if not l['end']]
    if unresolved:assert summary['route']=='INCOMPLETE'
    total=math.fsum(x['seconds'] for x in leases)
    assert math.isclose(total,book['gpu_seconds']) and summary['external_api']==0
    stages=summary['stages']
    evidence={};details={}
    if 'witness' in stages:
        from stage_audit import batch_check
        details['batch']=batch_check()
    cachepath=RUN/'preflight/cache.json'
    if cachepath.exists():
        c=read(cachepath);rows=read(RUN/'checks/cache-rows.json');mask=read(V2/'schedule-mask.json');e=read(RUN/'preflight/eligibility.json')
        assert len(rows)==11850 and filehash(RUN/'checks/cache-rows.json')==c['bank_hash']
        allow={f"{z['position']:04d}-{i}" for b in mask for z in b['human'] if z['safety_allowed'] for i in range(2)}
        marks={};tokens=0
        for k,r in rows.items():
            d=RUN/'raw'/r['stage']/r['group']/k;v=read(d/'receipt.json')
            assert objhash(v['record'])==v['sha256']==r['receipt'] and filehash(d/'online.json')==r['online'] and r['row_sha256']==v['record']['score_row']
            marks[k]=v['record']['coords'];tokens+=len(v['record']['ids'])
        active={k[:-2] for k in allow if k.endswith('-0') and all(marks[k[:-1]+str(i)]['mark'] is not None for i in (0,1))}
        assert len(active)==c['active_human'] and len(allow)==9546 and sum(x['active'] for x in e['program'])==c['active_program']
        assert sorted(k for k in e['anchors'] if not marks[k]['body_end'])==sorted(c['missing_open_anchors'])
        assert tokens==c['train_tokens']
        details['cache']=dict(actual=len(rows),complete_human=len(active),program=c['active_program'],body_anchor_missing=len(c['missing_open_anchors']),tokens=tokens)
    fit_steps=sorted((RUN/'fit/steps').glob('*.json'));assert summary['formal_steps']==len(fit_steps)
    if fit_steps:
        for i,f in enumerate(fit_steps,1):
            v=read(f);assert v['step']==i and math.isclose(v['loss'],math.fsum(t['coef']*t['loss'] for t in v['terms']),abs_tol=1e-11)
        if len(fit_steps)==1277:
            assert filehash(RUN/'fit/terminal-adapter/adapter_model.safetensors')==read(RUN/'training/fit/result.json')['adapter']
    panel_status={k:v['status'] for k,v in summary['panels'].items()}
    if any(v not in ('NOT_MEASURED','INCOMPLETE') for v in panel_status.values()):
        assert (RUN/'checks/independent-panel-replay.json').is_file()
    for dir in ('stages','preflight','panels','checks'):
        for f in (RUN/dir).glob('*.json'):
            if f.name not in ('terminal-independent.json','commands-and-evidence.json'):evidence[str(f.relative_to(RUN))]=filehash(f)
    save(RUN/'checks/terminal-independent.json',dict(verified=True,terminal_route=summary['route'],accounted_gpu_seconds=total,lease_count=len(leases),unclosed_leases=unresolved,resource_total_is_lower_bound=bool(unresolved),completed_optimizer_steps=len(fit_steps),panel_status=panel_status,details=details,external_research_api=0))
    save(RUN/'checks/commands-and-evidence.json',dict(protocol=PIN,driver=read(RUN/'launch.json'),leases=[dict(uuid=l['uuid'],command=l['command'],began=l['began'],end=l['end'],seconds=l['seconds'],exit=l.get('exit_code')) for l in leases],evidence=evidence,code={p.name:filehash(p) for p in SRC.glob('*.py')}))
    lines=['# ScoreCal 最终回执','',f"**{summary['route']}**。正式拟合完成 {len(fit_steps)}/1277 步。GPU 总用量 {total/3600:.4f} A800 卡时，外部研究 API 调用 0。",'',f"最终协议 SHA-256 为 `{PIN}`。人票完整对下限 4,535，缓存目标 11,850 个方向。"]
    if 'batch' in details:lines+=['',f"批量见证选用 B{details['batch']['chosen']}。完整词元序列至少须有 254/256 一致；各批量结果见[独立复算](checks/independent-batch.json)。"]
    if 'cache' in details:
        c=details['cache'];lines+=['',f"已核对缓存 {c['actual']} 个方向，人票双侧完整 {c['complete_human']}/4773，程序排序保留 {c['program']}/1152 个视图，开放 KL 锚缺失 {c['body_anchor_missing']}/96。"]
    if unresolved:lines+=['',f"有 {len(unresolved)} 个租约缺少退出回执，上述卡时只覆盖最后一次心跳，实际总用量以此为下界。"]
    lines+=['','|阶段|实际结果|回执|','|---|---|---|']
    for name,s in stages.items():
        v=s['result'];lines.append(f"|{name}|{v.get('route',name)} {v.get('reason','')}|[记录](stages/{name}.json)|")
    lines+=['','|面板|状态|','|---|---|']+[f'|{k}|{v}|' for k,v in panel_status.items()]
    if len(fit_steps)==1277:
        lines+=['','[闭式、公开、自产池逐方向读数](panels/directions.json) · [末步权重](fit/terminal-adapter/adapter_model.safetensors)']
    lines+=['','[独立核验](checks/terminal-independent.json) · [全部阶段结果](summary.json) · [资源账](resource-ledger.json) · [命令与证据哈希](checks/commands-and-evidence.json)']
    temp=RUN/'REPORT.completed.tmp';temp.write_text('\n'.join(lines)+'\n');temp.replace(RUN/'REPORT.md')
if __name__=='__main__':
    launch=read(RUN/'launch.json')
    while not read(RUN/'summary.json')['terminal']:
        if not driver_is_alive(launch):
            time.sleep(3)
            if read(RUN/'summary.json')['terminal']:break
            from reporting import recount,write_report
            from supervisor import ledger
            save(RUN/'resource-ledger.json',ledger())
            recount();write_report('driver-lost',dict(route='INCOMPLETE',reason='驱动退出且未写终局回执；保留已封存事实、最后一次资源心跳和退出状态缺口。',next=None),True)
            break
        time.sleep(12)
    try:summarize()
    except Exception as exc:
        import traceback
        save(RUN/'checks/terminal-verification-error.json',dict(verified=False,at=utc(),error=str(exc),traceback=traceback.format_exc()))
        raise
