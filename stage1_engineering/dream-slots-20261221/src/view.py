"""A compact chart of same-seed sensitivity, with no raw question or reply content."""
from pathlib import Path
import sys
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
counts=get('checks/counts.json')
first=get('checks/first.json')['aggregate']
cost=get('checks/early.json')
assert get('checks/early-independent.json')['verified'] and get('checks/independent.json')['verified']
def interval(x,sign=False):
 return (' 至 '.join(f'{y:+d}' if sign else str(y) for y in x[:1 if x[0]==x[1] else 2])).replace('-','−')
def check_first():
 n=0
 for line in (R/'FIRST.md').read_text().splitlines():
  if not line.startswith('|') or not line.split('|')[1].isdigit():continue
  s=line.split('|')[1:-1];idx=int(s[0]);raw=first['all'][idx-1]
  assert len(s)==7
  for k,m in enumerate(['score','found']):
   for j,c in enumerate(['h','b','delta']):
    t=s[1+k*3+j]
    assert t==(interval(raw[m][c],c=='delta') if c=='delta' else interval(raw[m][c]).replace(' 至 ','–')),(s,k,j)
    n+=1
 assert n==42
 return n
def chart(k):
 metric='hit' if k=='exist' else 'top'
 cols=['all','concept','plan','creative']
 card=[]
 for group,name in zip(cols,['全部问题','概念解释','计划','创意']):
  z=counts['grouped'][group];u=z[metric];a,b=u['common']['delta'];orig=u['full']['delta'][0]
  assert min(a,orig)>=-40 and max(b,orig)<=40
  card.append(f'<div class="row"><div><strong>{name}</strong><small>{z["n"]} 题</small></div><div class="track"><i style="left:{(40+a)*1.25}%;width:{max(.6,(b-a)*1.25)}%"></i><b style="left:{(40+orig)*1.25}%"></b></div><span>{interval([orig,orig],True)}<small>{interval([a,b],True)}</small></span></div>')
 return '<section class="'+k+'"><div class="hdr"><span>题组</span><span class="scale"><span>−40</span><span>0</span><span>+40</span></span><span>原来 / 对齐后</span></div>'+''.join(card)+'</section>'
def lane(i):
 a=counts['motion'][i]
 amounts=[(d,a['table'].get((key+'/no') if i=='10' else ('no/'+key),0)) for d,key in zip(['有','待定','没有'],['yes','maybe','no'])]
 assert sum(v for k,v in amounts)==a['n']
 pieces=''.join(f'<div class="cell v{j}" style="width:{100*n/a["n"]:.6f}%">{n}</div>' for j,(k,n) in enumerate(amounts) if n)
 return '<div class="lane"><span>'+('本代独有' if i=='10' else '临时独有')+f' · {a["n"]} 题</span><div class="stripe">'+pieces+'</div></div>'
