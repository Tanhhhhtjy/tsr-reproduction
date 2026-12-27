"""Offline, script-free view of four scalar readings and their paired source text. Public mechanical cases only."""
import pathlib,sys,html
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
assert read('checks/independent.json')['ok']
q=old(X,'inputs/questions.json')
d=read('checks/comparison.json');summary=read('checks/gate.json')['groups']
e=html.escape
famnames={'add':'加法','remain':'减法','update':'新旧代码','qualify':'达标条件'}
descs={'correct':'两次都选对','reversed':'两次都选错','A':'两次都选 A','B':'两次都选 B','tie':'有平局','unreadable':'不能读'}
def chart(s,lim,good):
 mid=50;w=abs(s)/lim*47
 return f'<div class="track"><i style="background:{"#117366" if good else "#ad482e"};width:{w:.5f}%;left:{mid if s>=0 else mid-w:.5f}%"></i></div>'
b=['''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>同一道题，两份答案分开看</title>
<style>
*{box-sizing:border-box}body{font:17px/1.65 system-ui,sans-serif;color:#183949;background:#f4f6f4;margin:0}
main{max-width:900px;margin:auto;padding:2em 4% 4em}h1{font-size:clamp(24px,4vw,38px);line-height:1.32;margin:.3em 0}
h2{font-size:1.3em;margin:1.5em 0 .4em}h3{margin-bottom:.4em}
.small,small{font-size:14px;color:#465b69}a{color:#156258}
.panel{display:grid;grid-template-columns:1fr 1fr;gap:.7em;margin:1em 0}.panel article{background:#173f4c;color:white;padding:1em;border-radius:10px}
strong{display:block;font-variant-numeric:tabular-nums;font-size:1.55em;margin:.15em 0}
summary{cursor:pointer;padding:.8em .9em;font-weight:600}details{background:white;border:1px solid #dce3e4;border-radius:9px;margin:.6em 0}
.row{display:grid;grid-template-columns:1fr 1fr;gap:1em;padding:0 1em .9em}.row>div{min-width:0}
pre{white-space:pre-wrap;font:15px/1.6 ui-monospace,monospace;overflow-wrap:anywhere;color:#293540;border-left:3px solid #8c9da2;padding:0 .6em}
.track{position:relative;height:24px;background:#edf2f1;margin:.3em 0}
.track i{display:block;position:absolute;height:16px;top:4px}.track:after{content:"";position:absolute;left:50%;height:100%;background:#183949;width:2px}
.yes{color:#10675d}.no{color:#99331a}.box{padding:1em;border-top:1px solid #dce3e4;font-size:.92em}.gap{font-variant-numeric:tabular-nums}
input{accent-color:#105c5b}label{margin-right:.6em;cursor:pointer}
#good:checked~section details:not(.correct),#stuck:checked~section details:not(.stuck),#bad:checked~section details:not(.reversed){display:none}
@media(max-width:620px){.row{grid-template-columns:1fr}main{padding-top:1em}summary{font-size:15px}.panel{gap:.4em}.panel article{font-size:.91em}}
</style><main><p class="small">TSR 研究记录　2026 年 12 月 24 日　·　64 组控制题</p>
<h1>事实换了，模型选的答案会跟着换吗？</h1>
<p>给同一组题保留两个答案，第一次只有 A 能答对，改动事实后只有 B 能答对。模型每次只看一个答案。它必须两次都让正确答案得分更高，这组才算成功。</p>
<div class="panel">''']
for k,t in [('math','算术'),('rule','明文规则')]:
 g=summary[k]
 b.append(f'<article>{t}<strong>{g["joint"]} / 32</strong>两次都排对<br>单看一题有 {g["singles"]} / 64 次排对</article>')
b.append('''</div><p>每组展开后，色条表示 A 得分减去 B 得分。往右偏爱 A，往左偏爱 B。左题应往右，右题应往左。两条均显示绿色才成功。条长只在同一组内可比，分数高低不表示答对概率。</p>
<p class="small">A、B 仅是图表代号。每次只需给出两个可行结果中的任意一个，不要求答全。下方列的是两份候选里哪份可用。模型没有看到候选代号、参考或另一份答案。</p>
<input type="radio" id="any" name="filter" checked><label for="any">全部</label><input type="radio" id="good" name="filter"><label for="good">两次都对</label><input type="radio" id="stuck" name="filter"><label for="stuck">一直押同一个</label><input type="radio" id="bad" name="filter"><label for="bad">两次都错</label>''')
for typ,title in famnames.items():
 stats=summary[typ]
 b.append(f'<section><h2>{title}　<small>全类双对 {stats["joint"]} / {stats["n"]}</small></h2>')
 for key,v in sorted(d.items()):
  if v['family']!=typ:continue
  o=q[key];tag=v['role'];col='yes' if tag=='correct'else'no';flt='stuck'if tag in ['A','B']else tag
  b.append(f'<details class="{flt}"><summary>{key}　A = {e(o["A"])}　B = {e(o["B"])}　<span class="{col}">{descs[tag]}</span></summary><div class="row">')
  lim=max(abs(v['first']),abs(v['second']),1e-7)
  for ix,t in enumerate(['A','B']):
   delta=v[['first','second'][ix]];ok=v[['good_a','good_b'][ix]]
   a1,a2=v['s'][ix*2:ix*2+2]
   choice='不可读' if not all(v['valid'][ix*2:ix*2+2]) else 'A'if delta>0 else'B'if delta<0 else'平局'
   b.append(f'<div><h3>题面 {ix+1}　应选 {t}</h3><pre>{e(o["questions"][t])}</pre><span class="gap">A 得 {a1:.4f}　B 得 {a2:.4f}</span>{chart(delta,lim,ok)}<span class="{"yes" if ok else "no"}">读数选 {choice}　分差 {delta:+.5f}</span></div>')
  msg='分差有向正确方向转动。' if v['up'] else '分差没有向正确方向转动。'
  b.append(f'</div><div class="box">{msg} 两个分差的平均值 {v["bias"]:+.5f}，前减后的一半 {v["signal"]:+.5f}。后一项须大于前一项的绝对值，才能换对两次。</div></details>')
 b.append('</section>')
b.append('<p class="small">分数沿用同一个判官的正、反问对数比差的一半。只在完整精度下比较。<a href="REPORT.md">结论与限制</a>　<a href="checks/comparison.json">原始计算表</a>　<a href="REPLAY.md">复算</a></p></main></html>')
body='\n'.join(b)+'\n'
assert body.count('<details ')==64 and body.count('class="track"')==128 and body.count('class="correct"')==summary['all']['joint']and '<script'not in body and 'http'not in body
f=R/'index.html'
if f.exists():assert f.read_text()==body
else:
 assert not (R/'SHA256SUMS').exists()
 with f.open('x')as out:out.write(body)
print('HTML',len(d),'double-worlds',sha(f))
