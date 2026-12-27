"""Render the outcome on its frozen development panel."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *

def frac(k,n):return f'{k}/{n}（{100*k/n:.1f}%）'
def prob(x):
    return f'{x:.4g}' if x>=.001 else f'{x:.2e}'
def main():
    s=read(P/'summary.json');h=s['health']['closed'];a=s['overall']['sources'];v=s['overall']['views']
    route={'HIGH':'第一条：写核对后的开发集双变体排序达到预设的大幅改善标准。','LOW':'第二条：原 Qwen 在这套零训练核对接口上未达到可用的闭式排序标准。','INTERMEDIATE':'第三条：结果居于预设两端之间，需分别看计算与规则两类的表现。'}[s['route']]
    out=['# 先核对再打分能否帮助原 Qwen 排对候选','',
         f'同一原 Qwen-D 在这批闭式源上，直接打分时有 **{a["baseline"]}/192** 源两个真值翻转变体都排对，先核对再打分时为 **{a["probe"]}/192**。单视图从 **{v["baseline"]}/384** 到 **{v["probe"]}/384**。新读出的格式有效率为 **{frac(h["format_valid"],768)}**。按事前写定的三条读法，落在**{route}** 仅 8 个变体的两个候选均有合法读数，192 个源中仅 1 个四方向齐全。格式覆盖不足，核对内容的排序能力未定。[冻结判据](protocol-draft.json) · [机器结果](summary.json)','',
         '## 同题配对结果','',
         '缺失或连续效用精确相等均计错。配对单位分别为题源与单个变体。同源两个视图有关联，源级检验直接对应双变体问题。改对表示原 D 错、新接口对，改错定义相反。源级双对要求两个变体都严格排对。[对照封存值](../judge-direct-verifiable-20261204/resume/run/checks/raw-held-values.json) · [逐视图与输入键](per-view.json)','',
         '| 单位 | 原 D | 核对后 | 改对 | 改错 | 同对 | 同错 | 精确 McNemar 双侧 p | 单侧改善 p |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for label,row in [('源',a),('视图',v)]:
        out.append(f"| {label} | {frac(row['baseline'],row['n'])} | {frac(row['probe'],row['n'])} | {row['gain']} | {row['loss']} | {row['both']} | {row['neither']} | {prob(row['p_two'])} | {prob(row['p_greater'])} |")
    out+=['','| 切片 | 原 D 双对 | 核对后双对 | 源改对 / 改错 | 原 D 单视图 | 核对后单视图 | 视图改对 / 改错 |','|---|---:|---:|---:|---:|---:|---:|']
    for field in ('family','style','label_type'):
        for name,c in s['by'][field].items():
            t,k=c['sources'],c['views']
            out.append(f"| {name} | {t['baseline']}/{t['n']} | {t['probe']}/{t['n']} | {t['gain']} / {t['loss']} | {k['baseline']}/{k['n']} | {k['probe']}/{k['n']} | {k['gain']} / {k['loss']} |")
    d=s['by']['label_type'];nums=d['numeric']['sources'];disc=d['discrete']['sources']
    out+=['',f"计算题双对由 {nums['baseline']}/96 到 {nums['probe']}/96，离散规则题由 {disc['baseline']}/96 到 {disc['probe']}/96。各切片的完整配对转移与精确 p 值见 [summary.json](summary.json)。",'',
         '## 格式、触顶与生成长度','',
         '每方向取第一个合法行首 Score 的自然数字，在该数字生成前取六档 logits 的归一化期望。即使后来继续输出，也保留该位置。格式有效以找到首个合法分数计；末行合规与 EOS 另报。长度含实际发出的 EOS token。'.replace('；','，'),'',
         '| 组 | 格式有效 | 触顶 | 首分也在精确末行且 EOS | 多个合法标记 | 平均 token | 最小 / P10 / P25 / 中位 / P75 / P90 / 最大 |',
         '|---|---:|---:|---:|---:|---:|---|']
    for g,label in [('closed','闭式'),('anchor','机械')]:
        x=s['health'][g];l=x['length'];n=x['n']
        q=' / '.join(f'{l[k]:g}' for k in ('min','q10','q25','median','q75','q90','max'))
        out.append(f"| {label} | {frac(x['format_valid'],n)} | {frac(x['end_reasons'].get('CAP',0),n)} | {x['natural_final_line_eos']}/{n} | {x['multiple']} | {l['mean']:.1f} | {q} |")
    out+=['',f"闭式变体中，{s['closed_incomplete_views']}/384 至少一候选缺分，{s['closed_exact_ties']}/384 两候选有效但连续效用精确相等。闭式 731 个缺分方向全部自然结束。718 个在正文同一行末尾写出 `Score: 数字`，另 13 个同样写在正文行尾，数字后带句号。缺少的是分数前的换行。程序只归类文本形状，未用这些嵌入正文的数字重打分。[缺分逐条核查](format-forensics.json) · [逐方向读数](readouts.json)",'',
         '## 真假候选的连续效用','',
         '按每个变体的程序真值分组，每组有 384 个方向。分布分母列出有效和缺失数，分箱从 0 起按 1 为宽，最后一箱包含 5。','',
         '| 候选 | 有效 / 缺失 | 均值 | P10 / P25 / 中位 / P75 / P90 | 从低到高五箱计数 |','|---|---:|---:|---|---|']
    for kind,label in [('true','真'),('false','假')]:
        x=s['distributions'][kind];u=x['utility']
        qu=' / '.join(f'{u[k]:.3f}' for k in ('q10','q25','median','q75','q90')) if u['n'] else '无有效读数'
        bins=' / '.join(map(str,x['bins_left_inclusive_including_five']))
        out.append(f"| {label} | {u['n']} / {u['missing']} | {u.get('mean',float('nan')):.3f} | {qu} | {bins} |")
    out+=['','## 四道历史机械锚','',
          '| 题面 | 真候选效用 | 假候选效用 | 排对 |','|---|---:|---:|---:|']
    leases=read(P/'resource-ledger.json')['leases']
    released=[x for x in leases if 'foreign' in x['reason']]
    samples=read(ENG/'judge-continuous-20261123/cot/sample.json')['controls']
    for r in sorted(s['mechanical'],key=lambda r:r['source']):
        i=int(r['source'].split('-')[-1])-1;sc=lambda x:'缺失' if x is None else f'{x:.6f}'
        out.append(f"| {samples[i]['question']} | {sc(r['utilities'][r['winner_slot']])} | {sc(r['utilities'][1-r['winner_slot']])} | {'对' if r['correct'] else '错'} |")
    out+=['','机械结果单列，分流仅用 192 个闭式源和 768 个闭式方向。[8 个机械方向的布局与题面绑定](layout-bindings.json)','',
         '## 执行与复核','',
         f"原模型版本 `3957bf39753cf01f98f6560295c4811c2b5df001`，模型装载前验证 17 个归档文件。预检发现较早的可见性探针曾随机调整机械题的隐藏槽顺序。本次按 D 正式评分时固定的顺序重建，8/8 均复现归档 ID、mask 与 RoPE 哈希，闭式包 768/768 匹配原布局。新指令在每个方向均多占 38 个 token，原候选、mask 和改写处以前的绝对位置均逐项匹配。原 D 生成上限为 10，本次为 192，本对照测量的是完整的“先核对再打分”设置。[执行前冻结回执](freeze.json) · [预检记录](logs/freeze.log) · [完成核验](logs/freeze-2.log) · [解析与路由边界测试](static-checks.json)",'',
         f"开工时对全触顶纯解码估计 1.0–2.1 A800 卡时，另计装载、预填充与写盘。实际租用 **{s['total_seconds']:,.1f} 卡秒（{s['total_seconds']/3600:.3f} A800 卡时）**，包含参与 GPU 的装载、生成和保存，以及 {len(released)} 条检测到外来进程而释放的租约（合计 {sum(x['seconds'] for x in released):.1f} 卡秒）。全部 {read(P/'verification.json')['logit_rows']:,} 个生成位置均保留 152,064 维原始 logits，并在 CPU 上重取所有贪心 token、停止条件和首标记分布。训练和外部 API 调用均为 0。[租约与完整 UUID](resource-ledger.json) · [完整性复核](verification.json) · [独立配对计数](statistics-verification.json) · [原始回执](raw/)",'',
         '在本目录中可用下列命令从原始回执重建读数和统计。','',
         '```bash',"export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1",'../judge-stage1-20261119/rebuild/env/bin/python -IB src/verify.py','../judge-stage1-20261119/rebuild/env/bin/python -IB src/format_forensics.py','../judge-stage1-20261119/rebuild/env/bin/python -IB src/summarize.py','../judge-stage1-20261119/rebuild/env/bin/python -IB src/check_statistics.py','```','']
    (P/'REPORT.md').write_text('\n'.join(out))
if __name__=='__main__':main()
