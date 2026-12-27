"""Preserve the rebuild table and append measured timings from formal command receipts."""
import datetime as dt
import json
from pathlib import Path
import re
import sqlite3
import time

B=Path(__file__).resolve().parents[1]
F=B.parent/'formal'
path=B/'ETA_UPDATE.md'
base=path.read_text().split('\n## 正式回放与外评')[0]
read=lambda p:json.loads(p.read_bytes())
stamp=lambda s:dt.datetime.fromisoformat(s)
fmt=lambda t:t.astimezone().strftime('%m-%d %H:%M:%S')
started=stamp(read(B/'run/logs/M0.json')['start'])
finished=stamp(read(B/'run/complete.json')['time'])
base_lines=base.splitlines()
base_lines[2:4]=[f'**同协议重建于 {fmt(finished)}（UTC+8）完成。** 从正式 M0 启动至 iter1 D2 完成共 {(finished-started).total_seconds()/3600:.2f} 小时，含 Mf0 硬件重试、阶段写盘与校验。']
for i,line in enumerate(base_lines):
    if line.startswith('目前已完整归档'):
        base_lines[i]='全量共归档 175,000 条回答与 175,000 条自评。下表完成时间包含分片合并或模型哈希。'
    if line.startswith('每分钟按实际日志刷新'):
        base_lines[i]='训练、推理、配对各次命令、分片吞吐、GPU UUID 与退出码见 run/logs/ 及 run/logs/attempts/。'


def update():
    now=dt.datetime.now().astimezone()
    lines=['','## 正式回放与外评','',f'截至 {fmt(now)}（UTC+8）。','',
           '|阶段|实际开始|实际结束|耗时 min|退出码|','|---|---|---|---:|---|']
    for name,pattern in [('冻结 holdout','freeze.json'),('两题工程预检','j1-development.json'),
                         ('预算','budget.json'),('8 卡 J1，全部分片','formal-j1-*.json'),
                         ('官方双向盲评','official-blind.json'),('从原始回执重算核验','verify-evidence.json')]:
        receipts=[read(p) for p in (F/'logs').glob(pattern)]
        if receipts:
            a=min(stamp(x['start']) for x in receipts);b=max(stamp(x['end']) for x in receipts)
            lines.append(f"|{name}|{fmt(a)}|{fmt(b)}|{(b-a).total_seconds()/60:.2f}|{','.join(map(str,sorted({x['exit'] for x in receipts})))}|")
            continue
        log=F/'logs'/pattern.replace('.json','.log')
        if log.is_file():
            with log.open('rb') as fp: header=fp.read(2000).decode('utf-8','replace')
            a=stamp(re.search(r'(\d{4}-\d\d-\d\dT\S+) \[',header)[1])
            lines.append(f'|{name}|{fmt(a)}|运行中|{(now-a).total_seconds()/60:.2f}|—|')
        else:lines.append(f'|{name}|—|—|—|—|')
    if (F/'annotations.sqlite').exists():
        with sqlite3.connect(f'file:{F}/annotations.sqlite?mode=ro',uri=True) as con:
            n,usd=con.execute("SELECT count(*),coalesce(sum(usd),0) FROM req WHERE status='done'").fetchone()
        completed=len(list((F/'comparisons').glob('*.json')))
        lines+=['',f'已归档 {n:,} 个成功请求，按回执 usage 折算 ${usd:.4f}；已有 {completed}/300 道题完成全部所需比较。']
    terminal=(F/'execution-receipt.json').is_file()
    fail=any(read(p)['exit'] for p in (F/'logs').glob('*.json'))
    if terminal:lines.append('回放、外评和回执核验均已完成，详见 [正式结果](../formal/RESULTS.md)。')
    elif fail:lines.append('有命令非零退出，恢复情况以该命令日志与后续回执为准。')
    else:lines.append('预计外评从启动起约 0.5–1.5 小时，受各快照 TPM 和实际 prompt 长度影响。')
    tmp=path.with_suffix('.formal.tmp');tmp.write_text('\n'.join(base_lines+lines)+'\n');tmp.replace(path)
    return terminal or fail


if __name__=='__main__':
    while not update():
        time.sleep(30)
