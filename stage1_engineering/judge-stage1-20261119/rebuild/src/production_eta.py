"""Keep the measured smoke projection and refresh the remaining-work estimate from the actual reconstruction."""
import datetime,json,re,time
from pathlib import Path
b=Path(__file__).resolve().parents[1];r=b/'run';p=b/'ETA_UPDATE.md'
anchor='\n## 正式重建实时计时\n'
def read(path):return json.loads(path.read_bytes())
def tail(path,n=1<<17):
    with path.open('rb') as f:
        f.seek(max(0,path.stat().st_size-n));return f.read()
offsets={}
observed={}
while not (r/'complete.json').is_file():
    rates={};steps={}
    for stage in ('M0','Mf0','M1','Mf1'):
        path=r/'logs'/(stage+'.log')
        if not path.exists():continue
        content=tail(path);totals=re.findall(rb'Total optimization steps\s*=\s*([0-9,]+)',content)
        if not totals:
            with path.open('rb') as f:totals=re.findall(rb'Total optimization steps\s*=\s*([0-9,]+)',f.read(5<<20))
        if not totals:continue
        n=int(totals[-1].replace(b',',b''))
        done=re.findall(rb'(\d+)/'+str(n).encode()+rb' \[[^\]]*?,\s*([0-9.]+)s/it\]',content)
        if done:steps[stage]=(int(done[-1][0]),n,float(done[-1][1]))
    for f in (r/'logs').glob('*.shard*.log'):
        with f.open('rb') as stream:
            stream.seek(offsets.get(f,0));data=stream.read()
            consumed=max(data.rfind(b'\n'),data.rfind(b'\r'))+1
            offsets[f]=offsets.get(f,0)+consumed
        for line in data[:consumed].splitlines():
            key=b'INFERENCE_METRICS '
            if key not in line:continue
            try:c=json.loads(line.split(key,1)[1])
            except ValueError:continue
            observed[(f.name,c['kind'],c['elapsed_s'])]=c
    for c in observed.values():rates.setdefault(c['kind'],[]).append(c)
    if steps or rates:
        now=datetime.datetime.now().astimezone().isoformat()
        lines=[f'更新于 {now}。']
        for stage,(done,n,sec) in steps.items():
            lines.append(f'{stage} 已记录 {done}/{n} 步，当前约 {sec:.2f} 秒/步，剩余纯训练约 {(n-done)*sec/60:.1f} 分钟。')
        for k,group in rates.items():
            count=sum(x['requests'] for x in group);seconds=sum(x['elapsed_s'] for x in group)
            if seconds:
                throughput=count/seconds
                lines.append(f'{k} 已记录 {count:,} 条，单卡按完成调用加权约 {throughput:.2f} 条/秒；剩余相同类型按八卡折算约 {max(0,175000-count)/throughput/8/3600:.2f} 小时。')
        lines.append('推理计数按分片日志已返回的完整调用累计，暂未返回的调用计入剩余量。优化器落盘、完整哈希与外评另计。')
        raw=p.read_text().split(anchor,1)[0];temp=p.with_suffix('.live.tmp');temp.write_text(raw.rstrip()+'\n'+anchor+'\n'+'\n\n'.join(lines)+'\n');temp.replace(p)
    time.sleep(60)
