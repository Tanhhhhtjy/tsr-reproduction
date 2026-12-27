"""Attach the reviewed text-level failure modes and measured resources to the pilot's final receipt."""
import json
from collections import Counter,defaultdict
from io_util import P,read,hash_file,put
def lines(path):return [json.loads(s) for s in path.read_text().splitlines()]
def main():
    d=P/'pilot';b=d/'blind'
    decision=read(d/'decision.json'); summary=read(P/'summary.json')
    assert decision['route']==summary['route']=='STOP_D0_ZERO_FIT'
    mapping=read(b/'private/mappings.json')
    by_key=defaultdict(dict)
    for side in 'ab':
        for row in lines(b/side/'votes.jsonl'):
            by_key[mapping[side+':'+row['blind_id']]['key']][side]=row
    arbitration={}
    if decision['review']['adjudicated']:
        amap=read(b/'private/arb-map.json')
        for row in lines(b/'adjudication/votes.jsonl'):
            arbitration[amap[row['blind_id']]]=row
    sel=read(d/'selection.json')['selected']; final=[]; groups=Counter();style=Counter()
    for key,pair in sorted(by_key.items()):
        a,z=pair['a'],pair['b']
        same=(a['verdict'],a['category'])==(z['verdict'],z['category'])
        used=a if same else arbitration[key]
        assert (not same)==(key in arbitration)
        final.append(dict(key=key,trace_sha=sel[key]['prefix_ref'],family=sel[key]['family'],style=sel[key]['style'],true_candidate=sel[key]['positive'],a=a['verdict'],b=z['verdict'],a_id=a['blind_id'],b_id=z['blind_id'],arb_id=None if same else used['blind_id'],final_verdict=used['verdict'],final_category=used['category'],verified_span=used['span'],reason=used['reason']))
        if used['verdict']=='CRITICAL':
            groups[used['category']]+=1;style[sel[key]['style']]+=1
    assert sum(groups.values())==decision['review']['critical']
    put(b/'final-join.json',dict(rows=final,critical_categories=dict(groups),critical_styles=dict(style),adjudicated=len(arbitration),vote_hashes=decision['review']['vote_hashes']))
    stats=read(d/'sampling-statistics.json')
    fs=stats['coverage_by_family'];rs=read(d/'rejected16-audit.json');budget=summary['updated_forecast']
    session=read(b/'review-receipts.json')
    assert len(session['reviews'])==2+bool(arbitration) and all(x['archive']['archived'] for x in session['reviews'])
    for x in session['reviews']:
        assert x['packet_sha']==hash_file(b/x['role']/'packet.jsonl') and x['votes_sha']==hash_file(b/x['role']/'votes.jsonl')
    c=decision['review']
    summary.update(confirmed_critical_categories=dict(groups),confirmed_critical_styles=dict(style),reviewer_full_agreement=c['full_agreement'],reviewer_binary_agreement=c['binary_agreement'],closed_review_sessions=len(session['reviews']),protected_panels_scored=False,closed_exam_item_displayed=False,
        raw_statistics=dict(stops=stats['stop_reasons'],score_rows=stats['stored_score_rows'],raw_bytes=stats['raw_receipts_and_scores_bytes'],peak_reserved_bytes=max(r['peak_reserved_bytes'] for r in stats['gpu_by_uuid'].values()),peak_allocated_bytes=max(r['peak_allocated_bytes'] for r in stats['gpu_by_uuid'].values())),
        descriptive_fixed_reject_spot_audit=rs['counts'],confirmed_critical_join_sha=hash_file(b/'final-join.json'),reviewer_lifecycle_sha=hash_file(b/'review-receipts.json'))
    put(P/'summary.json',summary)
    translations={'wrong_final':'核对判反最终结果','wrong_candidate_read':'读错候选的实际主张','fabricated_or_wrong_reasoning':'编造条件或关键推理错误'}
    counts='、'.join(translations[k]+' '+str(n)+' 条' for k,n in sorted(groups.items()))
    extra=f"""
## 盲核判据与校验

每种文体都抽了 4 条真候选、4 条假候选，两个独立会话分别审读同样的 32 条。两位审者在是否有关键错误上同判 {c['binary_agreement']}/32，连同错误类别完全一致 {c['full_agreement']}/32。匿名裁定 {c['adjudicated']} 条后，最终确认 {c['critical']}/32 条关键误收，其中{counts}。冻结协议要求 0 条。每条保留原始核对的引用片段、裁定依据和原始回执哈希。这 32 条按文体和极性分层抽取，仅决定预检能否开训。[逐条盲判](pilot/blind/final-join.json) · [遮盲与覆盖核验](pilot/blind/balance-verification.json) · [临时会话归档回执](pilot/blind/review-receipts.json)

固定哈希抽取的 16 条拒收记录中，5 条实际正确给出了验真的依据和结论，7 条正文存在实质错误，1 条缺少明确真值，1 条正文正确但采样分数越出合同，另 2 条结论正确但对候选的归因不够可靠。保留原筛选结果；这项工程抽看只能定位个案。[拒收原文及判读](pilot/rejected16-audit.json)

## 用量与本配置的出口

共生成 {budget['generated']:,} 个词元，全部 2,304 条以原生 EOS 结束，均有首个 Score 位的完整词表行。含加载在内为 {budget['generated_tokens_per_leased_second']:.2f} 词元/卡秒。余下 16,128 抽按同吞吐预计 {budget['remaining_16128_draws_at_pilot_mean_B1_hours']:.1f} 卡时。假设预检通过且后续均逐条执行，全程原本预计 {budget['whole_success_path_B1_gpu_hours_projection'][0]:.1f}–{budget['whole_success_path_B1_gpu_hours_projection'][1]:.1f} 卡时。现有停止条件已经触发，实际剩余为 0 卡时。

若另行立项，可优先用已归档的训练侧文本检验筛选器能否区分候选实际主张与核对文字虚构的主张；应另设独立样本检验修订效果。本配置维持冻结，开放人票、闭式和自产池的末步效用仍未测量。[分族、文体及单卡统计](pilot/sampling-statistics.json) · [独立终局核验](pilot/terminal-verification.json)
"""
    report=P/'REPORT.md';original=report.read_text().split('\n## 盲核判据与校验',1)[0]
    report.write_text(original.rstrip()+'\n'+extra)
if __name__=='__main__':main()
