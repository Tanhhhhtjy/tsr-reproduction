"""Produce a phase-by-phase ETA driven by the instrumented full run, including archival I/O."""
import datetime as dt
import json
from pathlib import Path
import re
import statistics as st
import sys
import time
B=Path(__file__).resolve().parents[1];W=B.parent;R=B/'run';L=R/'logs'
ARCH=next((B.parents[2]/'tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs').glob('*1113a'))
G='response_generation';J='self_judge'
stages=[
 ('M0','train',None),('iter0-current','infer','0_chosen_judgement'),('pair-iter0-D1','pair','iter0/D1'),
 ('Mf0','train','iter0/D1'),('iter0-future-response','infer','0_future_response'),('iter0-future-judge','infer','0_future_judgement'),
 ('pair-iter0-D2','pair','iter0/D2'),('M1','train','iter0/D2'),('iter1-past','infer','1_rejected_response'),
 ('iter1-current','infer','1_chosen_judgement'),('pair-iter1-D1','pair','iter1/D1'),('Mf1','train','iter1/D1'),
 ('iter1-future-response','infer','1_future_response'),('iter1-future-judge','infer','1_future_judgement'),
 ('pair-iter1_future_tie_charcap_distinct-D2','pair','iter1_future_tie_charcap_distinct/D2')]
def read(p):return json.loads(p.read_bytes())
def stamp(s):return dt.datetime.fromisoformat(s).timestamp()
def fmt(t):return dt.datetime.fromtimestamp(t).astimezone().strftime('%m-%d %H:%M:%S') if t else '—'
def minutes(sec):return f'{sec/60:.1f}'
def med(xs,default):return st.median(xs) if xs else default
def event(path):return path.stat().st_mtime if path.is_file() else None
def last_launch(s):
    launches=list(re.finditer(r'^ (\d{4}-\d\d-\d\dT\S+) \[',s,re.M))
    return (stamp(launches[-1][1]),s[launches[-1].start():]) if launches else (None,s)
def trainer_clock(s,match):
    lines=[l for l in s.splitlines() if match in l]
    if not lines:return None
    for l in lines:
        t=re.search(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d[,.]\d+)',l)
        if t:return stamp(t[1].replace(',','.'))
    return None
