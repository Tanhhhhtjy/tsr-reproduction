"""Render the offline explanatory view and check its embedded table against every paired step."""
import sys, hashlib, os, json
from pathlib import Path
from html.parser import HTMLParser
assert sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES') and __debug__
R = Path(__file__).resolve().parents[1]
def load(s):return json.loads((R/'checks'/(s+'.json')).read_bytes())
arms=load('global')['arms']; nums=load('adjacent'); verification=load('independent')
assert verification['passed']
def chart(arm):
    z=nums[arm]; early=arm=='M1'
    a=arms[arm]['comparison'];c=a['summaries']['all'];trend=a['summaries']['next_composition']
    q=c['unequal_X']; n=c['more_cross_lower']
    title='早一轮，跨代的是正例' if early else '本轮，跨代的是反例'
    tip='反例固定来自起点，跨代计数用临时模型的正例。' if early else '正例来自当前模型，跨代计数用上一代模型的反例。'
    fragments=[];indices=[];ties=[]; dots=0
    for j,r in enumerate(z['pairs']):
        t=r['t']; x,y=z['steps'][t-1:t+1]
        assert x['step']==t and y['step']==t+1 and r['n']==y['n']-x['n']
        if r['n']==0:
            ties.append(str(t)+'–'+str(t+1));continue
        more,less=(x,y)if x['n']>y['n']else(y,x)
        d=more['loss4']-less['loss4'];tag='low'if d<0 else'high'
        assert d and abs(d)<=3000
        dots+=d<0
        # Negative changes extend left. Give a non-colour cue everywhere.
        vals=(t,more['n'],less['n'],more['loss4'],less['loss4'],d)
        view=f'{d/10000:+.4f}'
        fragments.append(f'''<tr class="{tag}" data-n="{",".join(map(str,vals))}">
<td>{t}、{t+1}</td><td>{more['n']} / {less['n']}</td>
<td class="optional">{more['loss4']/10000:.4f} / {less['loss4']/10000:.4f}</td>
<td><span class="axis" aria-hidden="true"><i style="width:{abs(d)/60:.6f}%"></i></span></td>
<td>{view}</td></tr>''')
        indices.append(vals)
    assert dots==n and len(indices)==q
    tokens= '，'.join(ties)
    first=a['summaries']['cross_more_earlier'];later=a['summaries']['cross_more_later']
    excerpt=f'''<article class="{arm}">
<header><h2>{title}</h2><p>{tip}</p></header>
<section class="hero"><div class="key"><b>{n} / {q}</b><span>跨代题更多的那一步，损失更低</span></div>
<div class="bar" aria-hidden="true"><em style="flex:{n}">{n} 较低</em><strong style="flex:{q-n}">{q-n} 较高</strong></div></section>
<div class="sub"><div>跨代多的在前<b>{first["more_cross_lower"]} / {first["unequal_X"]}</b></div>
<div>跨代多的在后<b>{later["more_cross_lower"]} / {later["unequal_X"]}</b></div>
<div>错开一步对再查<b>{trend["more_cross_lower"]} / {trend["unequal_X"]}</b></div></div>
<p>一步看 32 题。从第 2 步起，把相邻两步分为一组，每步只用一次。{len(ties)} 组跨代题数相同，不计方向。对照项把下一组的题数配给这一组的损失，不把末组绕回开头。</p>
<details><summary>查看 {q} 组损失差及 {len(ties)} 组同数记录</summary>
<p>第 2、3 列都先写跨代题较多的那一步。差为“多的一步减去少的一步”，往左为负。图轴从 −0.30 到 +0.30。</p>
<table><thead><tr><th>原步号</th><th>题数</th><th class="optional">平均损失</th><th>低 ← 0 → 高</th><th>损失差</th></tr></thead>
<tbody>{''.join(fragments)}</tbody></table>
<p>同数组的原步号为 {tokens}。{('另有第 144 步未配成一组。' if early else '')}</p>
</details></article>'''
    return excerpt,indices
