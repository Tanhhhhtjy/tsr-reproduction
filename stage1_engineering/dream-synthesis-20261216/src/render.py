"""Self-contained accessible data view. All charts are HTML/CSS. No JS or requests."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
d=read(R/'summary.json')
f=d['finite'];c=d['classification'];p=d['paired'];n=d['original_pairs']['all'];g=d['bridge']['groups']
def num(x):return str(int(x))if x==int(x)else f'{x:.2f}'
buckets=[
 ('chosen','合格，且原规则选中','var(--sea)'),
 ('missed','另有合格满分稿，选漏','var(--rust)'),
 ('lower','合格稿只有 4 分','var(--gold)'),
 ('unresolved','没有双认可，仍有未决','var(--lilac)'),
 ('all_no','全部可用答案双否','var(--slate)')]
style="""
:root{--ink:#1b2c36;--sea:#09675a;--mint:#d6ece6;--rust:#ae4329;--gold:#d6a326;--slate:#596c7a;--lilac:#9b83bd;--rule:#d4deda;--paper:#f7f7f2;--muted:#425967}
*{box-sizing:border-box}body{background:var(--paper);color:var(--ink);margin:0 auto;font:16px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}main{width:min(1040px,92%);margin:auto}header{border-top:6px solid var(--sea);padding:38px 0 24px}h1,h2,h3,p,ul{margin:0}h1{font-size:clamp(30px,4.6vw,52px);line-height:1.22;font-weight:760;margin:14px 0 18px;letter-spacing:-.025em}h2{font-size:clamp(22px,2.7vw,29px);line-height:1.38;margin:6px 0 12px}h3{font-size:19px;line-height:1.45;margin:0 0 8px}a{color:var(--sea);text-decoration-thickness:1px;text-underline-offset:3px}a:hover{text-decoration-thickness:2px}nav,footer{display:flex;gap:12px 21px;flex-wrap:wrap}nav{margin-top:18px}footer{padding:22px 0 55px}small,.meta,summary,footer,nav{font-size:14px;line-height:1.7;color:var(--muted)}.eyebrow{font:700 13px/1.5 ui-monospace,monospace;letter-spacing:.09em;color:var(--sea)}.lead{font-size:19px;max-width:46em}
section{border-top:1px solid var(--rule);padding:28px 0 33px;scroll-margin-top:6px}.split{display:grid;grid-template-columns:1fr 1fr;align-items:start;gap:23px;margin:16px 0}.paper,.viz{background:#fff;border:1px solid var(--rule);border-radius:12px;padding:22px}.paper{height:100%}.viz{margin:16px 0}.legend{list-style:none;padding:0;margin:0}.legend li{display:grid;grid-template-columns:15px 1fr auto;gap:10px;align-items:center;margin:7px 0;border-bottom:1px solid #edf0ed;padding-bottom:3px}.legend em{font-style:normal;font-weight:700}.sw{display:inline-block;height:13px;width:13px;border-radius:4px}.grid{display:grid;grid-template-columns:repeat(14,minmax(0,1fr));gap:5px;margin:12px 0}.grid i{width:100%;aspect-ratio:1;border-radius:24%}.callout{background:#e5efe9;border-left:4px solid var(--sea);padding:14px 18px;margin:14px 0 0}.big{font-size:34px;line-height:1.22;display:block;color:var(--sea);margin-bottom:9px;font-weight:750}.neg{color:var(--rust)}p+p{margin-top:11px}.meta{display:block;margin:10px 0 0}.tight{padding:6px 0}fieldset{padding:0;border:0;min-width:0;margin:0}legend{width:100%;margin-bottom:10px;font-weight:650;padding:0}.switch{display:flex;flex-wrap:wrap;gap:6px}.switch input{position:absolute;opacity:0;width:1px;height:1px}.switch label{cursor:pointer;font-weight:650;text-align:center;background:#f2f5f3;color:var(--ink);border-radius:6px;min-width:38px;border:1px solid var(--rule);padding:6px 11px;flex-grow:1}.switch input:checked + label{background:var(--sea);color:white;border-color:var(--sea)}.switch input:focus-visible+label{outline:3px solid #ae4329;outline-offset:2px}.card{display:none;width:100%;margin-top:18px}.bar{display:grid;grid-template-columns:172px 1fr 54px;align-items:center;gap:12px;padding:7px 0}.bar strong{text-align:right}.track{height:16px;background:#e9eeed;border-radius:3px;overflow:hidden}.fill{height:100%;background:var(--sea)}.table{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px;white-space:nowrap;margin:9px 0 12px}th,td{text-align:right;padding:8px 10px;border-bottom:1px solid var(--rule)}th{font-weight:600;color:var(--muted)}tr>*:first-child{text-align:left}tbody tr:last-child>*{border-bottom:0}tbody tr:hover{background:#f5f7f5}summary{cursor:pointer;color:var(--sea)}details{margin-top:14px}.band{display:flex;min-height:50px;color:white;border-radius:8px;overflow:hidden;font-weight:bold;margin:16px 0}.band div{display:grid;place-content:center;text-align:center;white-space:nowrap}.band small{color:white;font-weight:normal}.muted{color:var(--muted)}.n{font-size:14px;color:var(--sea);font-weight:bold}.note{font-size:14px;line-height:1.75;color:var(--muted);padding-top:14px}
@media(max-width:690px){.split{grid-template-columns:1fr;gap:10px}.paper,.viz{padding:16px}.grid{gap:4px}.bar{grid-template-columns:116px 1fr 46px;gap:6px;font-size:13px}.bar span{line-height:1.4}.band{font-size:14px}.band small{font-size:11px}.switch label{font-size:14px;padding:8px;min-width:32px}header{padding-top:22px}.lead{font-size:17px}body{font-size:15px}th,td{padding:7px 8px;font-size:14px}}
@media print{body{background:white;color:black;font-size:11pt}main{width:100%}.switch>label,nav,footer{display:none}section,.paper,.viz,table,tr{break-inside:avoid}.card{margin-top:0}.sw,.grid,.band,.fill,.track{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
"""
dots=''.join(f'<i data-state="{k}" style="background:{color}"></i>'*c[k]for k,name,color in buckets)
legend=''.join(f'<li><span class="sw" style="background:{color}"></span><span>{label}</span><em>{c[k]}</em></li>'for k,label,color in buckets)
switch='';cards='';lines=''
for z in f:
 k=z['k'];style+=f'#q{k}:checked ~ #card{k}{{display:block}}\n'
 checked=' checked'if k==7 else''
 switch+=f'<input type="radio" id="q{k}" name="budget" value="{k}" aria-label="每题 {k} 份" aria-controls="card{k}"{checked}><label for="q{k}">{k}</label>'
 rows=''
 for metric,title,color in [('any','至少一份合格','var(--sea)'),('five','合格且原评满分','var(--slate)'),('first','原顺序选中合格稿','var(--rust)'),('uniform','满分稿随机选中','var(--lilac)')]:
  rows+=f'<div class="bar" data-measure="{metric}"><span>{title}</span><div class="track"><div class="fill" style="width:{100*z[metric]/140:.6f}%;background:{color}"></div></div><strong>{num(z[metric])}</strong></div>'
 cards+=f'<div id="card{k}" class="card"><h3>每题 {k} 份 · 140 道中覆盖的题数</h3>{rows}<p class="meta">有合格满分稿却选漏的题数为 {num(z["five"]-z["first"])}。有两份或更多合规满分稿的题数为 {num(z["ties"])}。</p></div>'
 lines+='<tr>'+''.join('<td>'+num(z[x])+'</td>'for x in ['k','any','five','first','uniform'])+'</tr>'
cohorts=''
for name,caption in [('supported','正例合格且胜出'),('reversed','两票更喜欢负例'),('rest','其他情形'),('total','共同样本')]:
 r=g['all_'+name];x=r['6'];s=x['opportunities']
 cohorts+=f'<tr><td>{caption}</td><td>{r["n"]}</td><td>{x["H"]}/{s}</td><td>{x["B"]}/{s}</td><td>{x["mean_delta_pp"]:+.2f}</td></tr>'
theme=f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>多答几次，能挑出好答案吗？ · TSR 开发核查</title><style>{style}</style></head>
<body><main>
<header><div class="eyebrow">TSR　/　DREAM × PAST　/　2026.12.16</div>
<h1>多答几次，能挑出好答案吗？</h1>
<p class="lead">在 140 道发生满分换稿的开发题里，现有答案能覆盖 <strong>85 道</strong>。原规则选出的答案中，<strong>42 道</strong>获得两位审者认可。写得出和选得中之间，差了 43 道。</p>
<p class="meta">Llama 3.1 8B 同协议重建链。合格指两个独立的同家族 AI 审读会话各自看一份答案，都认为它值得模仿。开发题参与过训练，没有人类独立确认。</p>
<nav><a href="#inventory">答卷去向</a><a href="#curve">试换作答次数</a><a href="#pairing">偏好对</a><a href="#update">更新分解</a><a href="#new">剩余答卷</a></nav></header>
<section id="inventory"><span class="n">01　候选池</span><h2>43 道有好稿却没选到，其中 41 道卡在同分</h2>
<div class="split">
<div class="paper"><h3>一格一道题</h3><div class="grid" aria-label="140 道按结果分类，下方或右侧列明各类数量" role="img">{dots}</div><small>每题两代各答七次。超长或与负例相同也会消耗一次机会。</small></div>
<div class="paper"><ul class="legend">{legend}</ul><p class="meta">取原判官给满分的第一份可用稿，临时模型优先。45 道全否中，19 道连 14 份都完整可用，仍无一通过。</p></div>
</div>
<div class="callout"><b>替代稿经得住直接比较吗？</b> 在 41 道漏选题中，从事先获认可的稿里选长度最接近的一份。新一轮匿名盲比在 39 道上支持替代稿，其中 27 道替代稿不更长。这是在知道单答评价后查找替代稿，模型自己还做不到这个选择。</div>
</section>
<section id="curve"><span class="n">02　等额与加量</span><h2>增加作答机会，合格稿增多，选中数很快趋平</h2>
<p>两代各七答的覆盖为 78 道和 74 道。给两代合计七次、各取三四份，期望覆盖 78.05 道。相对当前模型只多 0.05 道，配对区间包含零。</p>
<div class="viz"><fieldset><legend>切换每道题可用的作答次数</legend><div class="switch">{switch}{cards}</div></fieldset>
<p class="note">从实际七加七个槽位等额、无放回抽取。奇数时两种分配等权。只对合规 5 分稿按临时模型优先和原顺序选择，无此稿算未命中。小数是穷举后的期望。14 份时全部可见。图中随机一项是均匀抽取合规满分槽位的期望。</p>
<details><summary>展开每种预算的精确枚举结果，显示到小数点后两位</summary><div class="table"><table><thead><tr><th>份数</th><th>合格</th><th>合格满分</th><th>原顺序</th><th>随机</th></tr></thead><tbody>{lines}</tbody></table></div></details></div>
<p class="meta">七变十四时，合格稿覆盖增 6.95 道，原顺序选中反降约 0.77 道。这组历史稿没有提供同一模型独答十四次的对照。</p></section>
<section id="pairing"><span class="n">03　正例和负例</span><h2>比另一份回答强，也可能不值得学</h2>
<div class="split"><div class="paper"><span class="big">40 / 78</span><p>在临时模型入选稿胜过固定负例的 78 道里，40 份入选稿被单答审读双双否定。31 份双认可，另 7 份未定。</p></div>
<div class="paper"><span class="big">31 / 40</span><p>在能复查负例的 40 道漏选题里，31 份替代稿既胜过原入选稿又胜过负例。其中 9 份对负例只略胜。没有证据表明略胜就是最佳训练难度。</p></div></div>
<p>140 道中 1 道原负例不可审，后面的比较统一限于 139 道。原标签中的正例是当前模型选出的稿，临时更新完成以后产生的入选稿属于下一环节。</p></section>
<section id="update"><span class="n">04　训练目标</span><h2>原训练标签更受偏好，方向却未必对</h2>
<p>139 对中有 134 对，更新后正例相对负例的概率比上升。其中 128 对连正例原文的概率也降低了，只是负例降得更多。</p>
<div class="viz"><h3>134 对沿原标签拉开的题，盲审怎么看？</h3>
<div class="table"><table><thead><tr><th>正例单独看</th><th>正例胜</th><th>负例胜</th><th>其余</th></tr></thead>
<tbody><tr><td>双认可</td><td><strong>28</strong></td><td>2</td><td>13</td></tr><tr><td>双否定</td><td>41</td><td>28</td><td>17</td></tr><tr><td>未定</td><td>3</td><td>2</td><td>0</td></tr><tr><td>合计</td><td>72</td><td><strong class="neg">32</strong></td><td>30</td></tr></tbody></table></div>
<small>“其余”含平局、分歧和无法判断。全部 139 对中有 34 对两票认为负例更好，32 对仍把训练标签的方向拉得更开。</small></div>
<div class="viz"><h3>偏好差增量来自哪里？</h3>
<div class="band"><div style="width:73.03%;background:var(--sea)">+44.89 <small>正文与首次结束</small></div><div style="width:26.97%;background:var(--rust)">+16.58 <small>结束之后</small></div></div>
<p class="meta">每题对数概率比变化的平均值共 +61.48，分项舍入。训练还计入换行和第二个结束符。首次停止以后的部分占 26.97%。拿掉这段重读，仍有 125 对沿标签方向增大。这里比较同一批既有权重的记分边界，不能推断删除训练位置的收益。</p></div>
</section>
<section id="new"><span class="n">05　同题追踪</span><h2>其他六次尝试有没有一起变好？</h2>
<p>每题剔除两代各自入选稿所在的一次。两代各保留六次，先前如何打分、该答卷是否合规都不改变分母。</p>
<div class="viz"><div class="table"><table><thead><tr><th>原训练对</th><th>题数</th><th>当前模型合格</th><th>临时模型合格</th><th>差值，百分点</th></tr></thead><tbody>{cohorts}</tbody></table></div>
<small>按题重抽样，不能把每条回答当作独立的题。只分析之前的开发题。</small></div>
<div class="callout"><b>不能推出错标签更有效。</b> 前两组原本合格率相差近 42 个百分点。不同起点、按旧稿表现分组、负例来源、超长与重复都会影响变化。最能减少这种混淆的对照，是在看到任何答案前选好新题，再给两个固定模型各七次机会。</div></section>
<footer><a href="REPORT.md">工程报告</a><a href="checks/finite.csv">预算明细</a><a href="checks/bridge.csv">分层结果</a><a href="summary.json">可复算数据</a><a href="../../analysis/dream-synthesis-20261216/OUTCOME.md">决策记录</a></footer>
</main></body></html>'''
file=R/'index.html';content=(theme+'\n').encode()
if file.exists():assert file.read_bytes()==content
else:file.write_bytes(content)
print(len(content),'bytes',sha(file))

