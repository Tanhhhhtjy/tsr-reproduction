"""Standalone group comparison. Radio controls and CSS work offline."""
import os,json,hashlib
from pathlib import Path
from html.parser import HTMLParser
from fractions import Fraction as F
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(x):return json.loads((R/'checks'/(x+'.json')).read_bytes())
data=load('choice')
assert load('choice-independent')['pass_all'] and h(R/'checks/choice.json')==load('choice-independent')['sha']
def fmt(x):return f'{float(x):.2f}'.rstrip('0').rstrip('.')
def card(k):
 t=data['data'][k];n=t['n'];a,b=t['decimal'][1],t['decimal'][6]
 caption=dict(all5='本代七次都获满分',seven='七次都获满分，七稿也都合规且互不相同',all='去掉训练重合后所有旧题')[k]
 rows=[]
 for m,u in enumerate(t['decimal'],1):
  p,u0=u['j1'],u['access']
  bar=f'<div class="line" aria-hidden="true"><span style="width:{100*p/n:.5f}%"></span><i style="width:{100*(u0-p)/n:.5f}%"></i></div>'
  attrs=' '.join(f'data-{item}="{u[item]:.10g}"' for item in ('access','j1','shortest','rescued','harmed'))
  rows.append(f'<tr {attrs} data-m="{m}" data-part="{k}"><th>{m}</th><td>{bar}</td><td>{fmt(p)}</td><td>{fmt(u0)}</td><td>{fmt(u["shortest"])}</td></tr>')
 delta=t['all_vs_two']['j1']
 return f'''<article class="{k}"><h2>{caption} · {n} 题</h2><header>
 <div><span>有好稿的题数</span><strong>{a["access"]:.1f} → {b["access"]:.0f}</strong></div>
 <div><span>模型选中的题数</span><strong>{a["j1"]:.1f} → {b["j1"]:.0f}</strong></div>
 <div><span>有好稿却没选中</span><strong>{a["missed"]:.1f} → {b["missed"]:.0f}</strong></div></header>
 <section><div class="key"><span><b></b> 选中好稿</span><span><b></b> 有好稿却没选中</span><span><b></b> 没有合格稿</span></div>
 <table><thead><tr><th>最多<br>看几份</th><th>题数分布</th><th>选中<br>好稿</th><th>有好稿<br>可选</th><th>选短稿<br>能挑中</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
 <p>从最多看两份到查看全部，模型选中好稿的比例变化 <b>{delta["mean_pp"]:+.2f} 个百分点</b>，按题重抽的 95% 区间为 {delta["lo_pp"]:+.2f} 至 {delta["hi_pp"]:+.2f} 个百分点。</p>
 <aside>查看全部时，原来有 {int(b["prior"])} 题首选合格。救回 <em>{int(b["rescued"])}</em> 题，同时换坏 <em>{int(b["harmed"])}</em> 题，净增 <em>{int(b["j1"]-b["prior"]):+d}</em> 题。</aside></section>
 <details><summary>保留原反例，情况如何？</summary><p>在有原反例单答票的 {t["known_R"]} 题中，最多看两份时，若要示范获双认可、反例获双否，纸面上有 {fmt(a["available_joint"])} 题可达到，模型实际选中 {fmt(a["joint"])} 题。看完则有 {fmt(b["available_joint"])} 题能达到，选中 {fmt(b["joint"])} 题。两种单答结论不能取代直接比较。</p></details></article>'''
