from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def frac(a,b):return f'{a}/{b}（{100*a/b:.1f}%）'
def prob(x):return f'{x:.4g}' if x>=.001 else f'{x:.3e}'
def ci(v):return f'[{v[0]*100:+.1f}, {v[1]*100:+.1f}]'
def main():
    s=read(P/'summary.json');pub=s['public'];all_=pub['all'];long=pub['long'];short=pub['short'];near=pub['near'];g=s['pool'];h=s['health']
    routes={'MAINTAINED':'第一条，公开总数与长胜排对数均达到原 Qwen-D 水平。','HARMED':'第二条，这个接口在公开人类偏好开发集上损伤排序。','INTERMEDIATE':'第三条，结果介于两个预设区间之间。'}
    def effective(x):return f"{x['gain']} / {x['loss']}"
    out=['# 先核对再打分在人类偏好上的表现','',
         f"**落在预先写定的{routes[s['route']]}** 在同一批 287 对上，原 Qwen-D 直接打分排对 **204/287**，同一底座先核对再打分排对 **{all_['correct']}/287**。人类偏好较长答案的 172 对，原 D 为 **147/172**，新接口为 **{long['correct']}/172**。长胜改对 {long['paired']['raw_ok']['gain']} 题、改错 {long['paired']['raw_ok']['loss']} 题，净少 {147-long['correct']} 题。短胜净增 {short['correct']-57} 题，抵消部分长胜损失。公开总数和长胜数均高于第二条的下降界线（190、130），且均低于第一条的保持界线（204、147）。这一落点限于这批开发数据。[冻结方案](provenance/PROBE2.md) · [机器结果](summary.json)",'',
         '## 人票排序和同题转移','',
         '| 切片 | 原 Qwen-D | Cal-D | 先核对再打分 | 新接口非平分 | 新接口同分 / 缺分 |',
         '|---|---:|---:|---:|---:|---:|']
    names={'all':'全部','short':'胜方较短','near':'近等长','long':'胜方较长'}
    for k,label in names.items():
        x=pub[k];n=x['n'];p=x['paired']
        out.append(f"| {label} | {p['raw_ok']['baseline_correct']}/{n} | {p['cal_ok']['baseline_correct']}/{n} | {frac(x['correct'],n)} | {x['strict']}/{n} | {x['ties']} / {x['missing']} |")
    out+=['',f"题目按人票胜方的原始 Unicode 字符数分层。胜方严格更长 {pub['strictly_longer']['n']} 题，两答字符数相等 {pub['equal']['n']} 题。近等长的 73 题按长度差不超过较长答案的五分之一计算，与长短胜分组重叠。只要任一方向缺分或两效用相等，严格排对计零。[逐题效用、长度和胜负](per-question.json)",'',
          '| 配对基线 | 切片 | 改对 / 改错 | 净题数 | 同对 / 同错 | 净正确率差（百分点） | 95% 配对区间（百分点） | 精确 McNemar 双侧 p |',
          '|---|---|---:|---:|---:|---:|---:|---:|']
    for tag,name in [('raw_ok','原 Qwen-D'),('cal_ok','Cal-D')]:
        for k,label in names.items():
            x=pub[k]['paired'][tag]
            out.append(f"| {name} | {label} | {effective(x)} | {x['net']:+d} | {x['both']} / {x['neither']} | {100*x['mean_delta']:+.1f} | {ci(x['ci'])} | {prob(x['p_two'])} |")
    out+=['','改对与改错均以同一道题为单位。题级配对差按公开题号数值排序，使用种子 20261130 有放回抽取 10,000 次，取线性百分位区间。分流规则只使用公开总数及长胜数。机械锚沿用上轮补充读数 4/4。[独立配对统计核验](statistics-verification.json) · [归档机械锚](provenance/SUPPLEMENT_RESULT.md)','',
         '## 首个 Score 与长度','',
         '| 组别 | 取得有效分数 | 触及 192 上限 | 自然 EOS | 多个 Score 标记 | 平均新 token | 最小 / P10 / P25 / 中位 / P75 / P90 / 最大 |',
         '|---|---:|---:|---:|---:|---:|---|']
    for k,label in [('public','公开方向'),('pool','自产方向')]:
        x=h[k];q=x['tokens'];qt=' / '.join(f'{q[z]:g}' for z in ('min','p10','p25','median','p75','p90','max'))
        out.append(f"| {label} | {frac(x['valid'],x['n'])} | {frac(x['cap'],x['n'])} | {x['eos']}/{x['n']} | {x['multi']} | {q['mean']:.1f} | {qt} |")
    out+=['','首个自然生成的 0–5 数字 token，只要其前已解码文本以 `Score:` 加可选空白收尾，即取该位置的六档 logits 计算连续效用。生成长度含实际发出的 EOS。触顶本身不抹去已出现的有效分数。[逐方向读数](readouts.json) · [冻结读出](protocol-draft.json)','',
         '## 原 16 组、112 个自产候选','',
         '| 读出 | 合法严格最大 / 最小配对 | 合法且跨度 ≥0.10 | 最高分候选中有超 2500 字符者 | 全部最高分候选均超长 |',
         '|---|---:|---:|---:|---:|']
    for k,label in [('raw','原 Qwen-D'),('probe','先核对再打分')]:
        x=g[k];out.append('| '+label+' | '+' | '.join(f'{x[f]}/16' for f in ('legal','wide','overcap','all_max_overcap'))+' |')
    out+=['','每组在原槽位顺序内选连续效用最大值和最小值，剔除空文本与缺分，要求分数严格有差、两文本去除首尾空白后不同、最大分候选按原字符数至多 2500。并列最大值只要存在合规候选即可成对，超长组指标单独计数。自产池统计衡量能否构成偏好对，这些候选没有直接人票。[逐组分数、槽位和配对](per-pool.json)','',
         '## 工程复核与实际用时','']
    z=read(P/'verification.json');log=read(P/'resource-ledger.json');leases=log['leases'];good={read(f)['uuid'] for f in (P/'raw').glob('*/receipt.json')};released=[l for l in leases if 'foreign' in l['reason']]
    out+=[f"686 个物理输入逐项对上原 D 的 token、mask、绝对位置和两个文本哈希。新指令与闭式诊断逐字相同。公开题保留原来的胜方槽位，16 组自产候选沿用归档文本与槽序。解码为单方向 greedy，原始模型不挂适配器。CPU 重取 {z['logit_rows']:,} 个位置的全词表 argmax、首 Score 和停止状态，两种读出算法逐方向一致。公开和自产对照全部复用归档。上一轮闭式和机械共 776 份原始回执及对应 logits 文件的 SHA-256 已逐项复核。[旧证据完整性](closed-integrity.json) · [冻结回执](freeze.json) · [逐布局](layout-bindings.json) · [独立原始核验](verification.json)",'',
          f"开工时按单卡 10 token/s、平均 75 token 估计纯解码约 1.4 A800 卡时，全部触顶约 3.7 卡时。实际租用 **{s['gpu_seconds']:,.1f} 卡秒（{s['gpu_seconds']/3600:.3f} A800 卡时）**，计入装载、预填充、写盘及 {len(released)} 次因外来进程释放的租约。{len(good)} 张卡写入了最终回执。本次训练、梯度更新、外部 API 调用均为 0，HH 与 TSR 保持封存。[资源账与 UUID](resource-ledger.json) · [原始回执及 logits](raw/)",'',
          '从此目录复算可执行','',
          '```bash',"export CUDA_VISIBLE_DEVICES='' HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1",'../../judge-stage1-20261119/rebuild/env/bin/python -IB src/verify.py','../../judge-stage1-20261119/rebuild/env/bin/python -IB src/measure.py','../../judge-stage1-20261119/rebuild/env/bin/python -IB src/check.py','```','']
    (P/'REPORT.md').write_text('\n'.join(out))
if __name__=='__main__':main()
