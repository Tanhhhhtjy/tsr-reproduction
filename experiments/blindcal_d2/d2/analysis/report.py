"""Render only sealed, cross-checked D2 tables. No access to weights or a GPU."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
def fraction(n,d):return f'{n}/{d}（{100*n/d:.1f}%）'if d else '无有效分母'
def mark(t):return '通过' if t else '**未过**'
def t(z):return z[11:] if z else '未确认'
def show():
    clear_devices();verify_pin()
    m=read(D/'summary.json')
    assert hashfile(D/'summary.json')==hashfile(D.parent/'D2_SUMMARY.json')
    assert m['verified'] and m['model_calls']==total_calls() and m['disposable_steps']==48 and m['formal_fit_steps']==0
    g=m['gate'];a=g['A'];b=g['B'];obj=g['overall']['control'];old=g['overall']['native']
    front=g['dual_front'];mix=g['mixed'];reg=g['regular']['control'];bad=g['overall']['wrong_reference']
    r=m['mechanism'];delta=r['front_paired_source_stat'];pr=m['clock'];price=pr['allocated_gpu_hours'];gr=m['gradient'];truth=r['reference']
    s1,s2=front['base'],front['post'];intr0,intr1=mix['base'],mix['post']
    d=r['front_ranked_views']
    v=m['repro'];train=m['training_admission']
    verification=read(D/'tables/tape-audit.json')
    rates=r['controls'];aligned=obj['aligned'];wins=obj['aligned_correct']
    q=2*aligned;ab=sum(z.get('aligned_wins_0',0)for key,z in rates.items()if key.startswith('extract/'))
    ba=sum(z.get('aligned_wins_1',0)for key,z in rates.items()if key.startswith('extract/'))
    assert ab+ba==obj['aligned_directions']
    nmin=math.ceil(19*aligned/20)
    traces=m['strict_filter'];tr=traces['total'];marks=traces['offline_only_one_trailing_delimiter_removed']
    verified_names='、'.join(f"{k} {n}"for k,n in m['effective_first_solve'].items())
    stages=pr['stages'];rkl=gr['initial_kl'];f=gr['stream_health'];p=pr['worker']
    passage=a['passed'] and b['passed']
    assert m['fit_scientific_eligibility']==passage
    conclusion=('两关均通过。只允许在确认还卡后另租完整作业交界，从零增量开始正式校准。'if passage else '停在 D2。未启动 384 步正式训练，四个正式面板均未测量。')
    parts=[f"""# BlindCheck-Cal D2 物理隔离微验证

**{m['route']}**。{conclusion} 这是训练侧验证。基础模型为 Qwen2.5-14B-Instruct，D2-B 只做一次 48 步临时更新，退出时丢弃全部增量权重和优化器。未触及 HH375 或 TSR，外部研究 API 0 次。

[机器汇总](D2_SUMMARY.json) · [冻结协议](d2/protocol.json) · [独立复算](d2/tables/verification.json) · [复核命令](D2_REPLAY.md) · [双卡账本](d2/lease-final.json)

## 逐项判定

| 检查 | 预设要求 | 实测 | 判定 |
|---|---|---|---|
| A1，给定正确参考且两答主张都读对后的消偏排序 | ≥95%，分母非空 | {fraction(wins,aligned)}，至少需 {nmin} | {mark(a['authority'])} |
| A2，简答与自然推导两个变体均排对 | ≥21/24 源 | {reg['both']}/24 | {mark(a['regular'])} |
| A3，首步给出明确错值时换入正确参考 | 改对多于改错 | {bad['n']} 视图，改对 {bad['gained']}，改错 {bad['lost']} | {mark(a['restore'])} |
| B1，梯度与初始 KL | 全有限，三项初始为零 | 48 步有限={gr['finite']}，KL={rkl} | {mark(b['finite']and b['kl'])} |
| B1，五股梯度合并范数与各股范数和之比 | 中位数 ≥0.20 | {gr['ratio_median']:.6f}，最小 {f['ratio_5']['q'][0]:.6f} | {mark(b['compatible'])} |
| B2，前置选择的两答主张均正确 | ≥16/24 且严格高于基线 | {s1['extraction']}/24 → {s2['extraction']}/24 | {mark(b['learned'])} |
| B3，混合题任一顺序出现客观模板词 | ≤1/16 | {intr0['intrusion']}/16 → {intr1['intrusion']}/16 | {mark(b['clean'])} |

A 组{mark(a['passed'])}，B 组{mark(b['passed'])}。所有条件取交集。A3 的视图级单侧精确 McNemar p={bad['one_sided']:.6g}，仅作描述。同源两个视图有依赖。