s='''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>有好答案，模型就能选对吗？</title><style>
*{box-sizing:border-box}body{background:#f5f4ee;color:#142f37;font:17px/1.75 system-ui,sans-serif;margin:0}main{max-width:930px;padding:42px 30px;margin:auto}h1{font-size:clamp(27px,4vw,45px);line-height:1.25;margin:.45em 0}h2{font-size:18px;margin:22px 0 12px}small,footer{color:#455c63;font-size:14px}a{color:#1a596b}label{display:inline-block;border:1px solid #36545a;border-radius:20px;background:white;cursor:pointer;padding:5px 16px;margin:4px 4px 0 0;font-size:15px}input{position:absolute;clip-path:inset(50%);width:1px;height:1px}input:checked+label{background:#183d47;color:white}input:focus-visible+label{outline:3px solid #984314}
article{display:none}#all5:checked~.all5,#seven:checked~.seven,#all:checked~.all{display:block}header{display:grid;grid-template-columns:repeat(3,1fr);gap:15px;background:#183d47;color:#fff;padding:21px 26px;border-radius:14px}header span{font-size:16px}header strong{font-size:30px;color:#f6e6aa;display:block}section,details{background:white;padding:22px 25px;border-radius:14px;border:1px solid #d4dcd8;margin:14px 0}summary{cursor:pointer}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:9px;text-align:right;border-top:1px solid #dbe0de}th{font-size:15px;line-height:1.35}th:nth-child(2){text-align:left}td:nth-child(2){width:48%}td:nth-child(3){font-weight:bold;color:#0a674f}.line{display:flex;background:#e2e7e4;height:21px;border-radius:3px;overflow:hidden}.line span,.key span:first-child b{background:#147360}.line i,.key span:nth-child(2) b{background:#d9a45e}.key span b{display:inline-block;background:#e2e7e4;width:13px;height:13px;border-radius:2px;vertical-align:-1px}.key{display:flex;gap:6px 20px;flex-wrap:wrap;font-size:14px;margin:0 0 16px}aside{background:#f8f1df;padding:14px 18px;border-radius:12px}em{font-weight:700;font-style:normal;color:#934511}body,p{overflow-wrap:anywhere}
@media(max-width:630px){body{font-size:16px}main{padding:16px 10px}header{grid-template-columns:1fr;gap:2px;padding:14px 18px}header div{display:flex;align-items:baseline;justify-content:space-between}header strong{font-size:20px}header span{font-size:15px}table{font-size:14px}section,details{padding:14px 8px}td,th{padding:6px 2px}th{font-size:13px}td:nth-child(2){width:27%}.key{font-size:12px;gap:6px 10px}label{font-size:14px;padding:4px 10px}.line{height:14px}}
@media print{article{display:block;break-before:page}article.all5{break-before:auto}input,label,summary{display:none}*{print-color-adjust:exact}}
</style></head><body><main><small>TSR　 / 　同一代的满分答案　 / 　已有候选回放</small>
<h1>有好答案，模型就能选对吗？</h1>
<p>同一道题，模型写过七份稿，常常给每份都打满分。这里保留原首选，再多看几份，让模型按它对各个分数的把握挑一份。两位隔离的 AI 审读者都认可，才算合格。</p>
<p>下面比较最多看两份和看完全部的结果。所有数字来自已有答案，先在每道题里算完所有可选组合，再按题加总，因此有小数。</p>
<input type="radio" id="all5" name="sl" checked><label for="all5">全满分 88 题</label>
<input type="radio" id="seven" name="sl"><label for="seven">其中七稿齐全 68 题</label>
<input type="radio" id="all" name="sl"><label for="all">全部 138 题</label>
'''+''.join(card(k) for k in ['all5','seven','all'])+'''<footer>本页用同一批历史换稿题，已去两题早期训练重合。受原有长度、同文与安全规则限制，有的题不足七个可选稿。三组选项有重叠。此处只改变能看的旧稿数，没有重新生成，也不能推算继续加大采样的收益。<br><a href="CHOICE.md">数据与口径</a>　<a href="checks/choice-independent.json">组合数核查</a>　<a href="index.html">另看 459 题的临时模型对照</a></footer></main></body></html>'''
class T(HTMLParser):
 def __init__(self):
  super().__init__();self.rows=set();self.buttons=[];self.labels=[];self.links=[]
 def handle_starttag(self,tag,attrs):
  d=dict(attrs)
  if tag=='a':
   assert (R/d['href']).is_file();self.links.append(d['href'])
  if tag=='tr' and 'data-part'in d:
   p=d['data-part'];m=int(d['data-m'])
   z=data['data'][p]['by_size'][m-1]
   for col in ['access','shortest','j1','rescued','harmed']:
    assert abs(float(F(z[col]))-float(d['data-'+col]))<1e-7
   self.rows.add((p,m))
  if tag=='input':self.buttons.append(d['id'])
  if tag=='label':self.labels.append(d['for'])
  assert tag not in ['script','link','iframe','img']
a=T();a.feed(s);a.close()
assert len(a.rows)==21 and a.buttons==a.labels==['all5','seven','all']
def save(p,z):
 if not p.exists():p.write_text(z)
 assert p.read_text()==z
save(R/'choice.html',s)
out=dict(views=a.buttons,rows=len(a.rows),anchors=a.links,source=h(Path(__file__)),html=h(R/'choice.html'))
save(R/'checks/choice-chart.json',json.dumps(out,indent=1,sort_keys=True)+'\n')
print(out)