def train_details(k,data):
    p=L/(k+'.log');s=p.read_text(errors='replace') if p.exists() else ''
    start,log=last_launch(s)
    ref=read(ARCH/'training'/k/'trainer_state.json')['global_step']
    npath=R/'data'/str(data)/'complete.json'
    n=(read(npath)['rows']//32) if data and npath.is_file() else ref
    n_found=re.findall(r'Total optimization steps\s*=\s*([\d,]+)',log)
    if n_found:n=int(n_found[-1].replace(',',''))
    steps=re.findall(r'(\d+)/'+str(n)+r' \[[^\]]*?,\s*([0-9.]+)s/it\]',log)
    sps={int(step):float(sec) for step,sec in steps}
    final_step=re.search(r'(?<!\d)'+str(n)+'/'+str(n)+r' \[([\d:]+)<00:00',log)
    loop_seconds=None
    if final_step:
        loop_seconds=sum(int(v)*60**i for i,v in enumerate(reversed(final_step[1].split(':'))))
    d=R/'models'/k/'.done.json';rec=L/(k+'.json')
    native=read(rec) if rec.is_file() else {}
    return dict(start=start,end=event(d),native=stamp(native['end']) if native.get('exit')==0 else None,
        timer=trainer_clock(log,'***** Running training'),saving=trainer_clock(log,'Saving model checkpoint to'),
        n=n,done=n if d.is_file() else max(sps,default=0),loop_seconds=loop_seconds,rates=list(sps.values())[-12:],failed=bool(native and native['exit'] and start and abs(start-stamp(native['start']))<.5))
def inference_details(k,source):
    ds=sorted((ARCH/'training_metrics/inference').glob(source+'.part*.json'))
    old=[read(x) for x in ds]
    completed=L/(k+'.merged.json')
    receipts=[read(p) for p in L.glob(k+'.shard*.json')]
    if completed.exists():
        start=min(stamp(x['start']) for x in receipts if x['exit']==0)
        actual=read(completed)['calls'];end=event(completed)
    else:
        paths=sorted(L.glob(k+'.shard*.log')); times=[]
        for p in paths:
            with p.open('rb') as f:
                first=f.read(1600).decode('utf-8','replace')
            ts,_=last_launch(first)
            if ts:times.append(ts)
        start=min(times) if times else None;actual=[];end=None
    return dict(start=start,end=end,old=old,actual=actual)
def update():
    now=time.time()
    tr={k:train_details(k,a) for k,t,a in stages if t=='train'}
    inf={k:inference_details(k,a) for k,t,a in stages if t=='infer'}
    completed_inf=[(k,v) for k,v in inf.items() if v['end']]
    ratios={G:[],J:[]};launch_overheads=[];examples={G:[],J:[]}
    for k,v in completed_inf:
        shape=len(v['old'][0]['calls'])
        if len(v['actual'])!=8*shape:raise ValueError('unexpected shard call count '+k)
        durations=[]
        for i,base in enumerate(v['old']):
            actual=v['actual'][i*shape:(i+1)*shape];durations.append(sum(c['elapsed_s'] for c in actual))
            for new,prev in zip(actual,base['calls']):
                if new['kind']!=prev['kind']:raise ValueError('inference call kind changed')
                ratios[new['kind']].append(new['elapsed_s']/prev['elapsed_s']);examples[new['kind']].append(new['requests']/new['elapsed_s'])
        launch_overheads.append(v['end']-v['start']-max(durations))
    train_rates=[v['rates'] for k,v in tr.items() if k!='M0' and v['rates']]
    rate=med([v for group in train_rates for v in group],0.)
    loops=[v for k,v in tr.items() if k!='M0' and v['loop_seconds']]
    if loops:rate=sum(v['loop_seconds'] for v in loops)/sum(v['n'] for v in loops)
    full_dpo=[v for k,v in tr.items() if k!='M0' and v['end'] and v['saving']]
    offsets=[v['timer']-v['start'] for k,v in tr.items() if k!='M0' and v['timer'] and v['start']]
    close=med([v['end']-v['saving'] for v in full_dpo],tr['M0']['end']-tr['M0']['saving'])
    setup=med(offsets,110.)
    entries=[];old_pair=[]
    for k,t,a in stages:
        if t=='train':
            d=tr[k];s,e=d['start'],d['end']
            step=med(d['rates'],rate)
            if e:rem=0
            elif d['saving']:rem=max(30,close-(now-d['saving']))
            elif d['timer']:rem=(d['n']-d['done'])*step+close
            else:rem=max(0,setup-(now-s) if s else setup)+d['n']*step+close
            desc=f"{d['done']}/{d['n']} 步"
            if d['loop_seconds']:desc+=f"，完整训练循环 {minutes(d['loop_seconds'])} 分钟，均值 {d['loop_seconds']/d['n']:.2f} 秒/步"
            elif step:desc+=f'，{step:.2f} 秒/步（'+('最近正式步速' if d['rates'] else '已完成正式循环均值')+'）'
            if d['saving'] and not e:desc+='，写盘或校验中'
            if e:desc+=f"，训练进程 {fmt(d['native'])} 结束"
        elif t=='infer':
            d=inf[k];s,e=d['start'],d['end']
            proj=max(sum(c['elapsed_s']*med(ratios[c['kind']],1.) for c in shard['calls']) for shard in d['old'])+med(launch_overheads,80.)
            rem=0 if e else max(30,proj-(now-s)) if s else proj
            desc='8 片实测，含加载和合并' if e else '本机全量吞吐，按同类原 run 分片耗时比例修正'
        else:
            receipt=L/(k+'.json');d=read(receipt) if receipt.exists() else {}
            s=stamp(d['start']) if d else None;e=event(R/'data'/a/'complete.json')
            if e and s:old_pair.append(e-s)
            rem=0 if e else med(old_pair,5.);desc='归档配对脚本'
        entries.append((k,s,e,rem,desc))
    total=sum(x[3] for x in entries);first=inf['iter0-current']
    counts=dict((name,sum(c['requests'] for _,v in completed_inf for c in v['actual'] if c['kind']==name)) for name in (G,J))
    lines=['# 同协议重建链剩余时间','',f'**截至 {fmt(now)}（UTC+8），预计约 {total/3600:.2f} 小时完成 Mf1、iter1 D2 及阶段哈希，约 {fmt(now+total)}。**',
        '正式 J1 与外评另计。外评当前规划 0.5–1.5 小时，J1 待同链 M1 实测。',
        '',f"全量 iter0-current 从 {fmt(first['start'])} 到 {fmt(first['end'])}，35,000 条回答加 35,000 条自评共 {minutes(first['end']-first['start'])} 分钟。小批 smoke 曾将同等工作量外推为约 58–60 分钟；正式分片的并行效率已证明该外推过于保守。此前整个推理链的 **4.96 小时 smoke 投影已停用**。原测量保存在 [ETA_SMOKE_MEASURED.md](ETA_SMOKE_MEASURED.md)。",
        '',f'目前已完整归档 {counts[G]:,} 条生成和 {counts[J]:,} 条自评。未跑推理按本机已完成的八片数据校准各类调用，PR #1 分片只用于估计不同阶段的相对工作量。Mf0/M1/Mf1 剩余训练按当前正式 DPO 步速推算。已知 D1/D2 决定实际步数；尚未生成的 D1/D2 暂用 PR #1 步数。收尾每训练阶段暂计 {minutes(close)} 分钟，覆盖 checkpoint、权重导出和 SHA-256。',
        '', '|阶段|实际开始|实际结束（含校验或合并）|已用 min|预计剩余 min|依据|','|---|---|---|---:|---:|---|']
    for k,s,e,rem,desc in entries:
        elapsed=minutes((e or now)-s) if s else '—'
        lines.append(f'|{k}|{fmt(s)}|{fmt(e)}|{elapsed}|{minutes(rem)}|{desc}|')
    attempts=[]
    for v in (L/'attempts').glob('*.json'):
        d=read(v)
        if d.get('exit'):attempts.append(d)
    if attempts:
        lines+=['','已退出的失败尝试（不计入剩余时间）：']
        for d in sorted(attempts,key=lambda x:x['start']):
            lines.append(f"- {d['stage']}，{fmt(stamp(d['start']))} 至 {fmt(stamp(d['end']))}，退出码 {d['exit']}。")
    lines+=['','每分钟按实际日志刷新。训练收尾耗时含完整权重与 optimizer 校验，阶段结束时间取完成回执。各分片命令、GPU、起止和退出码在 run/logs/ 与 run/logs/attempts/。']
    target=B/'ETA_UPDATE.md';tmp=target.with_suffix('.production.tmp');tmp.write_text('\n'.join(lines)+'\n');tmp.replace(target)
if __name__=='__main__':
    while True:
        update()
        if '--once' in sys.argv or (R/'complete.json').is_file():break
        time.sleep(60)