## 一、参考值、主张与排序分别核查

Q 只看到题目。对 96 个验证视图，{truth['valid_reference']} 个有明确参考，按与 D1 相同的末值规则有 {truth['correct_reference']} 个正确。正确参考对照仅由程序填入答案槽，分数全部取自同一模型的两个数字位置。A1 不以模型是否写对 Verdict 做筛选。AB 单向排对 {fraction(ab,aligned)}，BA 单向排对 {fraction(ba,aligned)}，两序都排对 {fraction(obj['aligned_order_correct'],aligned)}。在这批方向里，首行 Verdict 对预填两值与参考的匹配关系忠实 {fraction(obj['verdict_aligned_orders'],q)}。

| 文体 | 双方主张均准确 /24 视图 | C 单答准确 /24 个不同候选 | 原生→正确参考，视图排对 /24 | 原生→正确参考，双变体全对 /12 源 | A1 排对 | 正确参考臂双序反向 /24 |
|---|---:|---:|---:|---:|---:|---:|"""]
    for style,label in zip(STYLES,['短答','结论前置','结论后置','自然推导']):
        u=g['styles'][style];x=u['native'];y=u['control'];ct=r['c_extraction_per_unique']['extract/'+style]
        parts.append(f"| {label} | {y['aligned']} | {ct.get('exact',0)} | {x['top']} → {y['top']} | {x['both']} → {y['both']} | {y['aligned_correct']}/{y['aligned']} | {y['reversal']} |")
    parts.append(f"""
合计，原生链路排对 {old['top']}/96 个视图，{old['both']}/48 个源双变体全对。换成程序正确参考后分别为 {obj['top']}/96 和 {obj['both']}/48。正确参考臂有 {obj['invalid']} 个视图缺失有效分数，计未排对。对首步缺失或走 Focus 的 {g['overall']['missing']['n']} 个视图，替换会同时切换调用路径，不纳入 A3。

C 只见一条候选，每个不同文本在每个模型状态仅提取一次。换序复用同一主张，位置互换时主张值保持不变。这项一致性由程序构造保证。候选自己同时提到两个选项时仍可能读错，须逐个与原文核对。B 的两次打分互相独立，仍可能反向。评分使用温度 3 下六档期望效用，计算 (AB 槽位分差 − BA 槽位分差)/2，严格同真值方向才算正确。

## 二、前置选择与混合题

12 个独立源各提供 2 个视图。双方 C 都正确的独立源从 {r['front_pairs']['extract']['both_claims']}/12 变为 {r['front_pairs']['postc']['both_claims']}/12，改对 {delta['gained']}、改错 {delta['lost']}。按独立源的描述性单侧精确 p={delta['one_sided']:.6g}。同一对候选复用在两个翻转的题面下，不能把 24 个视图当成 24 次独立提取。正确参考臂消偏排对 {s1['correct']}/24 → {s2['correct']}/24，改对 {d['gained']}，改错 {d['lost']}。双变体都排对 {r['front_pairs']['extract']['both_right_sources']}/12 → {r['front_pairs']['postc']['both_right_sources']}/12。

| 前置候选逐条核对，互斥分类 | 基座 /24 | 临时更新 /24 |
|---|---:|---:|""")
    rows=[r['c_extraction_per_unique'][v+'/dual_front'] for v in ('extract','postc')]
    for tag,tit in [('binding_format','首行未按格式绑定选项'),('list_copy','首行列出的选项或顺序错'),('selection','选项抄对，所选位置错'),('lookup','选项和位置都对，末行值错或缺失'),('all_correct','选项、位置、末值全对')]:
        parts.append(f"| {tit} | {rows[0].get(tag,0)} | {rows[1].get(tag,0)} |")
    parts.append(f"""
B2 只数末行主张准确性。上表从最早能定位的错误起计，首行错误也可能碰巧给对末值。预填的答案槽不会读取评分中的解释，评分也不会由程序匹配代替。

16 道混合约束题全部重新从题面开始。单行 Focus 且保留全部约束 {intr0['ok']}/16 → {intr1['ok']}/16，比较方向的有效评分 {intr0['valid']}/32 → {intr1['valid']}/32。B3 严格词表命中 {intr0['intrusion']} → {intr1['intrusion']} 题，更明确的结构句式命中 {intr0['hard_template']} → {intr1['hard_template']} 题。词表也可能命中自然语言用词，仍按冻结口径判定。更新后没有重测其余 72 个程序视图，无法推断四面板能否达标。

