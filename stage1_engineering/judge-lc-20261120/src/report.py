from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from pool import W,read,sha,put
from metrics import ARMS

LABELS={'default':'Default','random':'Random-LC-Exp','near':'Near-Default-Len'}


def estimated(metric,precision=3):
    if not metric['n']:return 'n/a（0 题）'
    digits='+'+'.'+str(precision)+'f'
    lo,hi=metric['ci95']
    return f"{format(metric['mean'],digits)} [{format(lo,digits)}, {format(hi,digits)}]"


def main():
    j=read(W/'results.json');r1=j['R1'];r2=j['R2'];h=read(W/'holdout.json');tab=j['metrics'];b=j['billed'];z=j['dev_precheck']
    hist=r1['pool_histogram'];non=h['nondegenerate'];n=len(h['holdout']);dev=read(W/'step0.json')
    lines=['# J1-LC 限长判官离线实验','',f"**R2 {r2['status']}。** 全部统计基于同协议重建 M1，在新的 {n} 道冻结题上比较。外部净胜率范围为 −1 至 +1，等长条件为相对对手长度差不超过 20%。区间为按题配对 bootstrap 95% 区间（1,000 次，seed 20261120）。",'',
        '|J1-LC 的对手|净胜率 [95% CI]|平均长度差，字符 [95% CI]|等长净胜率 [95% CI]|等长题数|分项判定|','|---|---:|---:|---:|---:|---|']
    for a in ARMS:
        eq=tab['eq_'+a]
        lines.append(f"|{LABELS[a]}|{estimated(tab['w_'+a])}|{estimated(tab['dl_'+a],1)}|{estimated(eq)}|{eq['n']}|{r2['by_arm'][a]['status']}|")
    lines+=['','## 三组条件和归因','']
    for a in ARMS:
        flags=r2['by_arm'][a]['criteria'];metrics=tab['w_'+a];lo,hi=metrics['ci95']
        if a=='near':
            text=f"配对净胜率区间下界 {lo:+.3f}，{'达到' if flags['positive_lower_ci'] else '未达到'}严格大于零的要求。"
        else:
            text=(f"净胜率 {metrics['mean']:+.3f}（门槛 +0.080），区间下界 {lo:+.3f}（须大于零）。"
                  f"平均长度差 {tab['dl_'+a]['mean']:+.1f} 字符，{'在容忍带内' if flags['length_within_100'] else '超出 ±100 容忍带'}。"
                  f"等长子集{'点估计为正' if flags['equal_length_positive'] else '为空' if not flags['equal_length_nonempty'] else '点估计未保持正向'}。")
        lines.append(f"- **{LABELS[a]}**。{text}")
    if r2['by_arm']['near']['criteria']['positive_lower_ci']:
        lines+=['','同一限长池内，J1-LC 对纯长度 Near 的配对比较支持判官具有超越该启发式的排序贡献。能否晋级还须同时满足对 Default 与随机对照的全部条件。']
    else:
        lines+=['','相对纯长度 Near 的独立贡献尚未得到确认。在限长条件下观察到的改善可与长度筛选共同解释，无法由这些读数分配给判官。']
    lines+=['四臂共享同一限长池。截断相对未截断池的单独因果效应在这 300 题上没有配对估计。跨阶段数值来自不同题集，只作背景。']
    if r2['advance']:
        lines+=['本次结果满足另行讨论判官侧端到端验证的预注册条件。']
    else:
        lines+=['本轮在离线阶段收口。后续由主控与 PI 结合具体卡点复议，预注册没有指定自动切换 J2。']
    lines+=['','## 抽样、退化与 R1','',f"第 0 步在第一阶段旧 300 题中测得单候选 {dev['singleton']}/300，J1-LC 与 Near 同槽位 {dev['agreement']}/300。去除 {len(h['excluded'])} 个开发及同文本关联行后，抽样框 {len(h['frame']):,} 行，其中 {dev['remaining_nondegenerate']:,} 行限长后至少有两条。按原合法池至少两条的完整抽样框抽取新题。本次冻结保留了 {n-non} 道单候选题。D2 仍为 3,903/5,000 对（78.06%）。",
        f"正式限长槽位共 {r1['n_slots']:,}，平均每题 {r1['mean_pool']:.2f}。按槽位先排除 Default 后再选 Near。J1-LC 与 Near 全体一致率 {r1['j1_near_agreement']:.2%}，在 {non} 道非退化题中为 {r1['nondeg_agreement']:.2%}。",'',
        '|限长槽位数|'+'|'.join(str(i) for i in range(1,15))+'|','|---|'+'|'.join(['---:']*14)+'|',
        '|新题数|'+'|'.join(str(hist.get(str(i),0)) for i in range(1,15))+'|','',
        f"**R1 {r1['status']}。** 两道旧开发题的 {sum(r['n'] for r in z['rows'])} 个限长候选均重复前向逐项一致，最低 Z 为 {z['min_Z']:.10f}。新题中五档数字概率总质量 Z 均值 {r1['Z_mean']:.9f}，最低 {r1['Z_min']:.9f}，Z≤0.5 有 {r1['Z_below_half']} 个。满分锁死率 {r1['locked5']:.2%}，平均熵 {r1['mean_entropy']:.4f} nats，最高期望分完全并列率 {r1['tied_max']:.2%}。",'',
        '|实验臂|替换 Default 比例|来自 Mf1 比例|平均长度（字符）|','|---|---:|---:|---:|']
    for a in ('default','random','near','j1'):
        d=r1['by_arm'][a];lines.append(f"|{LABELS.get(a,'J1-LC')}|{d['replaced']:.2%}|{d['mf1']:.2%}|{d['mean_characters']:.1f}|")
    lines+=['','Random-LC-Exp 的替换率、来源和长度按题内各槽位的均匀期望汇总。主口径的随机等长比较排除选中槽位。若同时排除其他槽位的同文本回答，其等长净胜率为 '+estimated(tab['eq_random_distinct_text'])+f"（{tab['eq_random_distinct_text']['n']} 题）。",'',
        '|按 J1-LC 的选择分层|题数|对 Default|对 Random-LC-Exp|对 Near|','|---|---:|---:|---:|---:|']
    for group,name in [('M1','选中 M1'),('Mf1','选中 Mf1'),('within_20pct_of_default','与 Default 长度差 ≤20%'),('shorter_by_over_20pct','比 Default 短逾 20%'),('singleton','单候选'),('nondegenerate','至少两候选')]:
        g=r1['strata'][group]
        lines.append(f"|{name}|{g['n']}|"+'|'.join(f"{g['net'][a]:+.3f}" if g['n'] else 'n/a' for a in ARMS)+'|')
    u=r1['external_undecided_unique_pairs'];v=r1['external_undecided_measured_slots']
    lines+=['',f"外评未决按 |P−0.5|<0.05 定义。在有真实双向回执的独立比较中为 {u['count']}/{u['n']}（{u['rate']:.2%}），按有实评的候选槽位计为 {v['count']}/{v['n']}（{v['rate']:.2%}）。同文本直接计零的比较不进入该分母。",'',
        '## 运行记录','',f"运行来源 `{j['run_id']}`。正式 holdout SHA-256 为 `{j['holdout_pin']}`。评分使用冻结的 M1、同一 rubric 及原 J1 单步前向，外评只调用 `{j['judge']}`。",
        f"外评从 {j['start']} 至 {j['end']}，含中断核对共 {j['external_seconds']/60:.2f} 分钟，运行进程累计 {j['external_active_seconds']/60:.2f} 分钟。去重及缓存前预计 ${j['estimated_before_cache_usd']:.4f}，批准 ${j['budget_usd']}。{b['receipts']:,} 个计费回执均有唯一 request-id，其中 {b['valid_scored_receipts']:,} 个提供有效分数。实际输入 {b['prompt_tokens']:,} token（其中已缓存 {b['cached_tokens']:,}），输出 {b['completion_tokens']:,} token，按 usage 折算 ${b['usage_usd']:.5f}，未知费用 ${b['unknown_usd']:.2f}。",
        f"另有 {b['paid_empty_stops']} 个 HTTP 200 回执为零输出、空正文且无 logprobs，合计 ${b['paid_empty_usd']:.7f}，已包含在上述费用内。保留全部原始回复，只重复缺失方向的原请求，评分、样本和门槛沿用揭盲前锁定版本。",
        '从原始正反向响应重新提取 m/M 概率，重建每个槽位的净胜率，与逐题缓存核对后重算全部点估计、bootstrap 和 R2。计费逐回执复核。原始请求与响应在 requests/，串联索引在 annotations.sqlite。完整精度与全部抽样输出见 [结果 JSON](results.json)、[Bootstrap](bootstrap.json)、[回执复核](cache-integrity.json) 和 [第 0 步](STEP0.md)。']
    (W/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    files=['STEP0.md','step0.json','holdout.json','holdout-pin.json','dev-precheck.json','budget.json','results.json','RESULTS.md','bootstrap.json','cache-integrity.json',
           'annotations.sqlite','pre-label-lock.json','j1/provenance.json','dev/provenance.json','src/verify_results.py','src/report.py',
           'src/resume_transport.py','transport-recovery.json']
    files.extend(str(p.relative_to(W)) for p in sorted((W/'logs').rglob('*')) if p.is_file() and p.name!='delivery.log')
    put(W/'evidence-index.json',dict(run_id=h['run_id'],holdout_pin=j['holdout_pin'],
        evidence_sha256={name:sha(W/name) for name in files},j1_readout_index='pre-label-lock.json',
        request_index='annotations.sqlite',request_response_manifest=b['manifest_sha256'],
        raw_cache='requests/<first two key characters>/<request payload hash>/',verified_qa2_rows=n,scientific_R2=r2['status']))


if __name__=='__main__':main()
