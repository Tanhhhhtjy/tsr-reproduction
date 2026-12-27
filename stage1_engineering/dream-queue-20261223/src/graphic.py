"""Static CSS panel switch, no analytics, links to source tables."""
from pathlib import Path
import sys
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
s=get('summary.json')
sections=[
 ('matched','每题名额相同','每题已有几份本代合规稿，就最多查几份。找到一份两位审者都认可的回答就停。'),
 ('seven','每题可补满七份','本代凑不够七份时，允许把已有的临时稿补进空位。两代方案实际检查的答卷更多。'),
 ('global','总共检查 1,553 份','允许补位，所有题先各查第一份，再查仍然需要的第二份，依此类推。末轮名额不够，按等概率抽签取期望。')]
h="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>检查同样多的答卷，混用两代能多找到好稿吗</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f6f4ee;color:#203448;font:16px/1.65 system-ui,sans-serif}main{width:min(930px,100%);margin:auto;padding:4vmin}h1{font-size:clamp(28px,5vw,42px);line-height:1.3;margin:.4em 0}h2{font-size:20px;margin:0 0 .6em}p{margin:.5em 0 1em}section,article{background:#fff;padding:1.25em;border:1px solid #e2dfd3;border-radius:16px;margin:1em 0}label{display:inline-block;cursor:pointer;margin:.3em .8em .3em .25em;font-weight:600}input{accent-color:#155e61;width:17px;height:17px;vertical-align:middle}section{display:none}
#matched:checked~.matched,#seven:checked~.seven,#global:checked~.global{display:block}
small,footer,header{color:#455a67;font-size:.92em}strong,a{color:#08605a}
table{width:100%;border-collapse:collapse;margin-bottom:1em;font-variant-numeric:tabular-nums}td,th{border-bottom:1px solid #e1e2da;padding:.6em;text-align:right}td:first-child,th:first-child{text-align:left}tbody tr:first-child{background:#ebf4f2}table b{color:#075952}.lane{margin:.4em 0;color:#49606b;font-size:14px}svg{width:100%;height:auto;display:block}aside{color:#774316;border-left:4px solid #b86d22;padding:10px 14px;background:#fff6e9}
@media(max-width:580px){th,td{font-size:13px;padding:.5em .13em}section,article{padding:.85em}p,aside{font-size:15px}}
</style>
<main><header>TSR　/　459 道旧开发题　·　复核成本</header>
<h1>同样多看几份，值得穿插临时模型的回答吗？</h1>
<p>本代和临时模型都已经写过七次。我们拿旧记录复原三种查看顺序。切换下面的预算口径，看看多找到的好稿从哪里来。</p>
"""
for i,(code,title,desc) in enumerate(sections):
 h+=f'<input type="radio" name="scope" id="{code}"'+(' checked' if not i else '')+f'><label for="{code}">{title}</label> '
notes=['交替两代各少找到 4 题。虽然少查了 12 或 33 份，但回答更长，总字数仍然增加。','多出 172 个可用位置，实际多读 62 或 41 份，分别多找到 4 或 2 题。','两种顺序第六轮结束时都找到 305 题。第七轮各剩 145 题，名额只够再查 83 或 104 题。']
for i,(code,title,desc)in enumerate(sections):
 h+=f'<section class="{code}"><h2>{title}</h2><p>{desc}</p><table><thead><tr><th>顺序</th><th>找到好稿的题</th><th>查了几份</th><th>万字符</th></tr></thead><tbody>'
 for key,name in [('H','只看本代'),('HT','本代先看'),('TH','临时先看')]:
  r=s['ancillary']['volume'][code][key]
  v=r['dual']
  tip=f'{v:.2f}' if v!=int(v)else str(int(v))
  h+=f'<tr><td>{name}</td><td><b>{tip}</b></td><td>{r["reads"]:,.0f}</td><td>{r["chars"]/10000:.1f}</td></tr>'
 h+='</tbody></table><aside>'+notes[i]+'</aside></section>'
h+="""
<article><h2>从看第一份，到每题最多看七份</h2>
<p class="lane">每题名额以本代已有合规稿数为上限。纵轴从 160 题起。深蓝色为只看本代，绿色和橙色为轮流看两代。</p>
<svg viewBox="0 0 710 340" role="img" aria-label="首轮从本代开始为178题，从临时开始为194题，第七轮只看本代311，交替均为307。">
"""
for count in (160,200,240,280,320):
 y=266-(count-160)*1.45
 h+=f'<text x="14" y="{y+5}" fill="#435764" font-size="16">{count}</text><line x1="55" x2="656" y1="{y}" y2="{y}" stroke="#ddd"/>'
for k in range(1,8):h+=f'<text x="{55+97*(k-1)}" y="293" text-anchor="middle" font-size="17">{k}</text>'
for j,(tag,tone,label)in enumerate([('H','#1b3755','只看本代'),('HT','#147c64','本代先看'),('TH','#bd5c1b','临时先看')]):
 arr=[s['curves'][str(k)][tag]['dual']for k in range(1,8)]
 pts=[(55+i*97,266-(v-160)*1.45)for i,v in enumerate(arr)]
 defs=' '.join(str(x)+','+str(y)for x,y in pts)
 line=['',' stroke-dasharray="9 5"',' stroke-dasharray="3 4"'][j]
 h+=f'<polyline points="{defs}" fill="none" stroke="{tone}" stroke-width="3"{line}/>'
 for k,(x,y)in enumerate(pts):
  h+=f'<circle cx="{x}" cy="{y}" r="{6-j*1.6}" fill="{tone}"><title>{label}，查到第{k+1}份为{arr[k]}题</title></circle>'
 x=52+j*205
 h+=f'<text x="{x}" y="328" fill="{tone}" font-size="17">{label}　{arr[0]} → {arr[-1]}</text>'
h+='''</svg>
<p><strong>能找到一份不代表自动选得出。</strong>这里按两位同家族 AI 审者都认可才停。生成费用另算，两代交替依赖额外 3,213 次旧作答。</p></article>
<footer>旧开发材料，只对这批答卷、放行规则与原核对顺序负责。<a href="REPORT.md">方法及限制</a>　<a href="summary.json">汇总数字</a>　<a href="../dream-envelope-20261223/index.html">另看概率选稿上限</a></footer></main></html>
'''
p=R/'index.html'
if p.exists():assert p.read_text()==h
else:p.write_text(h)
class Check(HTMLParser):
 def __init__(self):
  super().__init__();self.c=Counter()
 def handle_starttag(self,tag,a):
  assert tag not in ('script','iframe','img','link')
  self.c[tag]+=1
  if tag=='a':assert (R/dict(a)['href']).is_file()or dict(a)['href']=='REPORT.md'
z=Check();z.feed(h);z.close()
assert z.c['circle']==21 and z.c['input']==z.c['section']==3 and z.c['tr']==12
print(sha(p),'3 offline budgets; 21 points checked')

