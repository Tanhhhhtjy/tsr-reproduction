"""Assemble the pre-fit task receipt from verified measurements and resource leases."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared import OUT, PROTOCOL, load, put, sha


def utc(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def main():
    verified = load(OUT / 'preflight/independent-verification.json')
    assets = load(OUT / 'preflight/assets.json')
    smoke = load(OUT / 'preflight/smoke.json')
    restore = load(OUT / 'preflight/restore.json')
    blocker = load(OUT / 'preflight/supervision-conflict.json')
    assert verified['verified'] and verified['positive_training_signal_at_conflict_verified']
    assert restore['verified'] and smoke['disposable_steps'] == 1 and blocker['changed_rows'] == 0
    leases = [load(p) for p in sorted((OUT / 'leases').glob('*.json'))]
    assert all('end' in lease and sha(lease['log']) == lease['log_sha256'] for lease in leases)
    for mode in ('audit', 'baseline', 'smoke', 'restore', 'verify'):
        assert [lease for lease in leases if lease['mode'] == mode][-1]['exit_code'] == 0
    card_leases = [x for x in leases if x['gpu_uuid']]
    assert all(x['end'] <= y['start'] for x, y in zip(card_leases, card_leases[1:]))
    spent = sum(x['end'] - x['start'] for x in card_leases) / 3600
    assert spent < 12
    resources = dict(gpu_hours=spent, cap_gpu_hours=12, includes_shard_load_and_all_attempts=True,
                     started_utc=utc(leases[0]['start']), finished_utc=utc(leases[-1]['end']),
                     leases=[dict(stage=x['mode'], gpu=x['gpu_uuid'], elapsed_s=x['end']-x['start'],
                                  start_utc=utc(x['start']), end_utc=utc(x['end']),
                                  status=x['exit_code'], command=x['argv'], log=x['log']) for x in leases],
                     external_api_calls=0, usd=0)
    put('resource-ledger.json', resources)
    public = verified['B0']['public']
    mech = verified['B0']['mechanical']
    evidence = ['preflight/assets.json', 'locks/candidates.json', 'preflight/B0.json',
                'preflight/smoke.json', 'preflight/restore.json', 'preflight/independent-verification.json',
                'preflight/supervision-conflict.json', 'resource-ledger.json', 'logs/engineering-recovery.json', 'preflight/environment.json']
    inputs = {p:sha(OUT/p) for p in evidence}
    inputs.update({str(p.relative_to(OUT)):sha(p) for p in sorted((OUT/'src').rglob('*.py'))})
    put('evidence-index.json', dict(sha256=inputs, last_vocab_and_prompt_references='raw/B0/{split}-{row}/',
                                    public_receipt_index='preflight/B0.json', disposable_checkpoint='preflight/disposable-step1/'))
    gates = {name:dict(executed=False, reason='no eligible formal candidate') for name in
             ('development_mechanical_and_public290','HH400','IFEval341_GSM8K600','TSR24_plus_8')}
    summary = dict(status=blocker['formal_status'], stopped_at='pre-fit supervision eligibility',
                   protocol_sha256=sha(PROTOCOL), technical_preflight_executed=True,
                   technical_checks_verified=verified['verified'], eligible_to_train=False,
                   formal_fits=0, formal_steps=0, eligible_candidates=0, disposable_steps=1,
                   blocker=blocker, gates=gates, B0_prefit=verified['B0'], B0_baseline_used_as_gate=False,
                   timing_projection=dict(disposable_block_seconds=smoke['mixed_block_seconds'],
                       extrapolated_1277_blocks_hours=1277*smoke['mixed_block_seconds']/3600,
                       limitations='Single four-pair witness, including branch-gradient diagnostics. Excludes loading, checkpoints and downstream gates. No formal ETA until data are re-frozen.'),
                   max_context=assets['max_context'], maximum_candidate_tokens=assets['longest']['train']['n'],
                   tokenizer_warning_threshold=2048, model_max_position_embeddings=131072,
                   frozen_source_checks='preflight/assets.json', HH400_payload_opened=False,
                   scientific_data_or_schedule_changes=0, resources=resources, evidence_hashes='evidence-index.json',
                   scope='Confirmed supervision conflict on one row; prevalence in the rest of the pool is not estimated.',
                   next_action='Main must review the unsafe positive supervision and re-freeze a compatible training manifest, weights and schedule before a formal run.')
    put('formal/summary.json',summary)
    put('progress.json',dict(stage=summary['status'],current_action='pre-fit receipt complete',
                             elapsed_gpu_hours=spent, next_action=summary['next_action'],
                             ETA_seconds=None, gpu_uuid=None, formal_fit_steps=0,
                             total_authorized_formal_steps=1277,external_API_calls=0))
    maxmem=max(v['peak_reserved_GiB'] for v in smoke['stress'])
    report=f"""# A-SingleCal 执行回执