html='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>同题同次的 459 道对照</title>
<style>
*{box-sizing:border-box} body{margin:auto;padding:26px 16px 55px;max-width:870px;font:16px/1.65 system-ui,sans-serif;color:#20394b;background:#f4f6f4}h1,h2{line-height:1.28;margin:14px 0}h1{font-size:clamp(25px,4vw,35px)}h2{font-size:22px}p{margin:8px 0 16px}
article{margin:23px 0;border:1px solid #dde1df;border-radius:14px;background:white;padding:clamp(12px,3vw,24px)}a{color:#165e74} small{display:block;color:#49666f;font-size:14px}input{position:absolute;opacity:0}label{display:inline-block;cursor:pointer;padding:7px 11px;border:1px solid #bbb;border-radius:8px;margin:0 4px 6px 0;font-weight:600}input:checked+label{background:#153c51;color:white}input:focus-visible+label{outline:3px solid #c16538}section,.explain{display:none}#e:checked~.exist,#s:checked~.chosen{display:block}
.row,.hdr{display:grid;grid-template-columns:80px 1fr 110px;align-items:center;gap:10px;text-align:right;margin:17px 0}.row>div:first-child,.hdr>span:first-child{text-align:left}.hdr,.scale {font-size:13px;color:#52666d}.scale{display:flex;justify-content:space-between}.row span{font-weight:bold;color:#a1411c}.row span small{color:#006759}
.track{position:relative;height:26px;background:linear-gradient(90deg,#eff3f2 49.6%,#718c92 49.7% 50.3%,#eff3f2 50.4%)}.track i{height:11px;top:13px;background:#007c69;position:absolute;border-radius:5px}.track b{height:12px;width:12px;top:0;border-radius:50%;position:absolute;transform:translateX(-50%);background:#bd5424}.explain{background:#f4f6f4;padding:10px 14px;border-radius:7px}.lane{margin-top:12px}.stripe{display:flex;border-radius:6px;overflow:hidden;font-weight:bold}.cell{text-align:center;font-size:14px;color:white;padding-block:4px}.v0{background:#116d63}.v1{background:#ffdc89;color:#513316}.v2{background:#784663}
@media(max-width:520px){.row,.hdr{grid-template-columns:68px 1fr 86px;gap:5px}.row span small,.hdr{font-size:12px}.row{font-size:14px}label{font-size:14px}} </style></head>
<body><small>TSR · 开发档案　/　459 题　/　每题各写七次</small>
<h1>多交出了好答案，为什么还有更多题找不到好稿？</h1>
<p>本代模型和临时训练后的模型拿到相同题面和抽样编号。好稿要满足使用要求，并获两名隔离 AI 审者认可。看下面两个不同的问题。</p>
<article><input type="radio" name="panel" id="e" checked><label for="e">写出的稿中有没有</label><input type="radio" name="panel" id="s"><label for="s">最后选中的好不好</label>
<p><small>临时模型减本代，按题计。橙点表示原七次的差。绿条只计算两边都合规的相同位置，未审答案给出从最不利到最有利的范围。右侧较好。</small></p>
'''+chart('exist')+chart('chosen')+'''
<div class="explain exist">原先至少一份好稿的题从 311 减到 290。对齐后净差可为 −15 至 +35 题，方向未定。</div>
<div class="explain chosen">原先实际交出的好稿从 178 增到 190。对齐后在本批稿里仍至少多 2 题，最多多 40 题。换一批题的统计区间仍包含零。</div></article>
<article><h2>看原来只有一边写出好稿的题</h2>
<p>两边只留下同时合规的抽样编号。合格稿是否依然存在？</p>
<small>从左至右依次为仍有、未确定、已没有。每一行独立按 100% 展开。</small>'''+lane('10')+lane('01')+'''
<p>44 减 23 得到的 21 题净差中，12 至 18 题的部分只在对方回答超长的位置有合格稿。另有 3 至 9 题的差仍能留在共同位置。原先两边都有的 267 题还有可能在对齐后转为单侧，所以这两行不能替代上图。</p></article>
<small>本图使用已存的文本标识、档位及质量票，未重跑模型。对齐按生成后的状态筛选，不能预测改变长度限制的效果。</small>
<p><a href="REPORT.md">核对报告</a>　<a href="FIRST.md">第一次作答</a>　<a href="COST.md">计算量</a>　<a href="REPLAY.md">复算证据</a></p></body></html>
'''
class Validator(HTMLParser):
 def __init__(self):super().__init__();self.targets=set();self.names=set();self.links=set();self.n=0
 def handle_starttag(self,tag,attrs):
  kv=dict(attrs);assert 'src' not in kv and tag!='script'
  if tag=='input':self.names.add(kv['id'])
  if tag=='label':self.targets.add(kv['for'])
  if kv.get('class')=='row':self.n+=1
  if tag=='a':assert (R/kv['href']).is_file();self.links.add(kv['href'])
v=Validator();v.feed(html)
assert v.n==8 and v.targets==v.names=={'e','s'} and len(v.links)==4
p=R/'index.html'
if p.exists():assert p.read_text()==html
else:
 with p.open('x') as w:w.write(html)
save('checks/chart.json',dict(rows=v.n,table_cells=check_first(),links=sorted(v.links),html=f(p),source=f(Path(__file__))))
print('checked',v.n,'chart rows and',check_first(),'FIRST.md cells')

