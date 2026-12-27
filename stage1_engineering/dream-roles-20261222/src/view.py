"""Standalone, CSS-only counterfactual guide. No answers, identifiers or reviewer content."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import html
p=get('summary.json')['all']
b=get('checks/budget.json')['all']
c=get('checks/selection.json')['results']['all']
u=get('checks/choice-sensitivity.json')['cases']['all']
assert all(get('checks/'+s+'.json')['verified']for s in ['independent','budget-audit','choice-audit','choice-sensitivity'])
def fmt(q):return f'{q:.2f}'.rstrip('0').rstrip('.')
def val(q):
 a,z=q;return fmt(a)if a==z else f'{fmt(a)} – {fmt(z)}'
def diff(a):
 return ' 至 '.join(f'{z:+.2f}'.replace('-','−')for z in a)
def line(name,values,mx=84,tone=''):
 lo,hi=values;assert 0<=lo<=hi<=mx
 return f'<div class="bar {tone}"><span>{name}</span><div class="path"><div style="width:{100*lo/mx:.6f}%"></div><i style="width:{100*(hi-lo)/mx:.6f}%"></i></div><b>{val(values)}</b></div>'
sides={'B_R':'原表选出的组合','HB_R':'两代各取首稿再选','5_R':'任取满分稿，反例固定','5_lower':'可换其他较低分反例','5_any':'同分也可互配','unrestricted':'可互换示范与反例'}
bars=''.join(line(a,[p['policies'][k]['confirmed'],p['policies'][k]['upper']])for k,a in sides.items())
def toggle(ty):
 mode='原反例已给定' if ty=='fixed'else'本代反例也必须抽中'
 ac=c[ty];y=b[ty]['minmax']
 def tab(pair):
  return line('本代七份',ac[pair+' H_first'],50,'red'if pair=='reverse'else'')+line('混合七份',ac[pair+' mix_first'],50,'red'if pair=='reverse'else'')
 width=diff(u[ty]['support mix_first minus H_first'])
 return f"""<section class="case {ty}"><h3>{mode}</h3>
 <div class="grid"><article><h4>按原顺序选到的正向题</h4>{tab('support')}</article>
 <article><h4>按原顺序选反的题</h4>{tab('reverse')}</article></div>
 <p>混合相对本代的正向差为 <strong>{diff(ac['support mix_first minus H_first'])}</strong> 题。如果单答的未决票也可改判，范围扩为 <strong>{width}</strong> 题。</p>
 <h4>如果能看出抽到的稿中哪一份最合适</h4>{line('本代七份',y['h'],50)}{line('混合七份',y['mix'],50)}
 <p>这时混合减本代为 <strong>{diff(y['mix_h'])}</strong> 题，正负都可能。抽到的稿件相同，能否挑对会改变答案。</p></section>"""
data="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>同样写七次，能不能选出更好的训练对</title>
<style>
:root{font-family:system-ui,"PingFang SC","Noto Sans SC",sans-serif;color:#152d36;background:#f3f3ec;line-height:1.65;--ink:#166454;--lighter:#bcd7ce}
*{box-sizing:border-box}body{max-width:1020px;padding:24px 4vw 42px;margin:auto}h1,h2,h3,h4{line-height:1.35;margin:0 0 .7em}
h1{font-size:clamp(1.65em,4vw,2.45em);letter-spacing:-.022em}header{padding:1.25em 0}
p{margin:.7em 0 .9em}strong,a{color:#105d53}small,footer{color:#465b64}main,aside{padding:clamp(14px,3vw,32px);background:#fff;border:1px solid #dbded7;border-radius:12px;margin-bottom:18px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:25px}.red{--ink:#ac4c36;--lighter:#efc2ad}.bar{display:grid;grid-template-columns:auto minmax(12%,1fr) minmax(3em,auto);align-items:center;gap:10px;font-size:.96em;padding:.38em 0;font-variant-numeric:tabular-nums}
.path{height:.84em;display:flex;background:#eeefed;border-radius:2px;overflow:hidden}.path>div{background:var(--ink)}.path i{background:repeating-linear-gradient(115deg,var(--lighter) 0 4px,#fafbf9 4px 6px)}
.bar span{width:13em}.bar b{width:7.6em;text-align:right;white-space:nowrap}.case .bar span{width:5em}.case{display:none;margin-top:25px}
input{accent-color:var(--ink)}label{cursor:pointer;color:#325254;padding:.55em .75em .55em .2em;border-bottom:3px solid transparent;display:inline-block}
input:checked+label{font-weight:700;color:var(--ink);border-bottom-color:var(--ink)}
#fix:checked~.fixed,#pay:checked~.paid{display:block}a{margin-right:.8em}h4{margin-top:14px;font-size:1em}footer{font-size:.9em;margin-top:1.2em}
@media(max-width:840px){.grid{grid-template-columns:1fr;gap:4px}}@media(max-width:580px){.bar span{width:auto}.bar{grid-template-columns:1fr auto;font-size:.93em;gap:1px}.path{grid-row:2;grid-column:1 / 3}.bar b{width:auto}.bar span{grid-column:1}.bar b{grid-column:2}}
@media print{.case{display:block}input,label{display:none}.bar{break-inside:avoid}body{padding:0}main,aside{border:0}.path{print-color-adjust:exact}}
</style>
<header><small>TSR  ·  2026.12.22  /  139 道换稿开发题</small>
<h1>同样写七次，能不能选出更好的训练对？</h1>
<p>正向需要三件事同时成立。两位审者都认可示范、都不认可反例，放在一起比较也都选示范。三项完全倒过来才算选反。没法判断的单独保留。</p>
<small>实心表示已有证据，斜纹表示之前没做过的比较可能补上的范围。读数为题数，小数表示不同抽法的期望。范围不代表统计置信度。</small></header>
<main><h2>把七个位置全给本代，或分三、四份给两代</h2>
<p>混合时两种分法等权，按原顺序优先选临时模型的合格满分稿。94 道反例来自更早一代。另 45 道反例来自本代，切换下方规则，查看是否也要用这七次机会拿到它。</p>
<input type="radio" name="mode" id="fix" checked><label for="fix">给定反例</label>
<input type="radio" name="mode" id="pay"><label for="pay">计入本代反例</label>"""+toggle('fixed')+toggle('paid')+"""
<small>本区横轴为 0 到 50 题。两代模型和旧反例早已存在，数据中没有把临时训练或旧反例的生成成本折算成槽位。</small></main>
<aside><h2>改成两代各写七次，能找到多少好对？</h2><p>把已有答案都拿到手，逐步允许更多配法。每题最多算一次。这里用到了事后的审读结果。</p>"""+bars+"""
<small>本区横轴为 0 到 84 题。每行分母均为 139。</small>
<p>最后一行仍有 50 题找不到双认可的答案、7 题找不到双否、14 题缺少关键的直接比较。不能把所有漏选都归因于没写出来。</p></aside>
<footer>同协议重建的 8B 开发档案 · 审读来自同家族 AI，结论限于这批旧题。无新回答、训练或投票。<br>
<a href="REPORT.md">研究记录</a><a href="BUDGET.md">计算办法</a><a href="REPLAY.md">核验</a></footer></html>
"""
q=R/'index.html'
if q.exists():assert q.read_text()==data
else:
 with q.open('x')as f:f.write(data)
print(dict(sha256=sha(q),charts=data.count('<div class="bar ')))

