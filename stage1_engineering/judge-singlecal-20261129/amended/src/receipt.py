"""Write the user-facing receipt from read-only stage evidence."""
import sys,time,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
def emit():
    s=load(OUT/'summary.json');v=s['audit'];res=load(OUT/'resource-ledger.json')
    assert s['binding']==binding() and v['retained']+v['excluded']==v['rows']==5108
    root=OUT/'formal';final=s['outcome'] in ('SCIENTIFIC_STOP','GATED_SEQUENCE_COMPLETE')
    mask=load(OUT/'preflight/cpu-mask.json')
    evidence=['audit/flagged.json','audit/adjudications.json','audit/exclusions.json','audit/independent-exclusions.json',
              'audit/screen-receipt.json','audit/masked-schedule.json','audit/verification.json','preflight/B0-reuse.json',
              'preflight/cpu-mask.json','logs/cpu-commands.json','preflight/code-lock.json','logs/recovery-code-hashes.json',
              'preflight/masked-smoke.json','preflight/step1-reference-comparison.json','preflight/resume-parity.json','logs/occupancy-recovery.json',
              'preflight/interrupted-checkpoint-integrity.json','formal/initialization.json']
    for p in ('fit','independent-fit','stage1','independent-stage1','stage2','retention','tsr','seal'):
        if (root/(p+'.json')).is_file():evidence.append('formal/'+p+'.json')
    pins={n:sha(OUT/n) for n in evidence if (OUT/n).is_file()}
    for p in sorted((OUT/'src').glob('*.py')):pins[str(p.relative_to(OUT))]=sha(p)
    put('final-evidence-index.json' if final else 'progress-evidence-index.json',dict(as_of=time.time(),final=final,files=pins,
        raw_fit_blocks='formal/steps',checkpoints='formal/checkpoints',gate_readouts='formal/stage1',leases='leases'))
    receipt=dict(task='A-SingleCal-amended',outcome=s['outcome'],as_of=s['updated'],is_final=final,formal_fits=s['formal_fits'],
            formal_steps_with_receipt=s['completed_formal_steps'],last_durable_step=s['latest_durable_step'],gpu_hours=res['total_group_gpu_hours'],
            cost_usd=0,sha256_exclusions=v['identical_file_sha256'],summary='summary.json',report='REPORT.md',
            summary_sha256=sha(OUT/'summary.json'),resource_ledger='resource-ledger.json',external_api_calls=0)
    if final:
        parts=['# A-SingleCal 修正执行结果','',f"**{s['action']}。** 正式拟合 {s['formal_fits']} 次，末步 {s['completed_formal_steps']}/1277。累计 {receipt['gpu_hours']:.4f}/12 A800 卡时，外部 API 0 次，费用 $0。",'',
            f"筛查 5,108 对，逐项裁定 {v['all_flags_adjudicated']:,} 对。独立从冻结原始数据重建得到相同的 {v['excluded']} 项排除。保留 {v['retained']:,} 对，{v['retained_candidate_forwards']:,} 次候选前向。第 69、552、1264 块使用原位 mask，分母 4 和各块回放保持原值。清单 SHA-256 为 `{v['identical_file_sha256']}`。[排除清单](audit/exclusions.json) · [独立重建](audit/verification.json)",'']
        if s['stage1']:
            g=s['stage1'];a=g['actual'];m=g['controls'];gain=g['paired_gain'];before=g['B0']['public']
            parts+=['## 机械与公开开发门','',
                '| 指标 | 实测 | 冻结要求 |','|---|---:|---:|',
                f"| 机械双序全对 | {m['ok']}/{m['n']} | 4/4 |",
                f"| 公开正确 | {a['ok']}/{a['n']}，B0 为 {before['correct']}/290 | 配对增益区间下界 > 0 |",
                f"| 配对准确率增益 | {gain['point']:+.4f} [{gain['lo']:+.4f}, {gain['hi']:+.4f}] | 下界 > 0 |",
                f"| 换序一致 | {a['agree']}/290 | ≥232/290 |",
                f"| 短胜、近等长、长胜正确 | {a['short']['ok']}/118，{a['near']['ok']}/74，{a['long']['ok']}/172 | ≥65、49、146 |",
                f"| 五档质量最低、均值 | {a['minZ']:.8g}，{a['meanZ']:.8g} | ≥0.5、≥0.9 |",
                '',f"未通过项为 {', '.join(label for code,label in [('mechanical','机械全对'),('long','长胜正确数'),('minZ','最低五档概率质量'),('near','近等长正确数'),('short','短胜正确数'),('meanZ','平均五档质量'),('gain','准确率增益'),('swap_agreement','换序一致数')] if code in g['failed']) or '无'}。机械错误题号（从 1 起算）为 {s['failure_locations']['mechanical_failed_one_based']}。{s['failure_locations']['public_directions']} 个公开候选中有 {s['failure_locations']['public_directions_below_Z_threshold']} 个 Z 低于 0.5，最低值来自原始行 {s['failure_locations']['minimum_Z']['source_row']} 的 {s['failure_locations']['minimum_Z']['candidate_field']}。[逐项判定](formal/stage1.json) · [独立复算](formal/independent-stage1.json)",'']
        for lbl,k in [('独立 HH400','stage2'),('生成保持','retention'),('TSR 24+8','TSR')]:
            value=s[k]
            parts.append(f"- {lbl}"+('已测量，'+('通过。' if value['passed'] else '未通过。') if value else '未执行。'))
        parts+=['','同一次拟合曾因第三方进程进入同一 UUID 释放卡。恢复点与部分步回执均已归档。首步与历史工程对照的正向分数和损失相同，独立运行的反向更新存在数值差异。恢复后的首个重算块全词表 logits 与中断前完全一致，随后三个未提交块的期望分最大差为 0.1244。上报的 10,210 次前向为最终训练轨迹。中断段另归档 4 个已完成块的 32 次候选前向。该比较未用于选参或选 checkpoint。[中断回执](logs/occupancy-recovery.json) · [首步数值比较](preflight/step1-reference-comparison.json) · [恢复后的数值比较](preflight/resume-parity.json)',
                '','[完整资源与命令](resource-ledger.json) · [机器汇总](summary.json) · [证据哈希](final-evidence-index.json)']
        (OUT/'REPORT.md').write_text('\n'.join(parts)+'\n')
    receipt['report_sha256']=sha(OUT/'REPORT.md')
    put('receipt.json' if final else 'pending-receipt.json',receipt)
if __name__=='__main__':emit()

