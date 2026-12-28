"""Initial supply decision. Recompute from unchanged T=1 output, before any human cache or fitting."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
def main():
    clear_devices()
    z=read(RUN/'independent-near.json');a=read(RUN/'supply-audit.json');raw=read(RUN/'supply.json')
    r=read(D/'lease-final.json');d2=read(F.parent/'D2_SUMMARY.json')
    grant=read(D/'devices/granted.json')
    workers=[r['worker'][u]for u in UIDS]
    assert (z['kept'],z['classes'],z['valid'])==(raw['n_selected'],raw['by_kind'],raw['pass_supply'])
    assert z['all_rows']and z['requests']==1152 and a['all']['directions']==z['parsed']==1152
    assert a['all']['correct']==760 and a['all']['incorrect']==392 and z['possible']==81
    assert r['full_handoff_check']and r['outcome']=='BLOCKED_NEAR_SUPPLY'
    assert d2['verified'] and d2['full_handoff_check'] and r['protocol']==protocol_digest()
    assert r['allocation_under_1s']is False and r['entry_under_1s']
    assert set(raw['by_kind'])=={'logic','number'}and 16<=raw['n_selected']<=72
    assert a['kinds']['record']['incorrect']==0
    dp=RUN/'raw/neighbors'
    rows=read(RUN/'seals/neighbors.json')
    assert len(rows['batches'])==144 and len(rows['rows'])==1152
    all_batches=[check_frozen(dp/k/'receipt.json',digest)for k,digest in rows['batches'].items()]
    assert all(t['protocol']==protocol_digest()and not t['adapter']and t['lease']==read(D/'devices/return.json')['lease']for t in all_batches)
    times=r['stages']['neighbors']
    actual=times['end_shards']-times['start_stage']
    costs=dict(Fit_part1=r['allocated_gpu_h'],D2=read(D2/'lease-final.json')['allocated_gpu_hours'])
    costs['total_gpu_h']=sum(costs.values())
    keys=['neighbors','blind','extract','pair']
    counts={k:sum(len(x['rows']) for x in all_batches if x['stage']==k)for k in keys}
    record=dict(status=r['outcome'],scope='First Fit cache lease; no eligibility waiver or restart',d2=DPIN,cache=protocol_digest(),
         spec_sha=read(V3/'cache-protocol.json')['accepted'],fit_steps=0,api_count=0,full_panel_reads=0,fit_attempts=0,
         source='Qwen/Qwen2.5-14B-Instruct BF16 base',sampler='preassigned T1 K4 cap24 full vocab',native=counts,teacher_claim_tapes=1152,
         teacher_verdict_tapes=1152,panels={x:'NOT_RUN'for x in ['closed','public','single_temperature','multiple_temperature','short_appendix','training_monitor']},
         gate={'count':True,'number':True,'logic':True,'record':False,'passed':False},
         checkpoints=0,resource=costs,lease=r,readback=z,totals=a['all'],kinds=a['kinds'],families=a['counts'],
         distinct_raw_directions=len(rows['rows']),raw_peak_GiB=max(t['max_allocated']for t in all_batches)/2**30,
         sample_seconds=actual,directions_s=z['requests']/actual,reference_fp32=False,
         receipts={str(p.relative_to(V3)):hashfile(p)for p in (RUN/'seals/neighbors.json',COLD/'near-kept.json',RUN/'supply.json',RUN/'independent-near.json',RUN/'supply-audit.json',D/'lease-final.json',D/'devices/post-ancestry.json',V3/'checks/gradient.json',V3/'checks/scheduler.json')})
    write(V3/'SUPPLY_SUMMARY.json',record)
    write(F.parent/'FIT_SUMMARY.json',record)
    detail=[]
    for name,stats in sorted(a['counts'].items()):
        detail.append('| '+name+' | '+' | '.join(str(stats.get(k,0))for k in ['roots','all_good','all_bad','mixed','correct','kept'])+' |')
    text=f"""# BlindCheck-Cal v3 正式训练准入

**BLOCKED_NEAR_SUPPLY。** [D2 两关均过](D2_REPORT.md)。Fit 仅执行了训练侧同源近邻采样。26 对符合总量区间 16 至 72，但数值、逻辑、记录三类中缺记录。按原方案停在这里。正式步数 0/384，无末步适配器，无四面板结果，不能据此判模型不合格。

## 哪一步缺数据

