"""Generate a standalone, script-free field guide from the checked summary."""
from pathlib import Path
import json
D=Path(__file__).resolve().parent.parent
S=json.loads((D/'summary.json').read_bytes())
M=S['old_development']
N={19:'保护期限的具体规定',36:'进程与线程的内存',66:'一天与一年的量级',100:'球面的维数',135:'指令与数据的存放',160:'并发和同时执行'}
a=[]
for r in S['six']:
 i=r['issue']
 caught=r['start_plus']<r['accepted']
 cells=[]
 for j,(stance,g) in enumerate(r['sequence']):
  typ='good' if g=='Y' else 'conflict' if stance=='+' else 'no'
  first=j==r['start_plus']
  content={'-':'重复原错','N':'没有说清','+':'支持纠正'}[stance]
  where='首选' if j==0 else '替补 '+str(j)
  vote={'Y':'整篇双认可','N':'整篇双否'}[g]
  cells.append(f'<li class="{typ}{" pick" if first else ""}"><small>{where}</small><strong>{content}</strong><span>{vote}</span></li>')
 label='第一份支持纠正的稿件仍双否' if caught else '第一份支持纠正的稿件已合格'
 a.append(f'<article data-issue="{i}" class="{"hit" if caught else "low"}"><h3><b>{i}</b> {N[i]}</h3><ol>{"".join(cells)}</ol><p>{label}</p></article>')
bar=[]
for k,t,y,z in [('本代七份','M1',M['H_available'],M['S_H']),('临时模型七份','Mf1',M['T_available'],M['S_B']),('两边合用十四份','同分优先临时',M['cover14'],M['S14'])]:
 bar.append(f'<div class="bar"><div><strong>{k}</strong> · {t}</div><p>至少有一份 {y}　实际挑中 <b>{z}</b>　漏选 {y-z}</p><div class="track" aria-hidden="true"><div style="width:{100*y/M["n"]:.5f}%" class="supply"><div class="win" style="width:{100*z/y:.5f}%"></div></div></div></div>')
