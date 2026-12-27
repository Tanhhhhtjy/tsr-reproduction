from paths import *
from collections import Counter

def write_report(stage, result, terminal=False):
    account = read(RUN/'resource-ledger.json') if (RUN/'resource-ledger.json').exists() else dict(gpu_seconds=0,leases=[],external_api=0)
    save(RUN/'resource-ledger.json',account)
    stages=sorted((RUN/'stages').glob('*.json'))
    item=dict(stage=stage,at=utc(),result=result)
    dest=RUN/'stages'/(stage+'.json')
    save(dest,item)
    history={f.stem:read(f) for f in sorted((RUN/'stages').glob('*.json'))}
    states={k:(read(RUN/'panels'/(k+'.json')) if (RUN/'panels'/(k+'.json')).exists() else dict(status='NOT_MEASURED')) for k in ('closed','public','pool')}
    stepfiles=list((RUN/'fit/steps').glob('*.json'))
    out=dict(protocol=PIN,stages=history,route=result.get('route','RUNNING'),terminal=terminal,gpu_seconds=account['gpu_seconds'],external_api=0,formal_steps=len(stepfiles),panels=states)
    save(RUN/'summary.json',out)
    save(RUN/'progress.json',dict(stage=stage,utc=item['at'],route=out['route'],terminal=terminal,next=result.get('next'),eta=result.get('eta'),gpu_seconds=account['gpu_seconds'],formal_steps=len(stepfiles)))
    lines=['# ScoreCal 正式运行记录','',f"当前阶段 {stage}。路由 {out['route']}。",f"正式训练已提交 {len(stepfiles)} 步。累计 {account['gpu_seconds']/3600:.4f} 卡时。外部研究 API 调用 0。",'','|阶段|回执|','|---|---|']
    for name in history: lines.append(f'|{name}|[记录](stages/{name}.json)|')
    lines.extend(['','|评测面板|状态|','|---|---|']+[f'|{k}|{v["status"]}|' for k,v in states.items()])
    if 'reason' in result: lines+=['',str(result['reason'])]
    lines+=['','[独立复核](checks/independent.json) · [资源账](resource-ledger.json) · [进度](progress.json)']
    temp=RUN/'REPORT.tmp';temp.write_text('\n'.join(lines)+'\n');temp.replace(RUN/'REPORT.md')

def recount():
    book=[read(f) for f in (RUN/'leases').glob('*.json')]
    raw={}
    for d in (RUN/'raw').iterdir():
        if d.is_dir() and not d.is_symlink():
            completed=[read(f) for f in d.glob('*/done.json')]
            raw[d.name]=dict(groups=len(completed),directions=sum(len(r['keys']) for r in completed))
    p=read(REV/'protocol-supplement.json');assert p['launch_allowed'] and filehash(REV/'protocol-supplement.json')==SAFETY_PIN
    ex=set(read(REV/'exclusions.json')['excluded_direction_ids'])
    for f in (RUN/'inputs').glob('*/index.json'):
        rows=read(f);assert not set(rows)&ex
    save(RUN/'checks/independent.json',dict(utc=utc(),protocol=PIN,sealed_raw_counts=raw,leases=len(book),gpu_seconds=sum(x['seconds'] for x in book),excluded_direction_intersection=0))