对 288 个固定训练源各取先前哈希选定的一个变体。原始 Qwen2.5-14B-Instruct 无适配器，以温度 1、完整词表、上限 24 个词元，按预定种子各采 4 次。1,152 次均自然结束并通过解析。共 760 次正确，392 次错误。每个源至多保留一个原生正确和错误答案对，不能跨题凑对。

| 家族 | 源 | 四答全对 | 四答全错 | 正误都有 | 正确方向 / 96 | 保留对 |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(detail)}
| 合计 | 288 | 175 | 82 | 31 | 760 / 1,152 | 26 |

31 个可以区分正误的源中，5 个 courier 源没有字符长度比达到 0.8 的正负组合。余下 26 个源共 81 个合格组合，每源只取一个。26 对全部等长，长胜和短胜均为 0，不存在再经配平被抽掉的记录对。数值有 24 对，逻辑有 2 对。

两类记录题 schema 与 consensus 各有 24 个源，各 96 次回答全对。独立按 JSON 键集合、三项状态一致性重新求解，48 个金标全部一致，其中 22 个选第一标签，26 个选第二标签。这里连一对可供筛选的真错组合都没有。预先登记的分类将 gallery 归入数值，未因它涉及跨记录运算而事后改类。记录类在 576 个构造视图中仍有 96 个，但这一项要求的是模型自己在同一题上产生的正负对。

## 证据与执行边界

[机器汇总](FIT_SUMMARY.json) · [采样协议](fit/v3/cache-protocol.json) · [分源复核](fit/v3/run/supply-audit.json) · [独立重放](fit/v3/run/independent-near.json) · [交接核验](fit/v3/run/segments/01/lease-final.json)

采样前重新计算了题面、对应变体及 1,152 个种子，与旧封存输入一致。独立读取 144 个批次、{z['bytes']:,} 字节 BF16 logits，依种子按逆累积分布重新取样，全部 3,572 个词元一致。另对 288 个源重新遍历答案组合，独立核对 81 个可行组合和最终三类计数。未补抽，未调用外部模型，未读 HH375、TSR 或正式评测题。首步 2,112 条输入只在 CPU 上完成布局，未生成。新程序 1,152 个 C 提取目标和 1,152 个 Verdict 目标也只做了 CPU 构造与检查。

训练侧 CPU 验证还覆盖 6,272 条比较布局，最大含生成余量 3,155 个词元。小模型双路梯度求和与整体目标对照最大误差 1.49×10⁻⁸，初始三项 KL 均为 0。它们不替代正式模型的动态检查。

## 资源与偏差

北京时间 {r['trigger'][11:23]} 触发。Wave 2 eval/2 完整退出、{r['n_tracked']} 个 PID 均已退、成功回执、双卡空闲与后继未选卡均经两次核验。两进程在 {workers[0]['entry_s']*1e3:.2f} 和 {workers[1]['entry_s']*1e3:.2f} 毫秒进入预留代码，28 GiB 张量分配完成分别用 {workers[0]['allocated_s']:.4f} 和 {workers[1]['allocated_s']:.4f} 秒。GPU 0 完成时间超出 1 秒目标 {(workers[0]['allocated_s']-1)*1000:.1f} 毫秒。未观察到外来进程冲突。采样用时 {actual:.2f} 秒，双卡合计 {record['directions_s']:.2f} 次回答/秒。

两进程于 {r['returned'][11:23]} 退出，退出指令相差 {r['release_skew_us']:.2f} 微秒，物理释放时差未测。此段 {r['wall_s']:.3f} 秒，计 {costs['Fit_part1']:.5f} A800 卡时。含 D2 合计 {costs['total_gpu_h']:.5f} 卡时。归还时可用主存 {r['ram_at_exit']:.2f} GiB。上游 {r['seconds_to_selection']:.2f} 秒后已选中双卡，于 {r['resumed'][11:23]} 观察到两卡开算，祖先链为 Wave 3 train/0 的 pair.py、当前 wave.py 和常驻主控 1603632。进程交接已确认，预留时间偏差单独保留。

## 后续边界

原协议下不允许把构造题计作同源近邻、重复采样或更改分组。若另行批准，建议只在训练侧先验证难度更高且仍能独立验真的记录题是否产生合格正负对，其他两类沿用已封存结果。当前没有运行该补充实验。原四面板门不动。
"""
    put(V3/'SUPPLY_REPORT.md',text,True);put(F.parent/'FIT_REPORT.md',text,True)
    print(compact(dict(status=r['outcome'],skew=r['release_skew_us'],cost=costs,count=counts)))
if __name__=='__main__':main()
