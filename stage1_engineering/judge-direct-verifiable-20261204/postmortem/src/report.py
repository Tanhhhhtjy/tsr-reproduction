from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from statistics import mean
def fmt(x,n=3):return f'{x:.{n}f}'
def pct(a,b):return f'{100*a/b:.1f}%'
def ci(xs):return '［'+', '.join(f'{x*100:+.1f}' for x in xs)+'］百分点'
def result(v):return f"{v['both']}/{v['sources']}；{v['correct']}/{v['views']}".replace('；',' · ')
def score_sub(source_rows,families):
    return [sum(source_rows['by_family'][f][k] for f in families) for k in ('both','sources','correct','views')]
def count(x):return f"{x['correct']}/{x['n']}"
def make():
    train=read(P/'train-performance.json');held=read(P/'held-errors.json');trajectory=read(P/'trajectory.json');loss=read(P/'losses.json')
    dec=read(P/'flip-decomposition.json');audit=read(P/'verification.json');t=train['terminal'];r=train['raw'];h=held['terminal-held'];b=held['raw-held'];cmp=train['paired']
    L=['# DirectVerifiable-Cal 为什么停在 CLOSED','']
    def put(*s):L.extend(s)
    put(f"末步在训练源上排对 **{t['all']['both']}/384** 个双变体，原 Qwen-D 为 **{r['all']['both']}/384**。同一末步在未见源上只有 **32/192**，低于冻结门 168/192。原模型为 **44/192**，历史 Cal-D 为 **33/192**。同题增益集中在离散规则，数值训练题与两类未见题均缺少相应收益。正式结论保持 `STOP_CLOSED`，公开 287+4 与 112 候选池保持未测。[训练集复算](train-performance.json) · [正式结论](../resume/run/REPORT.md) · [主控验收](../../../analysis/judge-direct-verifiable-20261204/OUTCOME.md)",'',
    '## 1　训练过的程序对学到了多少','',
    f"在 1,536 个训练方向上，用第 1277 步适配器重新贪心生成首个自然 Score，并从该数字前的六档 logits 重算连续效用。原 Qwen-D 使用同一物理包的归档前缀回执。两变体的候选正文和槽位相同，题面改变后正确槽位翻转。双变体均严格排对才计一源，缺读或连续分数精确相等均计错。末步单视图 **{t['all']['correct']}/768**，原模型 **{r['all']['correct']}/768**。训练源上改对 {cmp['gained']}、改错 {cmp['lost']}，净增 {cmp['net']} 源，配对双对率变化 {cmp['source_difference']*100:+.1f} 个百分点，95% 区间 {ci(cmp['source_CI'])}。区间按家族×文体分层，对完整源重采样 4,000 次。[训练集逐视图](train-terminal-views.json) · [比较与分母](train-performance.json)",'',
    '双对率以题源为分母，视图率以原题与翻转题合计为分母。训练与未见使用各自的六个家族。','',
    '| 数据 | 家族 | 原 Qwen-D 双对 | 末步双对 | 原 Qwen-D 视图 | 末步视图 |','|---|---|---:|---:|---:|---:|')
    def rate(row, successes, total):
        a,n = row[successes],row[total]
        return f"{a}/{n}（{100*a/n:.1f}%）"
    for split,raw,last,names in [
        ('训练',r,t,['both','priority','schema','balance','column','crates']),
        ('未见',b,h,['checksum','majority','xor','halfstock','join','sheets'])]:
        for name in names+['全部']:
            x,y=(raw['all'],last['all']) if name=='全部' else (raw['by_family'][name],last['by_family'][name])
            put('| '+' | '.join([split,name,rate(x,'both','sources'),rate(y,'both','sources'),rate(x,'correct','views'),rate(y,'correct','views')])+' |')
    put('')
    for typ,label in [('discrete','离散标签'),('numeric','数值答案')]:
        x=r['by_type'][typ];y=t['by_type'][typ];xx=b['by_type'][typ];yy=h['by_type'][typ]
        put(f"- **{label}。** 训练源双对由 {x['both']}/{x['sources']} 变为 {y['both']}/{y['sources']}；未见源由 {xx['both']}/{xx['sources']} 变为 {yy['both']}/{yy['sources']}。".replace('；','，'))
    put('','这里直接测到了同一训练题的再评分与六个新家族的表现。留出集同时换了运算或规则、措辞和部分标签词，训练题上的增益可以包含题例记忆和模板学习；目前不能单独识别是哪种改变导致迁移损失。'.replace('；','。')+'[训练族分解](train-performance.json) · [未见族分解](held-errors.json) · [题面与候选生成规则](../src/panel.py)','',
    '## 2　学习过程与损失开始下降的位置','',
    '下表使用归档回执的**更新前、未乘任务系数的每事件损失**。人票和程序 BT 均独立以 softplus(落选项效用 − 偏好项效用) 重算。人票仅计原位 mask 保留项。每条对话 KL 先在该轨迹的实际 token 上取均值，数字后 KL 每锚仅一行。程序按事件 1–384 / 385–768 划半，其余按优化器步 1–638 / 639–1277 划半。每个回执 SHA 已同正式逐步审计核对。[事件级 CSV](loss-events.csv) · [全程损失复算](losses.json) · [正式步审计](../resume/run/checks/step-audit.json)','',
    '| 流 | 前半段事件数 | 前半均值 | 后半段事件数 | 后半均值 |','|---|---:|---:|---:|---:|')
    for k,label in [('program','程序 BT'),('human','人票 BT'),('dialogue','对话 KL'),('score','数字后 KL')]:
        a,c=(loss['halves'][k][v] for v in ('first','last'));put(f"| {label} | {a['n']} | {a['mean']:.5f} | {c['n']} | {c['mean']:.5f} |")
    put('','![四路更新前损失，各自纵轴，12 个不重叠窗口](loss-curves.svg)','',
    '程序事件每 64 个取一窗。12 窗均值依次为 '+ '、'.join(fmt(a['mean']) for a in loss['program_64event_bins'])+'。按前向前写定的“两窗连续低于首窗”描述规则，第一次是**第 65–128 个程序事件**，起点为第 108 个优化器步，第三窗再次下降。只能定位到窗口，无法识别某个单步发生突变。后续存在反弹。[冻结口径](plan.json) · [窗口结果](losses.json)','',
    '前后半段程序 BT 相差 −0.150，按源分家族 bootstrap 的 95% 区间为 [−0.205, −0.095]。把每个事件减去原 Qwen 在同一对上的 BT 后，前后差仍为 −0.123，区间 [−0.172, −0.074]。六家族等权的前后均值也从 0.523 降至 0.410。训练顺序变化与事件难度都影响曲线，但单靠后半碰巧更容易无法解释全部下降。[同题基线与区间](losses.json)','',
    '| 程序家族 | 前半 n / 损失 | 后半 n / 损失 | 全程更新前单视图排对 | 末步重读同批视图排对 |','|---|---:|---:|---:|---:|')
    for fam,row in loss['families'].items():
        a,c=(row['global_event_half'][v] for v in ('first','last'));oo=train['online_vs_terminal'][fam]
        put(f"| {fam} | {a['n']} / {a['mean']:.3f} | {c['n']} / {c['mean']:.3f} | {oo['online_preupdate_correct']}/128 | {oo['terminal_fresh_correct']}/128 |")
    put('','人票后半排对 1,907/2,555，前半 1,858/2,550。程序对排对从 253/384 升至 280/384。程序损失降得最多的是 both、priority、schema，balance 反而上升。人票和两路 KL 使用各自的数据。按同一步出现的程序家族分账可见[同步事件表](coincident-losses.csv)，该标签只表示同一步共现。KL 的大小说明所测锚点的分布漂移程度，不能代替生成保持测量。更新前训练回执沿用 raw 缓存的前缀。末步自行生成的首 Score 数字前 token 在 1,536/1,536 个训练方向上与该缓存完全相同，最低六档概率质量为 0.999906。末步有两视图因精确同分计错，均出现在 column。训练损失与末步评分的权重时刻仍然不同。[逐位前缀与同分核验](train-readout-audit.json) · [逐家族曲线](family-curves.svg) · [各家族每 16 次暴露的均值与步号](family-curves.csv) · [分流统计](losses.json) · [同题末步对照](train-performance.json)','',
    '## 3　未见错误集中在哪里','',
    '六个家族见第 1 节。join 的末步双对为 13/32，majority 为 1/32，xor 从原模型的 11/32 降至 5/32。checksum 从 4/32 升至 8/32。以下为同样的「源 · 视图」口径。[全部切片和逐视图原数](held-errors.json)','',
    '| 切片 | 原 Qwen-D | 末步 |','|---|---:|---:|')
    for dim,keys in [('by_style',['short','dual_front','dual_back','natural_cot']),('by_type',['numeric','discrete']),('numeric_delta',['delta=1','delta=2–10','delta>=11'])]:
        for k in keys:put(f"| {k} | {result(b[dim][k])} | {result(h[dim][k])} |")
    put('','数值差取两个候选所主张整数之差的绝对值。差 ≥11 的 36 个源中，32 个属于 join，末步 13 个双对也全部来自 join；差为 1 的 33 源中，32 个属于 sheets。跨家族的总表不能识别独立的“差越大越容易”效应。'.replace('；','。')+'[家族内数值差](held-errors.json)','',
    '**两极化与正确率要分开看。** 末步 0 分 355/768、5 分 145/768，合计 500/768，原模型仅 5/768 个端点。正确候选拿 0 分 161/384，错误候选拿 5 分 57/384。若用主控报告对应的上中位数，绝对分差 raw/Cal/末步为 0.142/0.034/0.782；若用中间两项均值，为 0.1413/0.0332/0.7775。末步**有符号**真减假分差的标准中位数仅 +0.0030，原模型为 +0.0342。'.replace('；','。')+'[中位数口径](flip-decomposition.json) · [按真假拆出的数字分布](held-errors.json)','',
    '| 单视图绝对连续分差 | 原 Qwen-D 排对 | 末步排对 |','|---|---:|---:|')
    for k in ['<0.1','0.1–<1','1–<3','3–5']:
        put(f"| {k} | {count(b['abs_margin_bins'][k]) if k in b['abs_margin_bins'] else '—（0 例）'} | {count(h['abs_margin_bins'][k])} |")
    put('','末步在最大分差档排对 48/66，有判别信号，也有 18 个大分差错排。同一对若给出相反端点 0/5，排对 43/58；两边都给 0 时只有 65/125。全体视图相对 raw 改对 45、改错 63。高分差局部有用，扩大绝对分差没有改善总体方向。按两个变体都正确计源，末步相对 raw 改对 11 源、改错 23 源，事后双侧精确 McNemar p=0.058。远低于 168/192 的绝对门与能否显著差于原模型是两个问题。'.replace('；','。')+'[端点组合](held-errors.json) · [逐题转移](flip-decomposition.json)','',
    '**同源翻转提供了更直接的定位。** 令两变体的真减假分差为 m₀、m₁。同一候选在两题中一真一假，故 (m₀+m₁)/2 是与真值翻转对齐的分量，(m₀−m₁)/2 是始终偏向同一候选的分量。两者绝对值中位数 raw 为 0.053/0.156，末步为 0.172/0.903。末步有 149/192 源在题面翻转后仍偏向同一候选，只对一题，32 源双对、11 源双错；raw 对应 143、44、5。这个分解描述输出怎样变化，不能证明模型内部使用了哪条规则。'.replace('；','。')+'[源级分解](flip-decomposition.json)','',
    '| 表面特征 | 原 Qwen-D | 末步 | 对解释的约束 |','|---|---:|---:|---|',
    '| 选更大数值 | 115/192 | 113/192 | 真值更大、比假值小各 96 视图，末步分别对 65、48。该偏向原模型已有。 |',
    '| 双值正文中选先列出的选项 | 82/192 | 74/192 | 真值先列、后列各 96 视图，末步分别对 40、62。 |',
    '| 选归档槽位 0 | 199/384 | 199/384 | 两候选独立评分，槽号未呈现给判官。 |',
    '| 选字符更长者 | 无可比较对 | 无可比较对 | 384/384 视图两候选等字符长。 |',
    '| 在 token 长度不等时选较长者 | 16/48 | 37/48 | 全部 48 例均为 Teal 比 Jade 多一个 token；长度和词身份完全共变。 |'.replace('；','，'),'',
    '四种离散真值各有 48 个视图。原 Qwen-D→末步，Jade 排对 35→20，Teal 16→32，Mint 33→14，Lime 30→34，偏向随标签词而异。独立于题面的固定候选规则在每个源上至多对 1/2 个视图，无法解释双对。选项位置、词身份与数值偏向可以解释部分稳定偏好，现有数据不能把它们各自的因果贡献拆开。[表面特征及条件分母](held-errors.json) · [长度与词身份核验](flip-decomposition.json)','',
    '## 4　中途是否曾经排得更准','')
    stats=trajectory['step_stats'];paired=trajectory['earlier_minus_terminal']
    put('在任何新增前向前，每个未见家族×文体格固定选 SHA-256 排序前两源，共 48 源、96 视图、192 方向。四个中途点事前写定，步 0 和 1277 复用同子集归档。此包来自已经揭盲的旧开发结果，独立的是抽样规则和此次诊断执行。[带源 ID、排序盐和适配器哈希的冻结清单](plan.json)','',
    '| 步 | 双对 / 48 源 | 单视图排对 / 96 | 相比末步多对源 / 少对源 | 源级差值 95% 区间 | Holm p |','|---:|---:|---:|---:|---:|---:|')
    for st in ['0','256','512','768','1024','1277']:
        m=stats[st]['all'];v=paired.get(st)
        put(f"| {st} | {m['both']} | {m['correct']} | "+(f"{v['gained']} / {v['lost']} | {ci(v['source_CI'])} | {v['holm_p']:.3f} |" if v else '— | — | — |'))
    return L