html="""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>哪一份值得学 · 旧答卷对照</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#192d3a;background:#f3f5f7;font:16px/1.72 system-ui,"PingFang SC","Noto Sans CJK SC",sans-serif}
main{max-width:1020px;margin:auto;padding:30px 28px 48px}header,section,footer{margin:0 0 18px;border-radius:17px;padding:24px 28px;background:white}
header{color:white;background:#102e42}header small{color:#b9dbef;letter-spacing:.04em}h1{font-size:clamp(26px,4.7vw,40px);line-height:1.35;margin:14px 0}
h2{font-size:clamp(21px,3vw,26px);margin:0 0 16px}h3{font-size:17px;margin:0 0 12px}p{margin:8px 0}summary{font-weight:650;cursor:pointer}
header p{color:#dcf6ee}.key,.note,article p,footer{font-size:14px;color:#455a68}.key b{border-left:14px solid #168471;padding-left:6px;margin-right:16px}.key b:nth-child(2){border-color:#bfded9}
.bar{margin:17px 0}.bar p{color:#324d5a;font-variant-numeric:tabular-nums;font-size:15px;margin:0 0 5px}.track,.supply,.win{height:14px;border-radius:3px}.track{background:#edf1f5}.supply{background:#bfded9}.win{background:#168471}
aside{border-left:4px solid #087d6a;margin:16px 0;padding:8px 15px;background:#eef7f5}a{color:#075972;text-underline-offset:4px}a:focus-visible,summary:focus-visible{outline:3px solid #ea8a26}
article{border-top:1px solid #dce4eb;padding:14px 0 8px}h3 b{color:#497280;font-variant-numeric:tabular-nums}ol{list-style:none;display:grid;grid-template-columns:repeat(4,1fr);margin:0;padding:0;gap:9px}
li{display:flex;flex-direction:column;padding:10px 12px;line-height:1.5;border-radius:9px;border:2px solid transparent}
li small{font-size:13px}li span{font-size:14px}li strong{font-size:16px;padding:4px 0}.good{background:#e1f5ee;color:#075348}.conflict{background:#fff0da;color:#753700}.no{background:#edf1f4;color:#475b68}.pick{border-color:currentcolor}
#only:checked~div .low{display:none}input{width:18px;height:18px;accent-color:#097561;vertical-align:middle;margin-right:8px}label{cursor:pointer}section>div.cases{margin-top:15px}
.hit p{color:#874512}.labels{color:#075348}details{border-top:1px solid #cfd8df;margin-top:18px;padding-top:12px}
@media(max-width:600px){main{padding:12px}header,section,footer{padding:16px}ol{grid-template-columns:repeat(2,minmax(0,1fr))}.bar p{font-size:14px}li{padding:8px}.key b{display:block;margin-bottom:6px}}
@media print{main{padding:0}body{background:white}*{print-color-adjust:exact}article,aside,.bar{break-inside:avoid}label,input{display:none}article.low{display:block!important}}
</style>
</head>
<body>
<main>
<header><small>TSR · Dream 与 Past · 2026 年 12 月 24 日</small>
<h1>写对一点，够不够拿来教模型？</h1>
<p>旧记录里有三道题，两份答案都说对了同一个关键点，但两名审读者一致否决前一份，一致认可后一份。只核对一个问题，很容易停得太早。</p></header>
<section><h2>第一步　区分写出来和选出来</h2>
<p>同一个模型先回答 459 道题，临时多学一步后再回答同样的题。每题每次写七份。两名独立会话里的同家族 AI 都认可整篇，才记为合格。</p>
<div class="key"><b>实际挑中</b><b>池里有，但没挑中</b>整条为 459 题</div>
_BARS_
<aside>两代各给七次，总计十四次。临时模型在 23 道本代无合格稿的题里带来了机会，最后只抓住了 5 道。在 44 道仅本代有合格稿的题里，这种选法丢掉了原先能挑中的 10 道。</aside>
<p class="note">合用后比本代多挑中 16 道。由于答案份数也翻倍，且没有让本代单独作答十四次的对照，不能据此得出临时更新带来净提升。</p></section>
<section><h2>第二步　跟着六道旧题往下看</h2>
<p>这六题的首选明确支持争议中的错误说法，后来有稿件明确支持纠正方向且整篇合格。每张小卡代表一份同样拿到自评满分的稿件，按原审读顺序排列。<b>带边框</b>的是第一份明确支持纠正的稿件。看到第一份整篇合格稿就结束。</p>
<input id="only" type="checkbox"><label for="only">只看局部支持纠正、整篇仍被否决的三道题</label>
<div class="cases">_CASES_</div>
<details><summary>为什么不能说失败率是 50%？</summary>
<p>这六题按事后已知的两个端点筛出，不能代表 459 题。移除每题的首选和第一份合格稿后，其余 25 份中有 15 份明确支持纠正方向，只有 3 份有整稿双否票，另外 12 份没有审阅。不能给它们补上好坏标签。去掉整理者先前看过片段的 66、160 题，100 题的反例仍在。</p></details></section>
<section><h2>第三步　选稿要同时检查什么</h2>
<p>下一项值得检验的能力是，改对第一项后，能不能避开第二项有误的稿。拟议办法让模型在看备选前，分别解题或合起来解题，比较哪种更能把两项都对的稿找出来。尚未运行。</p>
<p class="note">在此前 64 组控制题里，改动决定答案的事实后，规则题 29/32 组能两次都选对，算术仅 3/32。不能把规则题结果当成开放答卷的成绩。</p>
<p><a href="REPORT.md">逐稿对照与限制</a>　<a href="../../analysis/dream-review-20261224/NEXT.md">下一步设计与预算</a>　<a href="../../analysis/dream-review-20261224/INDEX.md">全部六项结论</a></p>
</section>
<footer>依据同协议重建的 Llama 3.1 8B 链。本页不包含原始答卷和评语，离线可读。资料来自开发比较，不代表人类评测或训练后的独立成绩。</footer>
</main></body></html>
""".replace('_CASES_',''.join(a)).replace('_BARS_',''.join(bar))
target=D/'index.html'
if target.exists():assert target.read_text()==html
else:
 with target.open('x')as fp:fp.write(html)
