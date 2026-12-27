"""Static, inline-only figure, no scripts, remote fonts or per-answer identifiers."""
from pathlib import Path
from html.parser import HTMLParser
import json,re
R=Path(__file__).resolve().parents[1]
load=lambda name:json.loads((R/name).read_bytes())
data=load('summary.json')['breakdown']
s=load('checks/direct.json')['matrices']
assert load('checks/independent.json')['verified']
units=[('t1','1 个词元'),('t8','8 个词元'),('t32','32 个词元'),('shorter','读到较短稿末尾'),('body','各读完正文'),('natural','加结束符')]
styles="""
*{box-sizing:border-box}body{font:16px/1.7 system-ui,'Noto Sans SC',sans-serif;background:#f6f5ef;color:#173539;margin:0}main{max-width:870px;margin:auto;padding:36px 24px 52px}
header{border-top:4px solid #253f42;letter-spacing:.1em;font:600 13px/3 monospace}
h1,h2{line-height:1.32;font-weight:730;letter-spacing:-.02em}
h1{font-size:clamp(26px,4.6vw,39px);margin:18px 0}h2{font-size:22px;margin:26px 0 8px}p{margin:12px 0}
.panel{border:1px solid #d4dcd7;padding:18px 22px 24px;border-radius:13px;background:#fff}
label{cursor:pointer;display:inline-block;padding:3px 9px;margin-right:4px;border-radius:6px;border:1px solid #cbd7d4;font-size:14px;margin-bottom:7px}
input{position:absolute;opacity:0;width:1px;height:1px}input:checked+label{color:white;background:#23454b;border-color:#23454b}
input:focus-visible+label{outline:3px solid #177dba;outline-offset:2px}.frame{display:none;padding-top:10px}
.row{display:grid;grid-template-columns:5em auto 4em;gap:10px;align-items:center;margin:15px 0}
.meter{background:#eff2ef;border-radius:3px;position:relative;height:23px}.meter:after{content:'';height:32px;width:1px;position:absolute;left:50%;top:-4px;background:#414544}
.fill{background:#067565;display:block;height:23px;border-radius:3px}.paper{background:#bc6326}
strong{font-size:19px;text-align:right;font-variant-numeric:tabular-nums}
.foot{color:#455f62;font-size:14px}a{color:#075e67}table{width:100%;border-collapse:collapse;font-size:15px}th,td{padding:7px;text-align:right;border-bottom:1px solid #cfdbd6;vertical-align:middle;font-variant-numeric:tabular-nums}td:first-child,th:first-child{text-align:left}
.grid{margin-top:10px;display:grid;grid-template-columns:repeat(19,1fr);gap:4px;max-width:560px}.grid i{aspect-ratio:1;border-radius:2px;background:#b1472b}
@media(max-width:540px){main{padding:14px 12px 30px}.panel{padding:15px}.row{grid-template-columns:4.6em auto 3.7em;gap:7px}strong{font-size:17px}.grid{gap:2px}label{font-size:13px}td,th{font-size:14px;padding:6px 3px}}
@media print{.frame{display:none!important}#panel-t32{display:block!important}label{display:none}*{print-color-adjust:exact}}
"""
def percent(v):return f"{100*v:.1f}%"
def item(v,t,col):
 return f'<div class="row"><span>{t}</span><div class="meter"><span class="fill {col}" style="width:{100*v:.6f}%"></span></div><strong>{percent(v)}</strong></div>'
keys=panels=records=''
for name,lab in units:
 z=data[name]['four'];assert z['gap']['topics']==40
 styles+=f'#id-{name}:checked~#panel-{name}'+'{display:block}\n'
 mark=' checked'if name=='t32'else''
 keys+=f'<input id="id-{name}" type="radio" name="length"{mark}><label for="id-{name}">{lab}</label>'
 panels+=f'<section class="frame" id="panel-{name}">'
 for attr,n,c in [('S','认出来源',''),('Q','选好答案','paper')]:
  panels+=item(z[attr]['mean'],n,c)
 panels+=f'<div class="foot">黑线为随机二选一的 50% 参照。两项相差 {z["gap"]["mean"]*100:.1f} 个百分点，按题重抽 95% 区间为 {z["gap"]["ci95"][0]*100:.1f} 至 {z["gap"]["ci95"][1]*100:.1f}。</div>'
 panels+=f'<p>临时稿不合格、本代稿合格时，增幅仍偏向临时稿的比例为 <b>{percent(z["conflict"]["mean"])}</b>。</p></section>'
 records+='<tr><td>'+lab+'</td>'+''.join('<td>'+percent(z[k]['mean'])+'</td>'for k in ['S','Q','conflict'])+'</tr>'
n=s['body_all']['H']['B'];assert n==38 and not s['body_all']['H']['H']
html=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>能认出哪代写的，也能认出哪篇写得好吗？</title><style>{styles}</style><main><header>TSR　/　DREAM　　2026.12.27</header>
<h1>能认出哪代写的，也能认出哪篇写得好吗？</h1>
<p>我们让同一个模型多学一步，再看两代各自写的答卷。给每篇稿逐词计算，这次更新让模型写出它的可能性提高了多少。看谁的增幅大，往往能认出作者，却难分出好坏。</p>
<h2>把两种判断分开看</h2>
<p>40 道题上，两代各自都有双认可和双否的满分稿。认来源时比较同一质量等级的两代稿；选好稿时比较同一代的好坏稿。数值为先在题内比较，再对题等权的比例。</p>
<div class="panel">
<div class="foot">切换正文读到的位置。事先指定的主项是 32 个词元。</div>
{keys}{panels}
<details><summary>查看六种口径</summary><table><thead><tr><th>读到哪里</th><th>认来源</th><th>选好稿</th><th>偏向差的临时稿</th></tr></thead><tbody>{records}</tbody></table></details></div>
<h2>放回当时的两份首选，能救回几题？</h2>
<p>另有 126 道题能查到原首选之间的直接比较。其中两位审读者都认为本代稿更好的有 38 题。下方每格代表一道这样的题，红色表示按整篇增幅会选错。</p>
<div class="grid" role="img" aria-label="38 题全部偏向临时稿">{'<i></i>'*n}</div>
<p>38 题里救回 <b>0</b> 题。反过来，在两位审读者都支持临时稿的 39 题里，会丢掉 <b>2</b> 题。其余 49 题没有一致赢家，不计胜负。</p>
<p class="foot">两个切片有重合。首选对照保留入训原稿，40 题的主项排除入训原稿。评判依据是同家族 AI 的独立会话，在已阅开发题上做机制分析。这些结果不说明新一轮模型训练会变好或变差。</p>
<a href="REPORT.md">核对报告</a>　<a href="summary.json">汇总数据</a>　<a href="REPLAY.md">计算定义</a></main></html>"""
html=html.replace('两代稿；选好稿','两代稿。选好稿')
class Validate(HTMLParser):
 def __init__(self):super().__init__();self.tags=[];self.ids=set()
 def handle_starttag(self,tag,attrs):
  self.tags.append(tag);u=dict(attrs)
  if 'id'in u:assert u['id']not in self.ids;self.ids.add(u['id'])
  if 'href'in u:assert (R/u['href']).is_file()
  if 'src'in u:raise AssertionError()
v=Validate();v.feed(html)
assert not 'script'in v.tags and v.tags.count('input')==v.tags.count('section')==6 and v.tags.count('i')==38
for k,_ in units:assert {'panel-'+k,'id-'+k}<=v.ids
p=R/'index.html'
if p.exists():assert p.read_text()==html
else:p.write_text(html)
print('figures',len(units))
