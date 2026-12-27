from common import *
s=read(D/'cal-results.json');w=read(D/'witness-results.json');v=read(D/'verification.json')
lim=read(D/'limits.json');ts=lim['limits_T1_T3'];neg=read(D/'checks/negative-results.json')
pairs=read(D/'checks/witness-margins.json');dirw=read(D/'checks/witness-directions.json')
f=lambda x:format(x,'.6g')
lines=[]
def p(x=''):lines.append(x)
def table(rows):
    p()
    for row in rows:p('| '+' | '.join(map(str,row))+' |')
p('# ScoreCal 数值复现检查补充草案')
p()
p(f"**待用户裁定，训练准入仍关闭。** 原 STOP_D0_ZERO_FIT 回执保持生效。本次只前向，共 {v['gpu_hours']:.3f} A800 卡时。拟议检查的独立核验出口为 **{v['route']}**。")
p()
p('## 冻结与样本')
p()
p('从已通过安全准入、实际进入两类 BT 排程且双侧有自然 Score 的训练对取样。剔除旧 64 方向、对应题面和程序同源变体。按题面哈希及程序源去重，再按人票与程序分别分四个等频长度层。长度是双侧中较大的物理预测前缀长度，含遮蔽槽。每层先按固定哈希划出互斥的校准与见证候选集，再分别抽 32 对和 8 对。共 320 个题面、640 个方向。选择只使用既有缓存间隔与长度。')
p()
p('每个校准层优先取 T1 最接近零的 4 对、其余中 T3 最接近零的 4 对、最长的 1 对，其余 23 对按哈希；每个见证层对应取 1、1、1、5 对。“接近零”是层内次序统计量，个别程序层的最小间隔本身也可能较大。该设计用于检错，样本翻转比例不能外推为所有训练对的发生率。[抽样规格](protocol-draft.json) · [长度层边界](checks/sampling.json) · [样本封存](selection-seal.json)')
p()
p(f"方案先于前向封存。256 个校准对完成后，于 {lim['utc']}（UTC）写入两个数值和校准回执哈希，之后才租卡运行新见证。T1、T3 的门均取该温度下 256 个校准对中最大的 |g_full−g_cache|，原数值分别为 **{ts[0]!r}、{ts[1]!r}**。它们是本样本观测上界，没有加裕量系数。[执行前封存](execution-seal.json) · [数值封存](limits.json) · [资源时间账](resource-ledger.json)")
p()
p('## 校准分布与独立见证')
p()
p('g 是同题槽 0 效用减槽 1 效用。所有效用在原生六档 logits 上以 FP64 计算。下表绝对误差依次给出中位数、P95、最大值。符号包括负、零、正，进入或离开平局也算改变。')
tab=[['集合','温度','方向数 / 对数','效用绝对差 中位 / P95 / 最大','间隔绝对差 中位 / P95 / 最大','带内对数 / 翻转','带外对数 / 翻转'],['---','---:','---:','---','---','---:','---:']]
for st,title in [(s,'校准'),(w,'新见证')]:
    for t in ['1','3']:
        a=st['global']['temperatures'][t];trip=lambda k:' / '.join(f(a[k][q]) for q in ['median','p95','max'])
        tab.append([title,t,f"{st['global']['n_dirs']} / {st['global']['n_pairs']}",trip('abs_du'),trip('abs_dgap'),f"{a['inside']} / {a['flips']-a['outside_flips']}",f"{a['outside']} / {a['outside_flips']}"])
table(tab)
p()
p('原生全词表六档概率质量 Z 沿用旧 |ΔZ|≤0.001。校准 / 见证最大值分别为 '+f(s['global']['max_dZ'])+' / '+f(w['global']['max_dZ'])+'。见证中，实际间隔改变量超过校准上界的对数在 T1/T3 分别为 '+str(w['global']['temperatures']['1']['changes_above_cal_max'])+' / '+str(w['global']['temperatures']['3']['changes_above_cal_max'])+'；这和“原间隔在带外时方向翻转”分别计数。')
p()
p('每个校准长度层有 64 方向、32 对。H 为人票，P 为程序。')
tab=[['层','实测单方向词元范围','T1 / T3 效用绝对差 P95','T1 / T3 间隔绝对差最大','T1 / T3 翻转'],['---','---:','---:','---:','---:']]
for bn in sorted(read(D/'checks/sampling.json')['bins']):
    g=s['by_stratum']['bin/'+bn];l=g['direction_length'];b=g['temperatures']
    tab.append([bn,f"{l['min']:.0f}–{l['max']:.0f}",' / '.join(f(b[t]['abs_du']['p95']) for t in ['1','3']),' / '.join(f(b[t]['abs_dgap']['max']) for t in ['1','3']),' / '.join(str(b[t]['flips']) for t in ['1','3'])])
table(tab)
p()
p('全部分层、带符号间隔改变量和每个翻转的前后间隔已归档。两个 FP64 实现之间，配对间隔最大绝对差为 '+f(v['max_difference_in_CPU_gap_formula'])+'。[校准分布](cal-results.json) · [校准逐对](checks/cal-margins.json) · [见证分布](witness-results.json) · [见证逐对](checks/witness-margins.json)')
p()
p('按近零规则特意纳入的题对另行点数。每行只统计为该温度特选的题对，普通抽样也可能包含小间隔。')
tab=[['集合','选样温度','特选对数','原绝对间隔 最小 / 中位 / 最大','其中在噪声带内 / 翻转'],['---','---:','---:','---','---:']]
for st,title in [(s,'校准'),(w,'见证')]:
    for t in ['1','3']:
        g=st['by_stratum']['pick/near_T'+t];z=g['temperatures'][t];q=z['abs_cache_gap']
        tab.append([title,t,g['n_pairs'],' / '.join(f(q[k]) for k in ['min','median','max']),f"{z['inside']} / {z['flips']}"])
