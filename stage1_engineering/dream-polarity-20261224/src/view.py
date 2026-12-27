"""Build an offline, script-free view containing only public mechanical controls."""
import sys,html,math,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def put(s):
 path=R/'index.html'
 bits=s.encode()
 if path.exists():assert path.read_bytes()==bits
 else:
  assert not (R/'SHA256SUMS').exists()
  with path.open('xb')as f:f.write(bits)
 print(len(bits),digest(bits))
def view():
 protocol()
 proof=read('checks/independent.json');assert proof['ok']
 g=read('checks/gate.json')
 a,b=g['panels']['A'],g['panels']['B']
 d=read('checks/detail.json');h=d['B']['by'];m=read('checks/structure.json')['B']
 ref=read('checks/geometry.json')
 assert not g['allow_C']
 qs=old(X,'inputs/questions.json')
 symbol=dict(P='通过',F='拒绝',U='未决')
 fams=dict(add='两组加法',remain='两笔余量',update='新旧记录',qualify='达标门槛')
 reasons=dict(unreadable='有不可读的格子',pass_='四次都正确',offset_would_suffice_per_source='高低顺序能分开，但没有跨过零',no_positive_mean_response='决定事实的平均作用不为正',nuisance='无关变化的影响把两组分数推到一起',interaction='改变另一组事实后，判断方向未能保持',nuisance_interaction_equal='边界正好相等')
 reasons['pass']=reasons['pass_']
 top=h['all']
 def one(row):
  name=row['id'];case=qs[name];base=ref['rows'][name]
  q=case['questions']
  ss=[f'<details id="{name}"><summary><b>{name}</b><span class="ribbon">']
  for k,t in zip(row['pattern'],'PPFF'):
   ss.append(f'<span class="{"ok"if k==t else "no"}" title="应{symbol[t]}，实际{symbol[k]}">{symbol[k]}</span>')
  msg=reasons[base['classification']]
  ss.append(f'</span><small>{msg}</small></summary><div class="inside"><p class="txt">{html.escape(q["A"].splitlines()[0])}</p>')
  ss.append(f'<p>这四次要判断的答案全是 <strong>{html.escape(case["A"])}</strong>。蓝底是能改变它对错的记录。</p><div class="grid">')
  for key,s,got,target in zip(d['B']['order'],row['s'],row['pattern'],'PPFF'):
   head,*lines=q[key].splitlines()
   tab=1 if m[name]['relevant_first']else 2
   tex=''.join(('<mark>'+html.escape(t)+'</mark>')if i//(len(lines)//2)==tab-1 else '<span>'+html.escape(t)+'</span>'for i,t in enumerate(lines))
   ss.append(f'<div class="cell"><div class="txt">{tex}</div><p>应{symbol[target]} · 实际{symbol[got]}<br>判断分 {s:+.5f}</p></div>')
  ss.append(f'</div><small>正例最低分减去反例最高分为 {base["margin"]:+.5f}。大于零才有机会按高低分开。单题没有调分界。</small></div></details>')
  return ''.join(ss)
 sb=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>改了哪条事实，模型才会改判？</title>
<style>
*{box-sizing:border-box} body{font:17px/1.65 system-ui,"Microsoft YaHei",sans-serif;color:#19314a;background:#f6f5ee;margin:0}
main{max-width:1020px;margin:auto;padding:36px 26px 54px} header{border-top:6px solid #183556;padding:21px 0}
h1,h2,h3{line-height:1.3}h1{font-size:clamp(1.8rem,5vw,3rem);margin:.35em 0}h2{font-size:1.5rem;margin-top:2.4rem}
small,nav,footer{font-size:.88rem;color:#40586b}a{color:#005b6e;text-underline-offset:.25em}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.cards div{padding:17px 19px;background:#143649;color:white;border-radius:8px}
.cards small{color:#d7e9ef}.cards b{color:#e2ffde;font-size:2rem;display:block;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;background:white}td,th{text-align:center;padding:.75rem;border-bottom:1px solid #d4dedc;font-variant-numeric:tabular-nums}td:first-child,th:first-child{text-align:left}
th{color:#3c5366;font-size:.91rem}.tbl{overflow-x:auto}.tbl table{min-width:565px}
.caveat{background:#e3ece9;margin:1.2em 0;padding:14px 18px;border-left:5px solid #176a65}
details{margin:.32em 0;padding:.48em .7em;background:#fff;border-radius:5px}summary{display:grid;grid-template-columns:140px 265px auto;gap:8px;align-items:center;cursor:pointer}
summary b{font: .92rem monospace;padding-right:6px}summary b::before{content:'＋ ';color:#166862}details[open] summary b::before{content:'－ '}
summary:hover,summary:focus{background:#ebf2f5}summary:focus-visible{outline:2px solid #166862}
.ribbon{display:flex;gap:4px}.ribbon span{display:inline-block;font-size:.84rem;padding:4px 10px;border-radius:4px}
.ok{background:#c2ede0;color:#134d47}.no{background:#fee3ce;color:#722d12}.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.cell{border:1px solid #dae1e0;padding:12px;border-radius:6px}.txt{font: .92rem/1.65 ui-monospace,monospace}.txt>span,.txt>mark{display:block}mark{background:#deedff;color:#1c3964}
.inside{padding:10px 8px}.cell p{margin-bottom:0;color:#174363}footer{border-top:1px solid #b0c3c4;padding:18px 0;margin-top:36px}.go{display:flex;flex-wrap:wrap;gap:7px 18px}
@media(max-width:760px){main{padding:19px 12px}.cards{grid-template-columns:1fr}.cards div{padding:10px 16px}.cards b{font-size:1.65rem}.cards b br{display:none}summary{display:flex;flex-wrap:wrap;gap:7px 0}summary small{display:block;width:100%}.grid{grid-template-columns:1fr}.ribbon span{padding:3px 6px}td,th{padding:.4rem}}
</style><main><header id="top"><small>TSR · 2026 年 12 月 24 日 · 8B M1 同协议重建链</small>
<h1>改了哪条事实，模型才会改判？</h1>
<p>想让模型从自己的回答里挑一份值得学习的，先要看它能不能放过正确答案、拒绝错误答案。对同一份回答分别问“通过吗”和“不通过吗”，只改一个词。用两问的差抵消总爱回答“是”的倾向。</p>
</header>''']
 sb.append(f'''<section class="cards"><div>两问均能读出<b>{a['format']['valid']+b['format']['valid']} / 288</b><small>每份答案对应两次前向</small></div><div>简单好坏稿，两份都判对<b>{a['totals']['both']} / 16</b><small>每类 4 组，至少应过 8 组</small></div><div>四种题面都判对<b>{top['all_correct']} / 64</b><small>算术和规则各须达到 22 / 32</small></div></section>
<div class="caveat">未通过预先写定的全部条件。未进入 124 组真实开发选稿。只据此判断这套读法，不推断模型的整体能力。</div>
<h2>固定一份答案，核对四种题面</h2>
<p>每道题有两组记录，从任一组给出一个有效答案就算对。前两次，这份答案正确，应该通过。后两次它错误，应该拒绝。变动另一组记录不应改变判断。</p>
<div class="tbl"><table><thead><tr><th>题型</th><th>四次全对</th><th>按高低能分开</th><th>相关改动两次<br>都向正确方向</th><th>只动无关事实<br>却翻转</th></tr></thead><tbody>''')
 for family,cn in list(fams.items())+[('all','全部')]:
  y=h[family];n=y['n']
  sb.append(f"<tr><td>{cn}</td><td>{y['all_correct']} / {n}</td><td>{y['separable']} / {n}</td><td>{y['both_up']} / {n}</td><td>{y['nuisance']} / {2*n}</td></tr>")
 sb.append(f'''</tbody></table></div>
<p>把两种正确状态的较低分和两种错误状态的较高分比较。哪怕可以逐题单独画线，也只有 {top['separable']} 组能把两边分开。在所有题上用同一条线，最好也只有 {top['offset_upper']} 组。这里计算的是理论上限。</p>
<h2>逐题展开看，避免只看有利的例子</h2>
<p>每行四个结果，顺序都为“应通过、应通过、应拒绝、应拒绝”。青绿色表示判断符合该格真值，浅橙色表示未能判对。正分通过，负分拒绝，不可读或恰好为零记未决。</p>
<nav class="go">''')
 for k,v in fams.items():sb.append(f'<a href="#{k}">{v}</a>')
 sb.append('</nav>')
 for k,v in fams.items():
  sb.append(f'<h3 id="{k}">{v} · 16 组</h3>')
  for row in d['B']['rows']:
   if row['id'].startswith(k+'-'):sb.append(one(row))
  sb.append('<small><a href="#top">回到总表</a></small>')
 sb.append('''<footer>显示的是原控制问题、固定答案和读数。各格沿用同一答案，原模型没有看到高亮或标签。只读首词概率，不生成解释。展示的分数保留五位小数，判定使用完整数值。<br><a href="REPORT.md">详细报告</a> · <a href="checks/detail.json">机器读数</a> · <a href="REPLAY.md">独立核验</a></footer></main></html>''')
 html0=''.join(sb)
 assert html0.count('<details ')==len(qs)==64 and html0.count('<div class="cell">')==256
 assert '<script'not in html0 and 'https:'not in html0
 put(html0)
if __name__=='__main__':view()
