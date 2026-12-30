"""Unconditional post-return D5 measurement ledger; only a complete success permits Fit."""
from pathlib import Path
import sys,json,math,datetime
A=Path(__file__).resolve().parent
sys.path.insert(0,str(A.parent/'src'))
from base import *
J=FIT/'v5'
def clock(t):return datetime.datetime.fromtimestamp(t,datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="milliseconds")
def resources():
    raw=D/'lease-final.json'
    lease=read(raw)
    grip=read(D/'devices/granted.json')
    event=lease['return_proof'];last=event['last']
    assert lease==read(D/'resource-ledger.json')
    assert lease['segment']==1 and lease['mode']=='d5' and lease['protocol']==pin()
    assert lease['start']==grip['go']==grip['wall'] and grip['ready']<=lease['start']
    assert grip['binding']['kind']=='socket' and grip['binding']['d5']==pin()
    assert grip['binding']['v5']==hashfile(J/'protocol.json')
    assert grip['binding']['receipt']==grip['authorization']['receipt']
    assert grip['edge']=='wave8_socket'
    assert lease['full_handoff_check'] and lease['exits']==[0,0] and not lease['reason']
    assert lease['outcome'] in ('D5_AUDIT','STOP_D5')
    assert 0<lease['seconds']<=2100 and abs(lease['card_hours']-lease['seconds']/1800)<1e-12
    assert event['confirmed'] and event['memory_at_handoff']>=220 and last['donor'] and last['gib']>=220
    assert lease['both_exited']<=event['free_read']<=event['closed']<=event['upstream_at']<=last['time']
    assert event['closed']-lease['start']<=2100 and event['upstream_at']-event['closed']<=300
    assert len(grip['before'])==2 and all([s['uuid']for s in v]==UIDS and all(not s['pids'] and 0<=s['used']<100*2**20 for s in v)for v in grip['before'])
    tag=lease['lease']
    reserved=[read(D/'signals'/f'{tag}-{n}-reserve.json')for n in range(2)]
    assert all(row['uid']==UIDS[n] and row['allocated_bytes']==28*2**30 and row['pid']==lease['pids'][n] for n,row in enumerate(reserved))
    times=lease['return_requests']
    return dict(lease=tag,uuid=lease['uuid'],proof_sha=hashfile(raw),own_exit_status=lease['exits'],start=clock(lease['start']),
          both_gone=clock(lease['both_exited']),free=clock(event['free_read']),closed=clock(event['closed']),reclaimed=clock(event['upstream_at']),
          reserve_after_go_s=[x['allocated']-lease['start']for x in reserved],release_span_us=round((max(times)-min(times))*1e6),
          owners=last['owners'],memory_at_close=event['memory_at_handoff'],memory_at_proof=last['gib'],seconds=lease['seconds'],
          gpu_hours=lease['card_hours'],observer_delay=event['upstream_delay'],grant_hash=hashfile(D/'devices/granted.json'))
def summary():
    verify_pin()
    v=read(A/'verified.json')
    assert v['verification']
    measured=v['tapes'];est=v['estimates']
    complete=all(x in measured for x in STAGES)
    no_run=[x for x in STAGES if x not in measured]
    if 'training' not in est:no_run.append('48-step disposable update')
    n=est.get('training',{}).get('steps',0)
    assert n in (0,48)and len(list((D/'training/steps').glob('*.json')))==2*n
    assert not any(p.suffix in ('.pt','.safetensors','.bin')for p in (D/'training').rglob('*'))
    assert not list((J/'run/training/formal/steps').glob('*.json'))
    stop=D/'signals/stop.json'; ok=v['eligible']
    assert ok==(complete and not v['failed'])==(not stop.exists())
    assert read(D/'lease-final.json')['outcome']==('D5_AUDIT'if ok else'STOP_D5')
    if ok:
        assert all(len(v['gates'][g])==ncheck for g,ncheck in [('G1',5),('G2',5),('G3',11)])
    return dict(route='FIT_AFTER_CONFIRMED_HANDOFF'if ok else'STOP_D5',protocol=pin(),fit_protocol=hashfile(J/'protocol.json'),
        verified=True,full_handoff_check=True,verified_utc=v['verified_utc'],resource=resources(),counts=measured,
        gates=v['gates'],failed=v['failed'],estimates=est,unmeasured=no_run,disposable_steps=n,discarded=n==48,formal_at_decision=0,
        formal_fits_at_gate=0,panels_at_gate=0,trajectory_saved=False,external_api=0,source=hashfile(A/'verified.json'),
        stop_utc=read(stop)['utc']if stop.exists()else None,exclusion=hashfile(D/'PERMANENT_EXCLUSIONS.json'))