x,rows=chart('Mf1');y,earlier=chart('M1')
s='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>旧反例与训练难度 · 相邻步骤</title>
<style>
*{box-sizing:border-box}body{font:16px/1.63 system-ui,"Noto Sans CJK SC",sans-serif;background:#f8f8f4;color:#17353b;margin:0}
main{margin:auto;max-width:900px;padding:40px clamp(12px,3vw,30px)}
p{margin:.58em 0;color:#3c5157}h1{font-size:clamp(26px,5vw,38px);line-height:1.25;letter-spacing:-.03em;margin:.45em 0}
h2{font-size:21px;margin:.2em 0}small{color:#116958;font-weight:700;letter-spacing:.05em}a{color:#0e645b;text-underline-offset:3px}
#current,#previous{position:absolute;opacity:0}.tabs{display:flex;gap:10px;margin:24px 0 0}
.tabs label{display:inline-block;cursor:pointer;text-align:center;color:#183f45;border:1px solid #7e9697;padding:7px 13px;border-radius:6px}
#current:focus-visible~.tabs label[for=current],#previous:focus-visible~.tabs label[for=previous],summary:focus-visible{outline:3px solid #b64b26;outline-offset:2px}
#current:checked~.tabs label[for=current],#previous:checked~.tabs label[for=previous]{background:#143b40;color:white}
#current:checked~.M1,#previous:checked~.Mf1{display:none}
article,.end{margin:15px 0 20px;background:white;border:1px solid #d5e1dd;border-radius:9px;padding:clamp(14px,3vw,28px)}
.key{margin:18px 0 12px;display:flex;align-items:center;gap:22px}
.key b{font-size:clamp(30px,6vw,54px);color:#0b6a58;line-height:1.15;white-space:nowrap}
.bar,.sub{display:flex;gap:3px;font-variant-numeric:tabular-nums}
.bar>*{font-size:14px;font-style:normal;line-height:35px;color:white;text-align:center;white-space:nowrap;border-radius:4px}
em,.low i{background:#0c6859}strong,.high i{background:#a24225}
.sub{margin:17px 0;gap:10px}.sub div{flex:1;border-top:2px solid #dbdfd7;padding:8px 0;font-size:14px}
.sub b{font-size:24px;display:block}
details{margin-top:20px}summary{cursor:pointer;font-weight:700;color:#126053}
table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;text-align:right;border-collapse:collapse}
td,th{padding:6px 4px;border-bottom:1px solid #e1e5e0}th{position:sticky;top:0;background:#eef2ea;z-index:2}
td:first-child,th:first-child{text-align:left}td:nth-of-type(4){width:32%}th:nth-of-type(4){text-align:center}
.axis{height:12px;display:block;position:relative;background:linear-gradient(90deg,transparent 49.7%,#647679 49.7%,#647679 50.4%,transparent 50.4%)}
.axis i{position:absolute;height:100%;display:block;min-width:1px}
.low i{right:50%}.high i{left:50%}.low td:last-child{color:#095749}.high td:last-child{color:#913c1c}
footer{font-size:14px}footer a{display:inline-block;margin-right:16px}
@media(max-width:600px){.optional{display:none}td,th{font-size:12px;padding:5px 1px;white-space:nowrap}.sub div{font-size:12px}.sub b{font-size:19px}.tabs label{font-size:14px;padding:7px}.key{gap:12px}.key span{font-size:14px}td:nth-of-type(4){width:27%}}
@media print{article{display:block!important}.tabs{display:none}}
</style>
<main><small>TSR　/　训练日志核查　·　2026.12.21</small>
<h1>旧模型提供的反例，训练时容易区分吗？</h1>
<p>训练时，模型会接到一道题和两份稿，一份要鼓励，一份要压低。损失较低表示模型在处理这一批题之前，已经较容易顺着指定方向拉开差距。方向本身仍然可能选错。</p>
<input type="radio" checked name="which" id="current"><input type="radio" name="which" id="previous">
<div class="tabs"><label for="current">借旧代做反例</label><label for="previous">早一轮用新稿做正例</label></div>'''+x+y+'''
<div class="end"><h2>哪种旧反例占了大头？</h2>
<p>临时训练的 3,936 道题里，旧模型提供了 2,928 份反例。其中 2,499 道若只用当前模型的稿就没有分差，另 429 道即使只用本代也能配对。</p>
<p>考虑原分差与答卷长短后，前一类占全步关联的约 91%。一个原因是它数量多。不能把它理解成有九成题选错，或换掉这批反例就能带来九成收益。</p>
<p>早轮与本轮有不同的模型、配对和任务构成。主进程只留有每步四条的合计，不能给每条分配难度。<a href="REPORT.md">查看证据与局限</a></p></div>
<footer><a href="../dream-exposure-20261221/index.html">逐题偏移图解</a><a href="checks/adjacent.json">逐步原数值</a><a href="summary.json">结果摘要</a></footer></main></html>'''
class Parse(HTMLParser):
    def __init__(self):super().__init__();self.rows=[];self.labels=[];self.tables=0
    def handle_starttag(self,tag,attr):
        assert tag not in ('script','object','img','iframe')
        a=dict(attr)
        if tag=='tr'and'data-n'in a:self.rows.append(tuple(map(int,a['data-n'].split(','))))
        if tag=='table':self.tables+=1
        if tag=='label':self.labels.append(a['for'])
        assert not a.get('href','').startswith(('http','data:'))
p=Parse();p.feed(s);p.close()
assert p.rows==rows+earlier and p.labels==['current','previous']and p.tables==2
assert all(1<=v[1]<=32 and v[1]>v[2]and v[3]-v[4]==v[5]for v in p.rows)
assert verification['arms']['Mf1']['all_tied_added']==2499
assert round(100*load('parts')['global_account']['fractions']['added'])==91
payload=s.encode()
f=R/'index.html'
if not f.exists():f.open('xb').write(payload)
assert f.read_bytes()==payload
print('valid',len(p.rows),'non-tied comparisons',p.tables,'tables',hashlib.sha256(payload).hexdigest())