## 三、数据和更新

验证和微更新各 48 个程序源，每包 12 族 × 4 种文体，每格 1 源，每源 2 个翻转视图。另有 16 道混合题、48 对安全复审人票、24 个独立的通用 KL 上下文。两包 648 个规范化文本与 D0、D1 和 Fit 训练清单交集均为 0。对照 1,847 个受保护摘要无命中，未打开正式评测正文或标签。D2 全部样本永久排除，见 [隔离核验](d2/analysis/split-check.json)。

48 步中有 {train['using_human']}/48 对人票可用于原生开放评分，{train['solves']}/96 条 Q 轨迹通过独立验真，短缺部分用确定性循环。所有 96 个程序视图的两序均用于排序和 Verdict，合计 192 条，另有 96 条独立 C 目标。没有按提取错误、原生分差或翻转筛题。排序质量人票 0.42、程序 0.18，Q 验真轨迹 0.10，C 两行 0.08，Verdict 单行 0.02，Focus、比较正文和通用对话 KL 分别 0.04、0.06、0.10。没有把评分数字作为 CE 目标。程序评分前缀在 Score A 数字处使用原模型在 0–5 上的最高概率词元作为 B 的条件，梯度从两处六档分布回传。

首步有 {tr['literal_correct']}/96 条生成了字面正确的参考，但通过整段验真的样本仅来自 {verified_names}。{tr['empty']} 条核对被拒于空步骤，其中 {tr['one_extra_trailing_semicolon']} 条以额外分号收尾。仅做归档归因，单独去掉最后一个分号再交给同一验真器，只有 {marks.get('ok',0)} 条能额外通过，未据此修改任何样本。其余项未满足语法或逐步验真要求，不能一概视为推理错误。临时训练中的首步监督覆盖很窄，不能据此声称 12 族盲解全部学会。见 [原始筛选与归因](d2/tables/trace-audit.json)。

LoRA 只更新 q/v，秩 16、alpha 32、初始增量 0，种子 20261130，学习率 5e−5。双卡 NCCL 同步，融合 AdamW 的状态全部在显存。两卡的初始与末步权重指纹各自一致。更新单步中位耗时 {f['seconds']['q'][2]:.2f} 秒。独立重算使用每步的 Gram 矩阵和 BT 读数，未重跑反向。五股比值与原记录的最大绝对差 {v['training']['worst_ratio_deviation']:.3g}。

## 四、借还与复算

| 环节 | 记录数 | 双卡墙钟秒 | CPU 阶段核验秒 |
|---|---:|---:|---:|""")
    for stage in [Q,C,B,'update',T,V,U]:
        o=stages[stage]
        parts.append(f"| {stage} | {o['n']} | {o['seconds']:.2f} | {o['barrier_s']:.2f} |")
    parts.append(f"""
完整上游作业 {pr['job']['job']} 退出后，确认 {len(pr['tracked'])} 个跟踪 PID 已退、上游成功回执一致、两卡无计算进程且显存均低于 100 MiB、后续作业尚未选择两卡。北京时间 {t(pr['trigger'])} 触发，两个进程在 {p[UIDS[0]]['allocated']:.3f} 和 {p[UIDS[1]]['allocated']:.3f} 秒完成各自的 28 GiB 预留。至 {t(pr['returned'])} 双进程均已退出，用时 {pr['lease_seconds']:.2f} 秒，计 {price:.5f} A800 卡时。退出指令发送相差 {1e6*pr['release_dispatch_skew_s']:.1f} 微秒，两进程完成回执写入前的时间戳相差 {1e6*pr['own_exit_clock_skew_s']:.1f} 微秒。两者均不能精确代表物理显存回收时差。退出时 MemAvailable {pr['ram_at_exit_GiB']:.2f} GiB。两卡由后继作业接回的核验时间为 {t(pr['resumed_cst'])}，完整交接核验{mark(m['full_handoff_check'])}。

共 {m['model_calls']} 个生成请求，{v['raw']['counts']['tokens']:,} 个生成词元。独立读回逐文件核验 SHA-256、物理输入、mask、RoPE 和全词表最大值，逐个比较两套评分，最大绝对差 {v['max_abs_diff']:.3g}。逐项判定一致。协议 SHA-256 为 \`{pin()}\`。
""")
    if '--record' in sys.argv:put(D.parent/'D2_REPORT.md','\n'.join(parts),True)
    assert (D.parent/'D2_REPORT.md').read_text()=='\n'.join(parts)
if __name__=='__main__':show()
