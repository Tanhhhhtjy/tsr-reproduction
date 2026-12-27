"""Self-contained overview. All card counts are drawn from pinned ledgers."""
from pathlib import Path
import os,sys,html,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from link import *
num=json.loads((R/'summary.json').read_bytes())['summary']
resources=json.loads((R/'resource-ledger.json').read_bytes())
p=num['prose'];a=num['origin'];c=num['orders'];f=num['population'];u=num['loss'];e=num['earlier'];o=num['signal'];v=num['solve'];z=num['difference']
def href(m,caption,s='REPORT.md'):
 ref=os.path.relpath(paths[m]/s,R);assert (R/ref).exists();return f'<a href="{ref}">{caption} ↗</a>'
def chart(title,value,n,highlight=False):
 assert 0<=value<=n
 return f'<div class="chart"><span>{title}</span><span class="rail"><span class="bar {"accent"if highlight else ""}" style="width:{100*value/n:.5f}%"></span></span><strong>{value:g} / {n:g}</strong></div>'
state={'STOP_INSTRUMENT':'读数有效性没过线','STOP_PROSE':'加上解释后未通过','REVIEW_ONLY':'通过受控题，尚待评估真实答卷'}[num['route']]
html0='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>模型能给自己选出好答案吗</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#faf9f5;color:#162d38;font:17px/1.68 system-ui,"Noto Sans CJK SC",sans-serif;font-variant-numeric:tabular-nums}main{max-width:1064px;margin:auto;padding:26px 5vw 68px}h1,h2,h3{margin:.45em 0;line-height:1.4}h1{font-size:clamp(32px,5vw,55px);font-weight:800;letter-spacing:-.04em}h2{font-size:clamp(21px,3vw,29px);letter-spacing:-.02em}h3{font-size:20px}p{margin:.65em 0}a{color:#086865;text-decoration-thickness:1px;text-underline-offset:4px}nav{display:flex;gap:12px;flex-wrap:wrap;padding:.6em 0;font-size:14px}header{display:flex;justify-content:space-between;border-bottom:2px solid #163649;letter-spacing:.07em;font-size:14px;padding-bottom:9px}small,figcaption,footer{color:#4e626d;font-size:14px}section{margin-top:32px;border-top:1px solid #a0adb0;padding:12px 0 0}
.tag{display:inline-block;padding:0 10px 0 0;font-family:ui-monospace,monospace;color:#8f4522}.intro{max-width:51em}.takeaway{background:#173947;color:#fafffe;padding:24px;border-radius:10px;margin:20px 0}.takeaway small{color:#b0d9d3}.takeaway p{margin:6px 0}.cols{display:grid;grid-template-columns:1fr 1fr;gap:15px;margin:16px 0}.card{background:white;border:1px solid #d9dedc;padding:15px 19px;border-radius:8px;overflow-wrap:anywhere}.card strong.big{font-size:32px;font-weight:650;color:#165f63}.chart{display:grid;grid-template-columns:118px 1fr 89px;gap:10px;align-items:center;margin:11px 0;font-size:15px}.chart strong{text-align:right}.rail{height:15px;background:#eef1ef;border-radius:3px}.bar{height:100%;display:block;background:#59727d;border-radius:3px}.accent{background:#067169}table{margin:1em 0;border-collapse:collapse;width:100%}th,td{text-align:right;border-bottom:1px solid #d3dcd9;padding:8px 6px}th:first-child,td:first-child{text-align:left}th{font-size:14px;color:#495d68}tr.focus{background:#deece7;color:#044c48}details{padding:12px 0;border-top:1px dotted #b6bec0}summary{cursor:pointer;color:#115e61}footer{margin-top:30px;border-top:1px solid #97a5ab;padding-top:12px}.badge{padding:1px 7px;border-radius:4px;background:#ede4d4;color:#683b1a;font-size:15px}section:target h2{color:#156356}
@media(max-width:720px){body{font-size:16px}main{padding:20px 14px 60px}header{font-size:12px}.cols{grid-template-columns:1fr}.takeaway{padding:17px}.card{padding:11px 13px}.chart{grid-template-columns:92px 1fr 72px;font-size:14px;gap:6px}th,td{padding:7px 3px}th{font-size:13px}}@media print{nav{display:none}section,.card{break-inside:avoid}body{font-size:13px}.takeaway{color:black;background:white;border:1px solid gray}.takeaway small{color:#333}}
</style></head><body><main><header><span>TSR　·　研究记录</span><span>2026 年 12 月 27 日</span></header>
<h1>模型能给自己选出好答案吗？</h1>
<p class="intro">模型写几份解答，挑一份学习，再挑一份当反例。我们检验两个想法。Dream 让临时多学一步的模型也写稿，Past 让更早的模型提供反例。两者都需要先分清谁写得更好。</p>
<nav><a href="#supply">有多少好稿</a><a href="#read">能不能认出来</a><a href="#risk">会不会压错稿</a><a href="#score">训练数字可信吗</a></nav>'''
html0+=f'''<div class="takeaway"><small>本轮最值得记住的两件事</small>
<p>① 临时模型能补上一些好稿。但当它写得更差时，按“临时学习后更容易写出”挑稿，仍有 {a["conflict"]:.1%} 的机会偏向它。</p>
<p>② 让模型实际能写出的每个答案的概率都保持不变，只换它停笔后两个位置的读数，训练损失仍可从 {u["base"]:.3f} 降至 {u["just_tail"]:.3f}。</p></div>
<section id="supply"><h2><span class="tag">01</span>写出了好稿，却不一定选得到</h2>
<p>旧开发题共 {e["n"]} 道。两名独立 AI 审者都认为整份答卷合格，才记一份好稿。下面只计有成功的题数。</p><div class="cols">'''
for title,vals in [('至少写出一份',[e['H_available'],e['T_available'],e['cover14']]),('最终交稿合格',[e['S_H'],e['S_B'],e['S14']])]:
 html0+=f'<div class="card"><h3>{title}</h3>'+''.join(chart(w,i,e['n'],idx==2)for idx,(w,i)in enumerate(zip(['本代 7 份','临时 7 份','合计 14 份'],vals)))+'</div>'
html0+=f'''</div><p>合在一起时，{e["cover14"]-e["S14"]} 题有好稿却没挑中。临时模型独自补上的 {e["cover14"]-e["H_available"]} 题，原规则只挑中 {e["T_only_selected"]} 题。14 次和 7 次的开销不同，不能把差距全部记在临时学习名下。</p>
<small>{href('review','旧开发题基线','../../analysis/dream-review-20261224/INDEX.md')}</small>
<div class="card"><h3>换一个角度，模型更容易认出作者还是好坏？</h3>
<p>{a["n"]} 道题上，本代和临时模型各有获认可和遭否定的稿。排除原来直接拿去训练的稿，查每份稿开头 32 个词元在更新后变得有多容易写出来。</p>
<strong class="big">{a["S"]:.1%}</strong>　同等质量下区分来源　　<strong class="big">{a["Q"]:.1%}</strong>　同来源下区分好坏
<p>两者相差 {a["gap"]*100:.1f} 个百分点，按题重抽的 95% 区间为 {a["ci"][0]*100:.1f} 至 {a["ci"][1]*100:.1f}。只能说它在这批题里更能识别来源。{href('origin','展开看交叉对照','index.html')}</p></div></section>
<section id="read"><h2><span class="tag">02</span>只改一个条件，会跟着改选吗？</h2>
<p>同一问题给两版，答案恰好互换。两份候选原文不动。两版都选对才算一组。下面将原模型口头的是非倾向，与它读稿时对其他所有可能首词的反应作比较。新读法以早先 64 组有客观对错的题为参照。</p>
<table><tr><th>两版全对的组数</th><th>原读法</th><th>新读法</th></tr>
<tr><td>发现线索，单个值</td><td>{o["native"]}/64</td><td>{o["similarity"]}/64</td></tr>
<tr><td>另一批，同题短答</td><td>{p["all"]["short"]["native"]}/64</td><td>{p["all"]["short"]["similarity"]}/64</td></tr>
<tr class="focus"><td>另一批，两句答复</td><td>{p["all"]["prose"]["native"]}/64</td><td>{p["all"]["prose"]["similarity"]}/64</td></tr>
<tr><td>其中算术</td><td>{p["math"]["prose"]["native"]}/32</td><td>{p["math"]["prose"]["similarity"]}/32</td></tr>
<tr><td>其中规则</td><td>{p["rule"]["prose"]["native"]}/32</td><td>{p["rule"]["prose"]["similarity"]}/32</td></tr></table>
<p><span class="badge">{state}</span>　新一批的主要比较换好 {z["gain"]} 组，换坏 {z["loss"]} 组。两种写法只改变表达与位置，不能把差别完全归给长短。{href('prose','打开 64 组实例','index.html')}</p>
<details><summary>哪些是事后线索？模型自己到底会不会答？</summary>
<p>第一批原定方法还要减去不看问题时的分数，结果只有 {o["primary"]}/64。无此调整的 {o["similarity"]}/64 是拆分后看到的线索，另起一批才检验。另查第一批同题的独立作答，模型能写对 {v["math"]["end"]}/64 道算术题，核对已有稿则只挑对 {v["math"]["start"]}/64。独答的规则题只有 {v["rule"]["end"]}/64 可从规定位置读到，整项未过格式关。</p>
<p>{href('signal','第一批对照')}　{href('solve','独答原文','index.html')}</p></details></section>
<section id="risk"><h2><span class="tag">03</span>被选作反例的答案，真的比较差吗？</h2>
<p>139 道旧题，每题两份示范先后配同一份反例。两位审者都认为反例更好的情况有 {c["reverse"]} 次，涉及 42 道题。把这些比较暂时藏起来，能从别的证据发现多少次？</p>
<div class="card">{chart("没见反例比较",c["found_when_no_R_comparisons"],c["reverse"])}{chart("允许看另一场",c["found_when_hidden"],c["reverse"],True)}</div>
<p>第一行知道三份稿各自是否合格，也知道两份示范的胜负。第二行还可以知道反例对另一份示范的胜负。只有所有相容顺序都同意才给判断。不能把“示范挑好了”当作反例也选对了。{href('concordance','查看漏掉了什么')}</p></section>
<section id="score"><h2><span class="tag">04</span>模型停笔之后，训练仍在算分</h2>
<p>原生成器收到第一个结束符就停。训练时还会计入一个换行和第二个结束符。三段训练按完整步骤重建的 {f["pairs"]:,} 个配对里，每一对都有这两个多余位置。</p>
<div class="cols"><div class="card"><h3>自然回答分布保持原样</h3><strong class="big">{u["base"]:.3f} → {u["just_tail"]:.3f}</strong><p>只在结束后用临时模型读数。这是构造的反例，不是一次真实更新。</p></div>
<div class="card"><h3>自然回答分布与临时模型相同</h3><strong class="big">{u["live"]:.3f} → {u["full"]:.3f}</strong><p>至首次结束都用临时模型，再换结束后的读数，损失下降幅度就不同了。</p></div></div>
<p>上面只用有完整概率的 139 对旧训练样本。实际模型也改变了正文。换尾部的两个差值不能解读为真实训练的因果贡献。{href('stop-invariance','自己拨动两处开关','index.html')}</p>
<details><summary>改用独立审读意见看，损失说明什么？</summary>
<p>原训练目标平均每题少损失 {u["train"]:.3f}。用另两名 AI 审者的共同意见定向，把所有无共识的题都按对更新最有利的方向计算，仍多损失至少 {-u["bounds"][1]:.3f}。按题重抽的不确定区间跨零，换成只留明显胜者也无法定论。只能说明这批已读材料的目标与另一组评审有偏差。{href('label-cost','逐项核对','index.html')}</p></details></section>
<footer><strong>证据范围</strong>　同协议重建的 8B 开发链。多张表共用材料，不能合并人数。原审者为同族 AI 会话。程序控制题和实际答卷分开计算。未测新训练效果。<br>本轮三项本地模型作业合计约 {resources["elapsed_seconds_models_only"]/60:.1f} 分钟，0 GPU 卡时，0 外部研究请求。<br><a href="summary.json">合计与文件指纹</a>　<a href="resource-ledger.json">资源账</a>　<a href="../../analysis/dream-review-20261227/INDEX.md">当前研究决策</a></footer></main></body></html>'''
assert 'http:'not in html0 and 'https:' not in html0
assert html0.count('<section ')==html0.count('</section>')==4
print(put('index.html',html0))
