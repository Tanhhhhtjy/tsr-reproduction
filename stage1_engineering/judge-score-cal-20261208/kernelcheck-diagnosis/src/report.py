from data import D,R,load,write,sha
s=load(D/'results.json');rows=load(D/'checks/per-direction.json');pairs=load(D/'checks/pair-signs.json')
p=s['path_summary_18'];ds=s['distributions'];hist=s['history'];same=load(D/'checks/previous-same-row.json')
res=[]
def put(t=''):res.append(t)
def fmt(x):return '0' if x==0 else f'{x:.5g}'
def triple(d):return ' / '.join(fmt(d[k]) for k in ('p50','p95','max'))
def mx(q,f):return fmt(p[q][f]['max'])
def safeid(k):return k if len(k)<20 else k[:12]
put('# ScoreCal 的 64 方向核回放诊断')
put()
put(f"**原判定保持 STOP_D0_ZERO_FIT。** 64 个方向中，18 个超出冻结效用容差，人票和程序方向各 9 个。原批次为 B1。在这 18 个方向上用同一 BF16 增量路径重算，18 条全词表 Score 行与缓存逐位相同。整段前向复现了原超差；同一固定前缀在 FP32 下做增量和整段前向，最大效用差缩至 {mx('f_full_vs_f_inc','u1')}（T1）与 {mx('f_full_vs_f_inc','u3')}（T3）。本次证据将差异定位到计算路径和精度。它覆盖的是原模型零增量状态的这组回放，后续梯度、漂移和训练效果均未测。")
put()
put('## 64 个方向与 32 对排序')
put()
put('用输入包的真实 ID、mask 和绝对位置重建布局，逐条核对原 receipt、online、缓存张量哈希及首个自然 Score 数字。再以原 D0 的零增量 q/v 适配器、同一初始化哈希、BF16 autocast 和无梯度整句模式，对 64 个方向各前向一次。全词表行使用 FP64 复算。下表每格依次为中位数、P95、最大值。')
put()
put('| 原分组 | n | |Δu₁| | |Δu₃| | |ΔZ|，两温度共用 |'.replace('|Δu₁|','Δu₁ 绝对值').replace('|Δu₃|','Δu₃ 绝对值').replace('|ΔZ|','ΔZ 绝对值'))
put('|---|---:|---|---|---|')
for key,title in [('all','全部'),('failed','超差'),('other','其余')]:
    q=ds[key];put(f"| {title} | {q['n']} | {triple(q['u1'])} | {triple(q['u3'])} | {triple(q['z'])} |")
put()
put('T1 有 12/64 超过 0.02，T3 有 11/64 超过，重叠 5 个。原实现仅给六档条件 softmax 加温。Z 始终是原生全词表中六档概率之和，两次记录相同，0/64 超过 0.001。这一结果说明变化发生在六个数字的相对权重上；六档合计的概率质量几乎未变。[原 64 条停止回执](../accepted-run/training/kernelcheck/teacher-force64.json) · [冻结代码](../accepted-run/src/training.py) · [完整分位数及另算全词表 T3 的补充列](results.json)')
put()
for name in ['u1','u3']:
    b=[r for r in pairs if r['T']==name];minold=min(abs(r['cache_slot0_minus_slot1']) for r in b);maxdelta=max(abs(r['cache_slot0_minus_slot1']-r['live_slot0_minus_slot1']) for r in b)
    put(f"- T{name[-1]} 的 sign_mismatch 为 {s['all64_mismatch_by_T'][name]}/32。缓存与整句各有 {s['all64_ties_by_T_path'][name]['cache_slot0_minus_slot1']}、{s['all64_ties_by_T_path'][name]['live_slot0_minus_slot1']} 个精确平局。原最小绝对间隔 {fmt(minold)}，单对间隔的最大改变量 {fmt(maxdelta)}。")
