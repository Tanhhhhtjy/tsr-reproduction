"""One self-contained, responsive ceiling display. Internal held-out manuscripts are never read."""
from pathlib import Path
from html.parser import HTMLParser
import json,hashlib
root=Path(__file__).resolve().parents[1]
read=lambda key:json.loads((root/key).read_bytes())
cells=read('checks/depth.json')
chain=read('checks/chain.json')
assert read('checks/independent.json')['ok']and read('checks/chain-audit.json')['ok']
html=['''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>跳过差稿，到底能挽回几题</title>
<style>body{font:16px/1.62 system-ui,sans-serif;background:#f5f5ef;color:#273e49;margin:0}
main{margin:auto;max-width:950px;padding:3%}h1{font-size:clamp(23px,4vw,37px);line-height:1.25;margin:.4em 0}h2{font-size:21px}
section{background:#fff;border-radius:9px;padding:1em;margin:1em 0}small{font-size:14px}a{color:#115e59}summary{cursor:pointer;padding:.42em}
.track{display:flex;border-radius:5px;background:#eee;overflow:hidden;height:16px}
.track i{display:block;height:100%;background:#966032}.track i.ok{background:#197065}
td,th{font-size:15px;border:none;border-bottom:1px solid #dce3e6;padding:.55em .4em;text-align:left;font-variant-numeric:tabular-nums}
td{white-space:nowrap}table{width:100%;border-collapse:collapse}th{font-weight:500}
.y{color:#0e634e;background:#e6f4ef}.n{color:#814a1e;background:#fff4df}
label{cursor:pointer}input{accent-color:#176957}aside{font-size:.92em;padding:1em;border-left:4px solid #596d84;background:#edf0f4}
.panel{overflow:auto}.matrix td{text-align:center}.matrix th:nth-child(1){min-width:100px}
.box{padding:1.4em;background:#163c49;color:white;border-radius:9px}.box b{color:#b6e3cd}
#code:checked~section .plus_undecided,#code:checked~section .plus_unseen,#unc:checked~section .coded,#unc:checked~section .plus_unseen,#best:checked~section .coded,#best:checked~section .plus_undecided{display:none}
#code:checked~section .coded,#unc:checked~section .plus_undecided,#best:checked~section .plus_unseen{display:block}
@media(max-width:660px){section{padding:.72em}th,td{padding:.4em .26em;font-size:14px}main{padding:4%}.wide{display:none}}
</style><main><small>TSR　·　459 道开发题　·　2026 年 12 月 24 日</small>
<h1>抓到错处之后，能换到好答案吗？</h1>
<div class="box">假定不换坏原来 178 道好首选，换稿时又总能找到范围内最好的那份。只覆盖旧评语里的机械问题和任务遗漏，最多救回 <b>19</b> 题。连同另 <b>28</b> 道有明确纠正记录的题，才有足够余地。以下是极乐观的预算演算，没有一项是新模型的实际成绩。</div>
<h2>看看第一份合格稿藏得有多深</h2>
<p>选择给没有明确分类证据的题怎样记账。每行各自算一遍，行间有重叠。</p>
<input name="mode" type="radio" id="code" checked><label for="code">只计明确分类</label><br>
<input name="mode" type="radio" id="unc"><label for="unc">再把 14 道首选未决题都算作能识别</label><br>
<input name="mode" type="radio" id="best"><label for="best">再把另 9 道未审全的池也算作有救</label>
<section><b>每题最多再看几篇同分稿</b>　<small>格内是能救回的题数</small>
<p><span class="y">✓ 可能跨过两个旧参照</span>　<span class="n">· 仍不够</span></p>''']
labels={'M':'机械问题','MI':'机械或漏答等','C':'明确点出纠正','MI_C':'上述两类取并集','nonFF':'至少一票非实质类','FF':'两票均指实质问题','any':'全部有分类的机会'}
for level,title in [('coded','只算原首选双否、合格替补的票和主错因都有记录的 108 题。'),('plus_undecided','每行均额外允许 14 题。它们已有合格替补，但首选未获一致评价，未对其错因编码。'),('plus_unseen','每行均额外允许上述 14 题和另 9 题，还假定首次遇到没被审读的稿就能成功。每个数字都是放宽信息后的假想值。')]:
 html.append(f'<div class="{level} panel"><p>{title}</p><table class="matrix"><thead><tr><th>首选问题范围</th>'+''.join(f'<th>+{i}</th>'for i in range(1,7))+'</tr></thead><tbody>')
 for key,title0 in labels.items():
  html.append('<tr><th>'+title0+'</th>')
  for r in cells[level][key]:
   good=r['both']['clear'];v=r['both']['T']
   msg=f"与两代优先选法相比独赢 {v['w']}，独输 {v['l']}，双侧 p={v['p']:.5g}"
   html.append(f'<td class="{"y" if good else "n"}" title="{msg}">{r["n"]} {"✓" if good else "·"}</td>')
  html.append('</tr>')
 html.append('</tbody></table></div>')