def finish():
    lines=make()
    tr=read(P/'trajectory.json')
    audit=read(P/'verification.json')
    assert audit['old_route']=='STOP_CLOSED' and audit['completed_unique']==2304 and audit['technical_controls']==12
    stats=tr['step_stats']
    comparisons=tr['earlier_minus_terminal']
    final=stats['1277']['all']['both']
    above=[(int(st),stats[st]['all']['both']) for st in comparisons if stats[st]['all']['both']>final]
    above.sort()
    significant=[st for st,_ in above if comparisons[str(st)]['holm_p']<.05]
    if above:
        detail='按点估计，中途高于末步的有'+ '、'.join(f'步 {st}（{n}/48）' for st,n in above)+f'，末步为 {final}/48。'
    else:
        detail=f'这四个中间检查点的双对数均未高于末步的 {final}/48。'
    if significant:
        interpretation='经四次配对比较校正后，较高的点中仍有 '+ '、'.join(str(i) for i in significant)+' 达到双侧 .05。'
    else:
        interpretation='四次比较经 Holm 校正，没有一个中间点显示出相对末步的显著优势。'
    book=audit['leases']
    good=[x for x in book if x['exit']==0]
    foreign=[x for x in book if 'foreign' in (x['error'] or '')]
    hours=audit['gpu_seconds']/3600
    assert len(good)==6 and all(x['uuid']=='GPU-c8f9545e-87cc-19cd-973c-eb0515e149e0' for x in good)
    lines.extend(['',detail+interpretation+'每格只有两源，区间用于说明这批源上差异的精度。48 源和四个中间点无法排除其余 144 源或未保存步上的不同走势，表中任一步均不构成替代末步的依据。[逐源轨迹、配对差与区间](trajectory.json)','',
    '## 5　复算与资源','',
    f'本次新增 {audit["completed_unique"]:,} 个诊断方向和 {audit["technical_controls"]} 次技术对照。末步两个分片各将两个对照同原始全词表 logits 逐位比对，四个中间点各重复两个方向。CPU 第二实现从浮点 logits 重取贪心 token、首自然 Score 位置、六档概率、总质量和效用，依照原槽位与真值归并。原正式入口的 {audit["original_formal_files"]} 个文件、交付清单中的正式证据和冻结适配器哈希复核通过。[原始全词表和回执](receipts/) · [各分片复核](verified/) · [独立复算与原文件完整性](verification.json) · [复算代码](src/check_diagnostics.py)','',
    f'事前估计 0.8–1.3 A800 卡时。实际新增租用 **{audit["gpu_seconds"]:,.1f} 卡秒（{hours:.3f} A800 卡时）**，含装载、退出和 {len(foreign)} 条遇外来进程主动释放的短租约（合计 {sum(x["seconds"] for x in foreign):.1f} 卡秒）。六个完整分片均在同一物理 UUID 上串行完成。每次启动前核查进程、显存与利用率。本轮梯度更新 0 次，外部 API 0 次。正式 287+4、112 池、HH 与 TSR 结果均保持未测。[含 UUID、命令、开始结束时间的逐次租约](logs/) · [卡秒合计](verification.json) · [原正式路由](../resume/run/route.json)','',
    '在本报告所在目录重验新增的全部原始分数、源级计数和正式证据哈希，可执行下列 CPU 命令。原训练的 1,277 份逐步回执另由 [losses.py](src/losses.py) 核验。','',
    '```bash', 'CUDA_VISIBLE_DEVICES= HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 ../../judge-stage1-20261119/rebuild/env/bin/python -IB src/check_diagnostics.py','```','',
    '## 三个假设各能解释什么','',
    '| 假设 | 支持证据 | 反对证据与判断 |',
    '|---|---|---|',
    '| 信号太弱，没学会 | 数值训练题双对从 26/192 到 23/192，单视图从 207/384 到 208/384。balance 的程序 BT 前后半段由 0.747 升到 0.783。 | 离散训练题双对从 80/192 到 185/192，程序 BT 总体由 0.537 降到 0.387。整组监督足以改变离散判断。数值侧缺少可测收益，现有观测无法把难度、权重、数据或表示中的哪一项认作原因。[训练复算](train-performance.json) · [事件损失](losses.json) |',
    '| 学会了训练家族，但不迁移 | 末步在同一批离散训练题双对 185/192（96.4%），在新离散家族仅 14/96（14.6%），原模型在新家族为 21/96。 | 数值训练题本身仅 23/192。训练题复现也不能证明模型能解训练家族的新样本，未见 checksum 反有 4/32→8/32 的局部提升。证据最强的是离散训练题的增益没有迁移到整体新离散包。[逐族训练与留出](train-performance.json) · [未见族明细](held-errors.json) |',
    '| 学成了极端打分而没有判别力 | 未见候选有 500/768 个端点，149/192 源在题面翻转后仍选同一候选，双对由原模型 44/192 降至 32/192。绝对分差上中位数从 0.142 增至 0.782。 | 一端 0、一端 5 时仍排对 43/58，且训练离散视图排对 377/384。两极化与固定候选偏好共同出现，不能推断两极化导致误判或所有条件都丧失分辨力。结论限于本次共享适配器、D 读出和已测题包。[端点切片](held-errors.json) · [翻转分解](flip-decomposition.json) · [训练集](train-performance.json) |',''])
    (P/'REPORT.md').write_text('\n'.join(lines))
if __name__=='__main__':
    finish()