def describe(x):
    estimate=x['estimates'];before=estimate['base_Q'];r=x['resource']
    df=before['family']['quorum4']
    rows=['# BlindCheck-Cal v5 · D5 微验证','',f"**{x['route']}**。微更新 {x['disposable_steps']}/48 步。判定时正式训练 0/384 步，四面板未评。"]
    if x['failed']:rows+=['','未过项为 '+ '、'.join(x['failed'])+'。按预定规则停止，不重试，不启动正式拟合。']
    else:rows+=['','三组预检全部通过。一次性更新的两进程已退出，未保存适配器，正式训练仅可从原基座零增量开始。']
    rows+=['','## 判定明细','','|门|读数|阈值|','|---|---|---|',
      f"|G1 首步|双对 {before['both']}/48，正确 {before['views']}/96，触顶 {before['cap']}/96|≥40，≥86，≤1|",
      f"|G1 四项枚举及开放路由|{df['double']}/8，Focus {before['mixed_focus']}/16|≥7，≥15|"]
    if 'post_Q' in estimate:
        after=estimate['post_Q']
        rows.append(f"|G2 更新后首步|{after['both']}/48，较原模型 {after['both']-before['both']:+d} 源|≥40，少对不超过 1|")
    if 'dual_both'in estimate:rows.append(f"|G2 双值题主张全对|{estimate['dual_both']}/24|≥22|")
    if 'unique_match'in estimate:
        b=estimate['unique_match']
        rows.append(f"|G2 端到端及唯一匹配服从|{estimate['e2e_both']}/48，{b['follow']}/{b['eligible']}|≥40，100%|")
    for st,text in [('pair','原模型'),('postb','48 步后')]:
        if st+'_people'in estimate:
            h=estimate[st+'_people']
            rows.append(f"|G3 {text}|有效 {h['valid']}/96，误写 {h['wrong_marker']}，混入 {estimate[st+'_leak']}/16|≥94，0，≤1|")
            rows.append(f"|G3 {text} 48 对人票|排对 {h['correct']}/48，平均绝对分差 {h['mean_abs_delta']:.6f}，平均绝对位置偏置 {h['mean_abs_bias']:.6f}|下降≤1，保留≥75%，偏置增加≤0.05|")
    if 'training'in estimate:
        train=estimate['training']
        rows.append(f"|G3 真实初始 KL、梯度|{train['initial_KL']}，有限 {train['finite']}|四路精确 0，全步有限|")
    if x['unmeasured']:rows+=['','因早停未执行 '+'、'.join(x['unmeasured'])+'。未测项不参与数值解释。']
    rows+=['','## 首步逐族核查','','|训练侧诊断族|原模型双对 / 单视图|微更新后双对 / 单视图|','|---|---|---|']
    for name,s in sorted(before['family'].items()):
        p=estimate.get('post_Q',{}).get('family',{}).get(name)
        rows.append('|'+name+'|'+str(s['double'])+'/8，'+str(s['views'])+'/16|'+(str(p['double'])+'/8，'+str(p['views'])+'/16'if p else'未测')+'|')
    rows+=['','## 解释边界与核验','',
      '训练侧固定诊断，48 源双变体、16 道 D2 混合题与 48 对 D2 人票。程序题由两个求解器核对。永久排除从 1,103 条扩大为 1,487 条。开放分支保留 128 个零可见槽位。人票两端都固定使用空摘要的开放分支，T=3 双序消偏，缺失方向按该对错误计，分差与偏置按零计，分母固定为 48。该批人票参与微更新，不能用于独立泛化推断。',
      '',f"D5 协议 {x['protocol']}。拟合协议 {x['fit_protocol']}。逐项判据见 [D5_SUMMARY.json](D5_SUMMARY.json)，原始回执见 [d5/raw](d5/raw)，独立复算见 [verified.json](d5/analysis/verified.json)。",
      '','## 资源和归还','',f"双卡自 {r['start']} 至 {r['both_gone']}，{r['seconds']:.3f} 秒，{r['gpu_hours']:.6f} A800 卡时。{r['free']} 确认双卡空闲，{r['closed']} 关闭连接，{r['reclaimed']} 确认归还。主机归还时可用 {r['memory_at_close']:.2f} GiB。详见 [原始账本](d5/lease-final.json)。外部研究 API 零次，HH375 和 TSR 未启封。"]
    return '\n'.join(rows)+'\n'
if __name__=='__main__':
    clear_devices()
    x=summary();write(D/'summary.json',x);write(D.parent/'D5_SUMMARY.json',x)
    put(A/'automatic-report.md',describe(x),True)
    if not (D.parent/'D5_REPORT.md').exists():put(D.parent/'D5_REPORT.md',describe(x),True)
    status(x['route'],disposable_steps=x['disposable_steps'],gpu_hours=x['resource']['gpu_hours'],failed=x['failed'],verified=True,proof=x['resource']['proof_sha'])
    print(x['route'],x['failed'])
