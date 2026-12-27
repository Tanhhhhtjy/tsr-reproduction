"""Portable, offline summary. The three tabs take values only from verified records."""
from pathlib import Path
import sys
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
s=get('summary.json')
assert s['verified'] and s['complete']
config=[('h4t3','本代 4 份，临时 3 份'),('h3t4','本代 3 份，临时 4 份'),('h7t7','两边各 7 份')]
parts=['''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>七次作答里，有多少差别是由平局决定的</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f6f5ef;color:#162d40;font:16px/1.6 system-ui,"Noto Sans CJK SC",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:960px;margin:auto;padding:1.5rem 4vw 3em}h1{font-size:clamp(1.7rem,4vw,2.6rem);line-height:1.25;margin:16px 0 12px;letter-spacing:-.02em}header,footer,small{color:#4b6268;font-size:.9em}h2{font-size:1.2rem;margin:0 0 .65em}p{margin:.6rem 0 1.15rem}
.card,section{margin:1rem 0;padding:clamp(1rem,3vw,2rem);background:#fff;border-radius:14px;border:1px solid #d9dedb}
label{display:inline-block;margin-right:12px;cursor:pointer;line-height:2.4em}input{accent-color:#006851}
input:checked+label{font-weight:750;color:#006851}section{display:none}
#h4t3:checked~.h4t3,#h3t4:checked~.h3t4,#h7t7:checked~.h7t7{display:block}
.line{display:grid;grid-template-columns:1fr auto;gap:8px 18px;align-items:center}.rail{height:12px;background:#eaeef0;border-radius:4px;grid-column:1/-1;margin:0 0 1.1rem;overflow:hidden}
span.fill{background:#365977;display:block;height:100%}span.green{background:#08765d}
b{color:#006851}strong{font-size:1.2em}a{color:#006851}.map{display:flex;flex-wrap:wrap;gap:.7em;margin:1.4em 0}.map>div{border-radius:6px;padding:.7em;flex:1 1 120px;background:#f4f5f5}.map .won{background:#ddf3ea}.map .lost{background:#fbe9da}.map strong{display:block;font-size:1.6em}
ol{padding-left:1.2em;margin:.5rem auto 1rem}li{margin-bottom:.35em}
@media print{section{display:block;break-inside:avoid}label,input{display:none}}
</style>
<main><header>TSR　/　Dream　 ·　459 道已审开发题　 ·　2026 年 12 月 23 日</header>
<h1>把七次作答分给两个模型，<br>最后是谁说了算？</h1>
<p>本代模型和临时训练过一次的模型各写几份，由本代模型评分。只把两位独立 AI 审读者都愿意拿来当示范的答案算作合格。切换作答名额，看看同分时优先拿谁，会交出多少份合格答卷。</p>''']
for j,(tag,text)in enumerate(config):
 parts.append(f'<input id="{tag}" type="radio" name="choice"'+(' checked'if j==0 else'')+f'><label for="{tag}">{text}</label>')
def bar(label,x,bound,green=False):
 return f'<div class="line"><span>{label}</span><strong>{x:,}</strong><div class="rail"><span class="fill'+(' green'if green else'')+f'" style="width:{100*x/bound:.5f}%"></span></div></div>'
for key,label in config:
 group=s['priority'][key];p=group['paired'];a=s['paired'][key]['fixed'];cases=group['cuts']['tie']['n']
 parts.append(f'<section class="{key}"><h2>{label} · 题数从 0 到 459</h2>')
 for j,text in enumerate(['原来只看本代七份','用选定的这些稿，打平优先本代','同一批稿，打平优先临时']):
  ind=[0,2,3][j];lo,hi=group['total']['Y'+str(ind)];assert lo==hi
  parts.append(bar(text,lo,459,ind==3))
 parts.append(f'<p>后两种挑法在 <b>{cases}</b> 道打平的题上选了不同答卷。这些题里发生了下面四种情况。</p><div class="map">')
 for case,tone,what in [('ny','won','换到合格稿'),('yn','lost','丢掉合格稿'),('yy','','两稿都合格'),('nn','','两稿都未过')]:
  parts.append(f'<div class="{tone}"><strong>{p[case]}</strong>{what}</div>')
 assert sum(p.values())==cases and a['delta']==p['ny']-p['yn']
 low,high=a['bootstrap95']
 parts.append(f'</div><p>同分改选临时稿后净多 <b>{a["delta"]} 题</b>。按题重抽的差值 95% 区间为 {low} 至 +{high} 题，跨过零。仅凭这批题，不能确定新题也会获益。</p><small>两稿都未过包括审读意见未统一。两份分别被认可不代表直接比较时分不出高低。</small></section>')
parts.append('''<article class="card"><h2>如果只想交出原先两边各七份的首选</h2><p>先让临时模型作答，找到第一份合规满分稿就停。七份都找不到才看本代。下面是复现同一批最终交稿时，用到多少次已有作答。</p>''')
for key,title in [('both_all','两边写满，各七次'),('block','每侧累计到 1、2、4、7 时判断'),('one','每份都判断一次')]:
 parts.append(bar(title,s['stop']['work'][key]['g'],6426,key=='one'))
parts.append('''<p>457 份回答的原文指纹完全相同，另 2 题始终没有合规答卷。逐份判断时，359 题只用一次，9 题超过七次。需要完整候选、反例或训练时不能这么省。</p>
<small>只计算旧记录中的作答次数。没有实测加速，未把模型训练和切换当作免费。</small></article>
<footer>同协议重建的 Llama 3.1 8B · 原开发题与旧审读，不是新的独立检验。<br><a href="REPORT.md">逐项结果</a>　<a href="REPLAY.md">复算</a>　<a href="summary.json">原始计数摘要</a></footer></main></html>''')
s='\n'.join(parts)+'\n'
class Validator(HTMLParser):
 def __init__(self):
  super().__init__();self.names=[];self.views=[];self.labels=[];self.count=0;self.width=[]
 def handle_starttag(self,tag,attr):
  m=dict(attr)
  if tag=='input':self.names.append(m['id']);self.count+=int('checked'in m)
  if tag=='section':self.views.append(m['class'])
  if tag=='label':self.labels.append(m['for'])
  if 'style'in m:self.width.append(float(m['style'].split(':')[1].rstrip('%')))
  assert tag not in ('script','img','iframe')
a=Validator();a.feed(s);a.close()
assert a.names==a.views==a.labels==[k for k,_ in config] and a.count==1
assert len(a.width)==12 and max(a.width)==100 and min(a.width)>0
file=R/'index.html'
if file.exists():assert file.read_bytes()==s.encode()
else:
 with file.open('xb')as f:f.write(s.encode())
print('offline views',len(a.names),'bars',len(a.width),'sha256',sha(file))