put()
put('原停止代码只检查 T3 的配对符号。本次也复算了 T1，以条目原始槽位 0 减槽位 1、平局记 0；32 对均有双侧读数。符号稳定仍容许 BT 的间隔和梯度大小变化。[逐对有符号读数](checks/pair-signs.json)')
put()
put('## 18 个超差方向的路径对照')
put()
put('固定缓存中的实际生成 token 到首个数字前为止。BF16 增量模式逐步核对贪心 argmax；FP32 增量模式始终喂入相同的缓存 token，从而比较同一前缀。“原整句”指带零增量适配器的原 kernelcheck。“裸整句”使用无适配器的原模型。下表的“容差内”只描述两个比较对象在两个温度和 Z 上的距离。')
put()
put('| 两条路径（每行 18 个方向） | 全词表逐元相等 | 容差内 | 最大 Δu₁ 绝对值 | 最大 Δu₃ 绝对值 | 最大 ΔZ 绝对值 | 六档 logits 最大绝对差 |')
put('|---|---:|---:|---:|---:|---:|---:|')
for key,title in [('b_inc_vs_cache','BF16 增量 / 缓存'),('d0_vs_cache','BF16 原整句 / 缓存'),('b_full_vs_d0','BF16 裸整句 / 原整句'),('b_compact_vs_cache','BF16 去 mask 槽、保留绝对位置 / 缓存'),('b_compact_vs_b_full','BF16 去 mask 槽 / 裸整句'),('f_full_vs_cache','FP32 裸整句 / BF16 缓存'),('f_inc_vs_cache','FP32 增量 / BF16 缓存'),('f_full_vs_f_inc','FP32 裸整句 / FP32 增量')]:
    b=p[key];put(f"| {title} | {b['bit_equal']} | {b['within']} | {mx(key,'u1')} | {mx(key,'u3')} | {mx(key,'z')} | {mx(key,'six_max')} |")
