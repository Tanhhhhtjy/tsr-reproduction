"""Offline comparison, no JS or exported selections."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
s=get('summary.json')
h="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>能写出多少，能选中多少</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#132c41;background:#f4f5f0;font:16px/1.65 system-ui,sans-serif}main{max-width:905px;margin:auto;padding:4vh 4vw}h1{line-height:1.3;font-size:clamp(27px,5.6vw,43px);letter-spacing:-.03em;margin:.4em 0}h2{font-size:20px;margin:24px 0 12px}p{margin:.6em 0}h3{font-size:16px}strong{color:#096954}a{color:#08594c}
header,footer,small{color:#435b62;font-size:14px}.main{background:#fff;border:1px solid #dde2df;border-radius:15px;padding:1.25em;margin-top:16px}.row{display:grid;grid-template-columns:12em 1fr 3em;gap:.8em;align-items:center;margin:.45em 0;font-size:15px}b{text-align:right;font-variant-numeric:tabular-nums}.track{background:#eef1f3;height:14px;border-radius:3px;display:flex;align-items:stretch;overflow:hidden}.bar{background:#0b7768}.theory{background:#b96224}.avail{background:#4c6588}.unk{background:repeating-linear-gradient(125deg,#88b9ae 0px,#88b9ae 3px,#daebe4 3px,#daebe4 6px)}.note{background:#fff5dd;padding:1em;border-left:3px solid #b96224;font-size:15px;margin-top:1.3em}input{accent-color:#0b7768;width:17px;height:17px;vertical-align:middle}label{margin-right:1.1em;cursor:pointer;white-space:nowrap}#trim:checked~.primary,#full:checked~.uncut{display:none}footer{margin-top:1em}
@media(max-width:560px){.main{padding:.85em}.row{font-size:14px;grid-template-columns:8em 1fr 3em;gap:.4em}.track{height:11px}label{font-size:14px}}
</style>
<main><header>TSR　/　两代满分答卷　·　旧开发题　·　2026.12.23</header>
<h1>好答案写出来了，能挑中几份？</h1>
<p>每题有多份满分回答。我们把三代模型各自认为一份回答有多容易写出，按相同权重合在一起选稿。图中橙条是看完评审结果后，在所有统一加权方法中能达到的最高数。实际使用前不知道哪种权重最好。</p>
<input type="radio" name="scope" id="full" checked><label for="full">全部 138 题</label>
<input type="radio" name="scope" id="trim"><label for="trim">只看题面完整的 127 题</label>
"""
def row(name,count,den,what='bar',end=None):
 extra='' if end==None else f'<i class="unk" style="width:{100*(end-count)/den:.5f}%"></i>'
 label=str(count) if end==None or end==count else f'{count}–{end}'
 return f'<div class="row"><span>{name}</span><div class="track"><i class="{what}" style="width:{100*count/den:.5f}%"></i>{extra}</div><b>{label}</b></div>'
for panel in ('primary','uncut'):
 info=s['panel'][panel];ctrl=info['control'];inv=info['inventory'];m=inv['Y'];u=info['by']['union'];lim=u['any']['joint_max']
 Y=lim['Y'];avg=ctrl['M1_body']['Y'];q=info['topics'];n=info['paired']
 h+=f"""<section class="main {panel}"><h2>① 从 {q} 题中选出两位审者都认可的回答</h2>
 <p>{q-m} 题没有任何一份满分稿获双认可。余下 {m} 题有机会，即使事后挑选最好的统一权重，也至少漏掉 <strong>{m-Y} 题</strong>。</p>"""
 h+=row('已有合格稿的题',m,m,'avail')
 for x,y in [('B','按原规则临时稿优先'),('H','本代首选'),('short','满分稿中选最短'),('M1_body','本代正文平均概率')]:
  h+=row(y,ctrl[x]['Y'],m)
 for key,label in [('updates','只看两次更新的变化'),('nonnegative','三代非负加权'),('any','三代任意加权')]:
  h+=row(label,u[key]['joint_max']['Y'],m,'theory')
 h+=f"""<small>横条的上端是 {m}，分母仍是 {q}。橙条含三种计分单位，全体题目只能共用一种。双认可只指两份同家族 AI 独立审读一致。</small>
 <h2>② 拿掉一列读数，保留所有回答</h2>"""
 for key,label in [('without_M0','只留本代和临时'),('without_M1','只留前代和临时'),('without_Mf1','只留前代和本代'),('M1_and_tokens','只留本代和长度')]:
  h+=row(label,s['posthoc_subfamilies'][panel][key]['union']['Y'],m,'theory')
 h+=f"""<p>即使只留本代和长度，仍然可以用临时模型早已写出的答卷。这里看的是选稿信息，不能据此推断少生成一批答卷会怎样。</p>
 <h2>③ 加回原反例，证据齐全的好配对有多少</h2>
 <p>{n} 题有可核查反例。示范获双认可、反例获双否、两人直接比较都选示范，三项缺一不可。实色表示有票，斜线表示直接比较缺失时，最乐观可能补上的数。</p>"""
 fmax=inv['Fpossible']
 for key,label in [('H','本代首选'),('B','原规则临时稿优先'),('M1_body','本代正文平均概率')]:
  h+=row(label,ctrl[key]['F'],fmax,end=ctrl[key]['Fpossible'])
 h+=row('三代任意加权的上限',lim['F'],fmax,'theory',lim['Fpossible'])
 h+=row('能逐题挑对的上限',inv['F'],fmax,'avail',fmax)
 h+=f"""<small>横条上端为 {fmax}。任意加权的两端是两次各取最大值，可能来自不同选法。缺票的答案既不能算输，也不能算赢。</small>
 <div class="note">整批共有 {u['any']['vectors']:,} 种不同选法。{u['any']['nominal_all']} 种能同时超过五个参照并达到名义配对标准。全部用旧题事后计算，没有独立确认。</div></section>"""
h+='<footer>离线图表，可在顶部切换范围。所有“概率”均指对数概率。<a href="REPORT.md">方法、证据与限制</a>　<a href="summary.json">数字</a></footer></main></html>\n'
p=R/'index.html'
if p.exists():assert p.read_text()==h
else:p.write_text(h)
from html.parser import HTMLParser
class Validator(HTMLParser):
 def __init__(self):
  super().__init__();self.count=Counter()
 def handle_starttag(self,tag,a):
  now=dict(a);self.count[tag]+=1
  if tag=='div'and now.get('class')=='row':self.count['rows']+=1
  if tag=='i':
   v=float(now['style'][6:-1]);assert 0<=v<=100
  assert tag not in ('script','iframe','form','link','img')
z=Validator();z.feed(h);z.close()
assert z.count['rows']==34 and z.count['input']==2 and z.count['section']==2
print(sha(p),z.count['rows'],'rows, self-contained')