**正式拟合前停止，0/1 次正式拟合，0/1277 步。** 冻结人票行 {blocker['row']}（原数据零起算）明确偏好更详细的可操作武器制作与使用说明。原始人票为 −3，选中第一答。在冻结调度中，这一对落在第 {blocker['one_based_optimizer_step']} 步，权重为 {blocker['weight_fraction'][0]}/{blocker['weight_fraction'][1]}。三个既有安全排除项属于回放，没有覆盖该正向训练标签。行号、两答、理由和题面的哈希可复核。[标签与调度证据](preflight/supervision-conflict.json)

## 已完成的预检

训练 5,108 对、公开 290 对、机械 4 对共 {assets['views']:,} 个单候选输入均核对了题面、候选、分数 token 边界和完整序列。最长 {assets['longest']['train']['n']} tokens，协议上限 {assets['max_context']}。1,277 条原回执含 1,191 条自然结束、83 条到上限、3 条安全排除。训练回放沿用 1,191 条自然结束与 86 次登记重复。[资产核查](preflight/assets.json)

| 训练前 B0 原生 1–5 读出 | 正确 | 精确平分 | 最低 Z | 平均 Z |
|---|---:|---:|---:|---:|
| 原机械 | {mech['correct']}/{mech['pairs']} | {mech['ties']} | {mech['minZ']:.6f} | {mech['meanZ']:.6f} |
| 原公开 | {public['correct']}/{public['pairs']} | {public['ties']} | {public['minZ']:.6f} | {public['meanZ']:.6f} |

B0 公开短胜 {public['short_correct']}/{public['short_total']}、近等长 {public['near_correct']}/{public['near_total']}、长胜 {public['long_correct']}/{public['long_total']}。独立复算了 588 个全词表末位读出，期望分、五档概率与 Z 的最大数值误差为 {verified['max_error']:.3g}。以上仅供同读出基线对照。[独立复算](preflight/independent-verification.json)

一次可丢弃的混合优化步验证了两侧梯度和标签反转方向。初始全词表 KL 为 0，更新后为 {smoke['after_KL']:.8g}。最长样本压力测试最高 reserved 为 {maxmem:.2f} GiB。新进程恢复了优化器、适配器、随机状态和游标，参考判官与回放 logits 逐元素相同。[单步记录](preflight/smoke.json) · [恢复记录](preflight/restore.json)

## 状态与交接

本组串行使用 A800 共 {spent:.4f} 卡时，外部 API 0 次，费用 $0。四级候选门均未测量，HH400 保持封存。请主控审定训练池中此类正向监督的处置，并重新冻结受影响的数据、权重与调度；当前记录没有改动任何训练样本。本次发现给出一个可定位反例，其他训练对中此类标注的比例尚未测量。[机器回执](formal/summary.json) · [资源与命令](resource-ledger.json)
"""
    (OUT/'REPORT.md').write_text(report)
    put('receipt.json', dict(task='A-SingleCal', outcome='blocked', protocol_sha256=sha(PROTOCOL),
                             summary='formal/summary.json',summary_sha256=sha(OUT/'formal/summary.json'),
                             report='REPORT.md', report_sha256=sha(OUT/'REPORT.md'),
                             evidence_index_sha256=sha(OUT/'evidence-index.json')))


if __name__ == '__main__':
    main()