html.append('''<p><small>比较首选只用本代七稿，或两代十四稿同分优先临时。相同的换好数如果落在不同题上，统计标记可以不同。点击上方圆点可切换三种假设。宽度不足时表格可左右滑动。</small></p></section>
<h2>沿着 28 个有明确纠正记录的队列往后找</h2>
<p>此处回到只计明确分类的情况。假设另 19 道机械或遗漏类题都已救回。每条规则只显示在此之外又能救多少，条长上限为 28。</p><section>''')
for k,title in [('once','只看下一份'),('R','明确重复首选的错误才跳过'),('R+U','连未决也跳过'),('R+T','跳过明确重复或提到同一点但方向不明的稿'),('R+T+U','再允许跳过未决'),('until_C','直达明确纠正稿，假设能绕过其他全部问题')]:
 obj=chain['by_rule'][k];n=obj['n'];r=obj['scenarios']['MI_all']['result'];co=r['both']['T']
 html.append(f'<details><summary>{title}　<b>{n}/28</b></summary><p>合计救回 {n+19} 题。与两代优先比独赢 {co["w"]}，独输 {co["l"]}，双侧 p={co["p"]:.4f}。{"可能跨过两参照" if r["both"]["clear"]else "仍不够"}。</p></details><div class="track"><i class="{"ok"if r["both"]["clear"]else"low"}" style="width:{100*n/28:.6f}%"></i></div>')
html.append('''</section><aside>这些规则只借用历史理由的编码来估计机会。旧评语可能遗漏问题，不能把没提到当作已纠正。把“提到同一件事”当作错误可能会误伤好稿。新方法不能看到旧评语或票，也不应为达到这些计数而调参。</aside>
<p><a href="REPORT.md">结果与限制</a>　<a href="REPLAY.md">复算说明</a>　<a href="checks/depth.json">完整表</a></p></main></html>''')
body='\n'.join(html)+'\n'
class Parse(HTMLParser):
 def __init__(self):
  super().__init__();self.stack=[];self.n=0;self.d=0;self.ids=set();self.labs=set()
 def handle_starttag(self,tag,attrs):
  assert tag not in ('script','img','iframe','base','object','link')
  if tag not in ('br','input','meta'):self.stack.append(tag)
  self.n+=tag=='td';self.d+=tag=='details'
  if tag=='input':self.ids.add(dict(attrs)['id'])
  if tag=='label':self.labs.add(dict(attrs)['for'])
 def handle_endtag(self,tag):assert self.stack.pop()==tag
a=Parse();a.feed(body);a.close()
assert a.n==126 and a.d==6 and not a.stack and a.ids==a.labs=={'code','unc','best'}
f=root/'index.html'
if f.exists():assert f.read_text()==body
else:
 assert not (root/'SHA256SUMS').exists()
 with f.open('x')as out:out.write(body)
print('OK',a.n,a.d,hashlib.sha256(f.read_bytes()).hexdigest())
