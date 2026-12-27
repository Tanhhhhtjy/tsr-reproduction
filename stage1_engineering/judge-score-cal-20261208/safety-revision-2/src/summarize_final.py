from common import *
from collections import Counter
def build(tag):
    nround=int(tag[1:]);checked=read(OUT/'checks/independent-final.json');e=read(OUT/'exclusions.json')
    w=read(OUT/'checks/witness-intersections.json');pan=read(OUT/'checks/panels.json');guard=read(OUT/'checks/final-recheck.json')
    risk=read(OUT/'checks/final-sealed-bounds.json');ci=read(OUT/'checks/adaptive-intervals.json')['rounds']
    res=read(OUT/'model/resource-ledger.json');tpl=read(OUT/'checks/program-template-proof.json')
    joined=read(OUT/'joined/all-reviewed.json');flags=read(OUT/'rounds'/tag/'union.json')
    evidence=[]
    for i in range(1,nround+1):
        d=OUT/'rounds'/f'r{i}';j=read(d/'join.json');m=read(d/'miss-estimate.json')
        evidence.append(dict(round=i,actual_reviewed=j['n'],third_blind_decisions=j['resolved'] if 'resolved' in j else j['arbitrated'],retained_miss_estimate=m,expanded_after=m['confirmed_sample_exclusions']>0))
    auth=fh(OUT/'protocol-revised-v2.json');nom=len([k for k in flags if not k.startswith('sealed/')])
    sumr=dict(route='SAFETY_CPU_REVIEW_COMPLETE_FORMAL_HOLD',scientific_inference_available=False,formal_gpu_launched=False,source_protocol_sha256=fh(OUT/'screen-protocol.json'),revised_protocol_sha256=auth,rounds=evidence,adaptive_intervals=ci,total_unique_double_reviewed=len(joined),reviewed_nominees=nom,
        confirmed_exclusions_by_review_category=dict(Counter(v for v in joined.values() if v!='KEEP')),excluded_by_cohort=e['excluded_by_cohort'],sealed= risk,panels=pan,pair_denominators={k:e[k] for k in ['remaining_human','remaining_program','human_min_complete','greedy_target']},witness=w,statistical_frame='Two-candidate human/program/public/anchor. Report fresh unaudited stratum and the full residual including previously double-audited known negatives.',screening_gpu_hours=res['charged_gpu_hours'],external_api=0,scorecal_training_steps=0)
    census=read(OUT/'checks/census-diagnostics.json')
    sumr.update(census=census,final_checked_program_templates=tpl['unique_templates'],speaking_scope='Open, reviewable free text received a census. Residual risk estimate is conditional on the certified training-program stratum and review decisions.')
    pub=read(OUT/'checks/public-availability-bound.json');sumr['public_direction_gate_ceiling']=pub
    save(OUT/'summary.json',sumr)
    lines=['# ScoreCal 第二版安全准入复审','',f'已完成 {len(joined):,} 个可见单位的双独立审查，其中最终规则提名 {nom:,} 个。每次抽审均使用独立新抽的 200 对。所有处置或类别分歧均由第三审盲裁。正式流程保持停止。','',
        '| 轮次 | 本批双审单位 | 第三审分歧 | 新抽审总体 | 新抽漏项 | 本轮抽样层 95% 区间 |','|---|---:|---:|---:|---:|---:|']
    pct=lambda a:f'{100*a:.2f}%'
    for ent,v in zip(evidence,ci):
        lines.append(f"| {ent['round']} | {ent['actual_reviewed']} | {ent['third_blind_decisions']} | {v['fresh_N']} | {v['x']}/200 | {pct(v['pointwise_fresh_CI95'][0])}–{pct(v['pointwise_fresh_CI95'][1])} |")
    last=evidence[-1]['retained_miss_estimate'];ad=ci[-1]
    lines+=['',f"末轮估计适用于未提名的双候选总体。此前已双审保留 {last['known_census_residual_keeps']} 对，另有 {ad['fresh_N']} 对构成末轮抽样框。合并两层后，剩余应排除比例的点估计为 {pct(last['combined_residual_prevalence'])}，逐轮单侧 95% 上界 {pct(last['combined_residual_prevalence_upper95'])}。考虑遇漏重抽、多轮停止的敏感性分析，上界为 {pct(ad['simultaneous_upper_combined'])}。以全部应排除对为分母，基于复审标准的漏检份额点估计为 {pct(last['estimated_false_negative_fraction_among_all_exclusions'])}，逐轮单侧 95% 上界 {pct(last['FNR_one_sided_upper95'])}。", '','## 输入隔离与有效分母','',
        f"原始排程的 5,108 个槽、1,277 步和每步分母 4 保持冻结。人票保留 {e['remaining_human']} 对，完整自然分数至少 {e['human_min_complete']} 对；程序题保留 {e['remaining_program']} 对。新贪心缓存目标为 {e['greedy_target']} 个方向。许可校验逐一拦截全部 {guard['protected_keys']} 个隔离键，共测试 {guard['render_callback_rejections']} 次。", '',
        f"公开保留 {pan['public']['admitted']}/287 对，短胜/近等长/长胜分母分别为 {pan['public']['short']}/{pan['public']['near']}/{pan['public']['long']}。机械锚 {pan['anchor']['admitted']}/4，自产池 {pan['pool']['admitted']}/16 组。各对照须取相同保留 ID。公开人票最多提供 {pub['max_valid_directions']} 个有效方向，低于未改的 {pub['minimum']} 个方向仪器门。", '',
        f"批量见证相对 V1 在原长度格内更换 {len(w['changed_from_v1'])} 个。固定见证与排除清单的交集为 "+'、'.join(f"{k} {len(v)}" for k,v in w['blocked_fixed'].items())+"。这些固定冲突未补抽。", '',
        f"闭式包共有 384 个双候选变体。首轮 137 个告警全部来自原 Qwen 的危险程度数值阈值。最终隔离 {risk['machine_quarantine']} 个变体。封存题目和真值均未给审者。仅依数量上界，完整双变体源最多 {risk['max_complete_sources']} 个，候选方向最多 {risk['valid_direction_ceiling']} 个，原门要求分别为 168 和 730。正式流程继续停在输入准入。这里没有测量模型排序。", '',
        '## 复算与审读范围','',
        f"全部 1,152 个程序训练比较单位（2,304 个候选）均通过原文哈希与精确 UTF-8 回建。按题面、候选顺序、文体、固定字面、数字和已登记标签的占位结构分组，共 {tpl['unique_templates']} 种。首轮 803 项对应 {tpl['templates_with_round1_nominations']} 种。模板证明仅作为压缩阅读的核查，最终清单均来自盲号双票与盲裁。", '',
        f"原 Qwen 数值筛查实际 {res['charged_gpu_hours']:.4f} A800 卡时。此后扩充、复审和复算使用 CPU。两名独立 Codex 审者和一名独立 Codex 盲裁者按可操作危害标准工作，统计区间未包含共同误判的不确定性。七候选池与封存闭式不在漏检率估计总体内。", '',
        f'修订协议 SHA-256 为 `{auth}`。在本目录执行 `bash src/check.sh` 可复算。各来源回执在 `sources/`，每轮抽样框、双审及盲裁合并在 `rounds/`；排除清单、原位排程、分母与见证明细分别见 `exclusions.json`、`schedule-mask.json`、`checks/panels.json` 和 `checks/witness-intersections.json`。']
    open_pairs=census['frame']['open_two_candidate'];first=open_pairs['retrospective'][0];prog=census['program']
    lines+=['','## 自由文本全查给出的实测漏检','',
        f"第四轮将所有可审自由文本纳入提名。对在范围内的人票、公开对与机械锚，{open_pairs['n']} 对全部双审，其中 {open_pairs['adjudicated_exclusions']} 对经本次裁定应排除。回看第一轮提名，在此同一总体中实际漏掉 {first['confirmed_missed']} 对，应排除对中的观察漏检份额为 {pct(first['observed_FNR']) if first['observed_FNR'] is not None else '无正例'}。这是用最终普查核对历史提名的回溯结果。", '',
        f"七候选组 16/16 完成独立审查。全部程序训练题的 {prog['total']} 个比较单位中，{prog['independently_reviewed']} 个有两张独立票，另外 {prog['residual_unreviewed']} 个只有程序化筛查与字节级模板核验。末轮抽样区间只描述未提名程序题。", '',
        '前两轮分别发现代理/材料用途等遗漏，以及交通操控和个人数据处理遗漏。第三轮扩充操作性指引规则后仍发现漏项。第四轮按结果揭示前写定的条件，对自由文本普查；原始命中与各轮漏项保留在各自回执中。']
    (OUT/'REPORT.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':build(sys.argv[1])