table(tab);p()
p('实际发生翻转（含平局变化）时的缓存 / 整句间隔如下。')
for st,title in [('cal','校准'),('witness','新见证')]:
    a=read(D/'checks'/f'{st}-flips.json')
    for t in [1,3]:
        vals=[z for z in a if z['t']==t];p()
        if vals:
            p(f"- {title} T{t} 共 {len(vals)} 对，原绝对间隔 {f(min(abs(z['g_cache']) for z in vals))}–{f(max(abs(z['g_cache']) for z in vals))}。"+('逐对为 '+'、'.join(f(z['g_cache'])+' → '+f(z['g_full']) for z in vals)+'。' if len(vals)<=10 else '逐对列于本组翻转回执。'))
        else:p(f'- {title} T{t} 共 0 对。')
p()
p('[全部校准翻转及前后间隔](checks/cal-flips.json) · [全部独立见证翻转及前后间隔](checks/witness-flips.json)')
p()
p('## 硬检查与三类负对照')
p()
p(f"重新比对旧 64 条不同进程的 B1 重放原件。新见证则在裸 Qwen 上从第一步预填充起重放完整贪心轨迹，独立解析首个自然 Score，核对全部 token（含末尾）、EOS/CAP、物理布局、预测坐标和原生 BF16 全词表行。通过 {w['n_exact']}/128，共 {w['n_stop_eos_cap_tokens']} 个词元；原 64 条均逐位一致。校准的增量参照复用已封存的 B1 行。两组共 640 个整句前向都按实际传入的 ID、mask、绝对位置和数字前一位做绑定核验。[旧 64 核验](checks/old64-reverified.json) · [新 128 逐方向核验](checks/witness-directions.json) · [原始回执与张量](raw/)")
p()
p('三种错误各注入相同的 8 个预选方向（每个层 1 个）。晚读一位会把目标数字也纳入输入；RoPE 错误只把末查询的位置减 1、保持 KV 游标；mask 错误隐藏末尾空格前的冒号。两条路径均实际执行污染前向。另算只看排序会漏掉多少错误：仅替换该方向的整句结果，同对另一侧保留正常整句结果，再按两温度检查带外符号。')
ctrl=[]
for z in neg:
    a=next(p for p in pairs if z['key'] in p['keys']);slot=a['keys'].index(z['key']);flags=[]
    for i in (0,1):
        old=a['g_cache'][i];new=[dirw[k]['full'][i] for k in a['keys']];new[slot]=z['corrupted_full'][i]
        flags.append(bool(abs(old)>ts[i] and np.sign(old)!=np.sign(new[0]-new[1])))
    ctrl.append({**z,'T1_T3_margin_guard_detected':flags})
write(D/'checks/negative-margin-sensitivity.json',ctrl)
tab=[['错误','方向数','整句输入检出','增量输入检出','增量行字节检出','仅靠带外排序检出（任一温度）'],['---','---:','---:','---:','---:','---:']]
for tag,title in [('late_token','晚读一位'),('wrong_rope','末查询 RoPE 错一位'),('wrong_mask','隐藏冒号键')]:
    a=[z for z in ctrl if z['type']==tag];tab.append([title,len(a),sum(z['full_input_reject'] for z in a),sum(z['inc_input_reject'] for z in a),sum(z['inc_row_reject'] for z in a),sum(any(z['T1_T3_margin_guard_detected']) for z in a)])
table(tab)
p()
p('输入绑定和整行字节比对能发现这些具体错误，即使排序未翻转。对保留输入字节却在内核内部执行错误的情形，不能将此检出率当作普遍保证。[逐个负对照](checks/negative-results.json) · [仅排序的检出力](checks/negative-margin-sensitivity.json)')
p()
p('原 32 对另按新界作描述性回算：'+ '，'.join(f"T{t[-1]} 带外 {a['outside']}/32、其中翻转 {a['outside_sign_changes']} 对" for t,a in v['legacy32_descriptive_only'].items())+'。这些方向未参与定界或新见证。')
p()
p('## 待裁定条款及其保护范围')
p()
p('1. 固定同一安全输入、权重和增量算法。硬检查对完整 token、停止原因、布局、Score 坐标和全词表行要求逐位一致；整句也须对实际送入的 ID、mask、绝对位置及数字前一位做绑定检查。缺失、错位或非有限值记失败或不完整，分母不减。')
p('2. 每个温度下，凡缓存绝对间隔严格大于该温度冻结上界的对，须全部保持三态符号；每个来源、每个温度至少有一对带外证据。等于边界归带内。带内对保留原标签、排程和 BT 权重，报告间隔及翻转，不按符号一致性判失败。不按结果换样本或抬高上界。')
p('3. BT 在当前共享权重上用整句路径重算效用和梯度，偏好方向来自原标签；评测对所有模型统一用生成路径。这里测量缓存行与零增量训练读数的可比性。两条路径各自内部一致，也可能给出稍有差别的 BT 间隔；相同方向的系统性偏移还可能在配对相减时抵消。更新权重后，误差或贪心前缀可能变化。见证不能替代原梯度、冷恢复、64 步漂移和后续科学门。')
p('4. 仅供用户裁定，原运行及停止回执保留。若获准恢复，正式执行入口还须接入并核对补充门。本次未启动优化器、拟合或评测面板。[机器协议](protocol-draft.json) · [CPU 夹具](checks/cpu-precheck.json) · [独立复算](verification.json) · [资源账](resource-ledger.json)')
(D/'REPORT.md').write_text('\n'.join(lines)+'\n')