put()
m=s['incremental_argmax_audit']
put(f"BF16 路径逐词核对直到并含目标数字，共 {m['bf16']['tokens']} 个 argmax，差异 {m['bf16']['argmax_mismatches']} 个。FP32 在相同前缀上有 {m['fp32']['argmax_mismatches']} 个 argmax 不同，涉及 {m['fp32']['directions_with_argmax_mismatches']} 个方向。FP32 两条路径都使用相同的两卡连续分层、原始 checkpoint 升精度、FP32 权重与输出、关闭 TF32；增量时喂固定 token 消除了分叉续写的影响。FP32 整句对旧 BF16 缓存仍可超差，判断精度影响须看同精度增量与整句的配对结果。[逐方向各路径](checks/path-comparisons.csv) · [推理实现](src/worker.py)")
put()
put('**长度与坐标。** 原 B1 生成没有批间左填充；原整句的 8192 是上限，实际长度为 n+j，没有补到容量末端。因此请求中的“不补齐整句”就是表中原物理长度的 BF16 裸整句。另做了更强的去槽对照，移除每方向 1184 个 mask=0 的 prior/peer 槽；保留每个可见 token 的原绝对 RoPE 坐标，读取末个可见 token 的预测。此对照可以改变数值，未普遍消除超差。未做内核级跟踪，数据不足以把误差再单独归给某个 GEMM、注意力内核或具体舍入步骤。')
put()
put('下表逐条给出异常坐标，均从 0 开始。n 是物理输入长度，j 是生成流中首个 Score 数字的位置。预测只读至 n+j−1，最后三枚 token 为表中 Score 标记、冒号 25 和空格 220；目标数字 ID 在 n+j。10570 表示 Score，18115 带一个前导空格。所有目标数字都与缓存行的 argmax 相同，未将该数字喂入预测位置。长标识展示唯一前 12 位，完整键、两种前缀绑定及原回执路径见[逐方向坐标](checks/coordinates.json)。')
put()
put('| 方向 | n | j | 预测行 | 数字位置 | Score 标记 ID | 目标数字 ID | Δu₁ 绝对值 | Δu₃ 绝对值 |')
put('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
bad=[(k,v) for k,v in rows.items() if not v['coordinates']['pass_old']]
assert len({safeid(k) for k,v in bad})==18
for k,v in bad:
    c=v['coordinates'];a=v['comparisons']['d0_vs_cache']
    assert c['prefix_tail_ids'][-2:]==[25,220] and c['logit_position']+1==c['digit_position']
    put(f"| {safeid(k)} | {c['n']} | {c['j']} | {c['logit_position']} | {c['digit_position']} | {c['prefix_tail_ids'][0]} | {c['digit_id']} | {fmt(a['u1'])} | {fmt(a['u3'])} |")
put()
put('## DirectVerifiable 的 D0 到底比较了什么')
put()
put(f"1. 原 D 接口首个自然 Score 在行首，T1 读出；程序缓存 1536/1536 有效，最低 Z={hist['historical_prefix']['metrics']['min_Z']:.12f}。两份 CPU 实现在**同一条归档行**复算 u、Z，阈值严格小于 1e−12。本次从全部 1536 条缓存重算，两公式最大差为 Δu={fmt(same['max_du'])}、ΔZ={fmt(same['max_dz'])}。当年另有 8 个独立重复，走相同增量路径，归档全轨迹逐位相同，最大 logit 差为 0。[原断言](../../judge-direct-verifiable-20261204/resume/src/audit.py) · [CPU 复算](checks/previous-same-row.json)")
put(f"2. 当年的 24+24 个 KL 锚在相同整句路径比较 teacher 与初始 student，48/48 行组相等、KL=0；其中 24 个评分锚位于数字之后。BT 再计算也检验同路径相等。历史 D0 没有冻结与本次等价的双温度跨路径效用门。[旧协议](../../judge-direct-verifiable-20261204/protocol-draft.json) · [旧 KL 实现](../../judge-direct-verifiable-20261204/resume/src/kernel.py) · [旧 BT 实现](../../judge-direct-verifiable-20261204/resume/src/fit.py)")
put(f"3. 为比较真正同类的量，从当年 9 个零更新计时块中有程序对的 6 块，独立对齐了 12 个数字前整句行与原贪心增量行。前缀均为 3 token。六档 logits 最大差 {fmt(hist['maxima']['six_max'])}，最大 |Δu₁|={fmt(hist['maxima']['du1'])}、|Δu₃|={fmt(hist['maxima']['du3'])}、|ΔZ|={fmt(hist['maxima']['dz'])}。套用本次门则有 {hist['above_current_bands']}/12 个超差，两个温度的排序均为 0/6 翻转。这是可比归档子集的事后结果，不能替代完整历史分布。[旧回执配对与复算](checks/previous-run.json)")
put('4. 0.02 / 0.001 可直接追溯到 VerifyCal 的 64 方向教师强制见证，随后写入 ScoreCal 的冻结缓存合同；原门采用逐方向合取，以及有效对的方向一致。所查协议与验收材料没有给出这两个数的噪声分位数、校准样本量或虚警率。不能把它们解释为 DirectVerifiable 实测得出的界。[VerifyCal 协议](../../judge-verify-cal-20261207/protocol.json) · [ScoreCal 协议](../protocol.json)')
put()
put('## 提交裁定的两种处置')
put()
put('- **维持停止。** 原证据可独立复现，冻结容差确实在 18/64 个方向失败，拟合仍为 0 步。这保留了预注册的含义；代价是把已观测的跨路径舍入差也计入工程失败，无法由此评价训练能否改善排序。')
put('- **另立数值复现协议。** 可把同布局、同增量路径的 token、坐标和全词表行逐位一致设为硬检查，另设教师强制跨路径门。先在与这 64 个方向分离的安全训练方向上估计误差，覆盖长度、分差接近零和数值精度，再预先冻结容差、排序与配对间隔的界限，在另一份独立见证上验证。保留错一位 token / RoPE 的负对照以测检错力。风险是调宽容差可能遮住真正的实现错误，且本组零翻转不足以保证其他对及更新后权重的稳定性。只有新协议另行获批才能恢复；本次结果不能追认原门通过。')
put()
put(f"本次仅推理，累计 A800 租用 {s['GPU_card_seconds']/3600:.4f} 卡时（BF16 单卡、FP32 双卡分层，含载入）。未产生参数更新、外部研究 API 调用或评测面板读数。[资源账与命令](resource-ledger.json) · [原始张量与哈希](checks/row-hashes.json) · [机器汇总](results.json) · [原停止回执](../accepted-run/training/kernelcheck/result.json)")
(D/'REPORT.md').write_text('\n'.join(res)+'\n')
