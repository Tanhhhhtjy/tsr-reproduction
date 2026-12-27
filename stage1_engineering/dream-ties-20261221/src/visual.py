"""Offline figure and table, computed directly from each archived history row, no remote code."""
from pathlib import Path
import os,json,hashlib,math
from html.parser import HTMLParser
R=Path(__file__).resolve().parents[1]
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(s):return json.loads((R/'checks'/f'{s}.json').read_bytes())
def save(p,s):
 if not p.exists():p.write_text(s)
 assert p.read_text()==s
r=get('reserve');order=get('order');ledger=get('reserve-rows')
assert get('reserve-independent')['verified']
def render(key):
 d=r['summary'][key];o=order['result'][key]
 q=[x for x in ledger if key=='all' or x['all5']]
 n=len(q);assert n==d['n']==o['n']
 first=sum(t['picked'] for t in q);now=d['alt_found'];later=d['next_found']
 coming=[sum(0<t['got_at']<=i for t in q) for i in range(1,8)]
 full=[sum(0<t['got_at']<=i or t['next']=='Y' for t in q) for i in range(1,8)]
 assert coming==d['ceiling_at_seven']['cumulative']
 assert full==o['available_with_current_prefix_and_later']
 intersection=d['both_extra'];diff=later-now
 assert later==o['later_added_already_current']+o['later_added_nowhere_current']
 extra=o['later_added_nowhere_current'];already=o['later_added_already_current']
 extra_later=already-intersection
 assert extra_later==sum(x['next_only'] and x['got_at']>2 for x in q)
 loss=d['blind_swap_if_available']['later']['loss_min']
 assert loss==sum(t['picked'] and t['next'] in ('U','N') for t in q)
 gain=later-loss
 assert gain==d['blind_swap_if_available']['later']['net_min']==d['blind_swap_if_available']['later']['net_max']
 strip=''
 for value,label,cl in [(intersection,'本代再看一份也找到','a'),(extra_later,'本代稍后才找到','b'),(extra,'本代七次都没有','c')]:
  strip+=f'<div class="legend"><b>{value}</b><span>{label}</span><i class="{cl}" style="width:{value/later*100:.4f}%"></i></div>'
 bars=''
 for txt,v,cls in [('首选后多看一份本代稿',first+now,'a'),('首选后看临时模型首选',first+later,'c')]:
  bars+=f'<div class="bar"><div>{txt} <strong>{v} <small>/ {n}</small></strong></div><div class="track"><div class="initial" style="width:{first/n*100:.5f}%"></div><div class="{cls}" style="width:{(v-first)/n*100:.5f}%"></div></div></div>'
 grid=''
 for k,(a,b) in enumerate(zip(coming,full),1):
  assert b-a==o['marginal_later_vs_prefix'][k-1]
  grid+=f'<tr data-view="{key}" data-k="{k}" data-n="{a}" data-t="{b}"><th scope="row">{k}</th><td><div class="smalltrack"><i class="a" style="width:{100*a/n:.3f}%"></i><i class="c" style="width:{100*(b-a)/n:.3f}%"></i></div></td><td>{a}</td><td>{b}</td><td>+{b-a}</td></tr>'
 ci=d['ci']
 label='全部 459 题' if key=='all' else '本代至少两份合规稿且全满分的 318 题'
 return f"""<article class="{key}">
 <h2>{label}</h2>
 <header><div class="numbers"><span>{first} 道</span>原首选已合格</div><div class="numbers"><span>+{later} 道</span>原首选未过，临时首选合格</div><div class="numbers"><span>其中 {extra} 道</span>本代七次里没找到合格答案</div></header>
 <section><h3>同样最多看两份，能多找到几题？</h3>
 <p>从手头七份里多看一份，与多看临时模型的首选相比，后者多覆盖 <b>{diff} 题</b>。按题重抽的差值区间从 {ci[0]} 到 +{ci[1]}，没有把两种补法的差距测准。</p>
 {bars}
 <p class="fine">灰蓝为首选已合格，彩色为新增。两种来源都能补 {intersection} 题，只有本代另一份能补 {d['only_same']} 题，只有临时首选能补 {d['only_later']} 题，均未补上 {d['neither']} 题。</p>
 </section>
 <section><h3>临时模型补上的 {later} 题，本代七稿里能找到吗？</h3><div class="legends">{strip}</div>
 <p>本代已有合格回答的占 {already}/{later}。前两项的区别取决于当时封存的查阅次序。第三项是这一批已有答案之外的补充。</p>
 <div class="sum"><span>如果有临时首选就换，没交稿就保留</span><strong>{already} + {extra} − {loss} = {gain:+d} 题</strong><p>前两项合计是换好。减去的 {loss} 题原先合格，替换后失去双认可。训练时未必能识别哪一题会换坏。</p></div>
 </section>
 <section><h3>多查几份本代稿，临时首选还补多少？</h3><p>先按原审读次序看本代合规稿，在这个基础上再多看一份临时首选。每行只比较同一批问题，增加了一个查阅位置。</p>
 <table><thead><tr><th>本代<br>最多看</th><th>覆盖题数</th><th>只看<br>本代</th><th>加临时<br>首选</th><th>多补</th></tr></thead><tbody>{grid}</tbody></table>
 <p class="fine">绿色为本代前几份里能找到合格答案的题数。橙色为临时首选另外补上的题。每行都按 {n} 道作分母。阅读位置按首选在先、余稿按当时封存的哈希次序。越早找到就可以停。</p>
 </section></article>"""
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
first=render('all');second=render('full')
html="""<!doctype html><html lang="zh-Hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>临时模型多找到了什么？</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f4ed;color:#20333b;font:17px/1.7 system-ui,"PingFang SC","Microsoft YaHei",sans-serif}main{max-width:920px;padding:40px 30px;margin:auto}h1,h2,h3,header,th,.sum,.bar,.legend{line-height:1.4}h1{font-size:clamp(28px,4.4vw,46px);margin:12px 0}h2{font-size:17px;margin:24px 0 10px}h3{font-size:23px;margin:0}section{background:white;border:1px solid #d4dad4;margin:18px 0;padding:28px;border-radius:14px}
a{color:#125564}small,.fine,footer{color:#475e66;font-size:14px}header,.legends{display:grid;grid-template-columns:repeat(3,1fr);gap:16px}header{background:#203940;color:white;padding:18px 26px;border-radius:14px}span,.numbers{font-size:15px}.numbers span{display:block;color:#fae7a4;font-size:25px;font-weight:720;margin-bottom:4px}
label{display:inline-block;border:1px solid #697a7d;background:white;border-radius:24px;padding:6px 15px;cursor:pointer;margin:6px 7px 0 0}input{position:absolute;clip-path:inset(50%);width:1px;height:1px}input:checked+label{background:#144a5b;color:white}input:focus-visible+label{outline:3px solid #ae5008}article{display:none}#all:checked~.all,#full:checked~.full{display:block}
.b{background:#5b7185}.c{background:#c75a22}.a{background:#167361}.initial{background:#89a0aa}
.bar{margin:20px 0}.bar strong{float:right}.track,.smalltrack{display:flex;background:#eff0eb;border-radius:5px;height:18px;overflow:hidden;margin-top:8px}.smalltrack{margin:4px 0;height:12px}.legend{padding-bottom:9px}.legend b{font-size:34px;display:block;color:#194d5a}.legend i{display:block;height:6px;margin-top:10px;border-radius:3px}
.sum{margin-top:16px;padding:18px;background:#f8f1df;border-radius:10px}.sum strong{display:block;font-size:27px;margin:7px 0}.sum p{font-size:15px;margin:6px 0}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{text-align:right;padding:8px;border-top:1px solid #dce3e0}th{font-size:15px}td:nth-child(2){width:50%}th:nth-child(2){text-align:left}td:last-child{font-weight:650;color:#994419}footer{padding:6px 0 35px}
@media(max-width:610px){body{font-size:16px}main{padding:20px 12px}section{padding:15px}header{padding:15px;gap:8px;grid-template-columns:1fr}.numbers span{display:inline-block;font-size:19px;min-width:108px}.legends{grid-template-columns:1fr;gap:8px}.legend b{font-size:23px;display:inline-block;min-width:57px}td,th{padding:5px;font-size:14px}td:nth-child(2){width:27%}h3{font-size:20px}label{font-size:14px}}
@media print{article{display:block!important}article.full{break-before:page}section{break-inside:avoid}label,input{display:none}body{background:white}*{print-color-adjust:exact}}
</style></head><body><main>
<small>TSR　 / 　Llama 3.1 8B 同协议重建链　 / 　开发诊断</small><h1>多找一个模型，还是多看一份旧稿？</h1>
<p>同一道题，当前模型先写七份，再选出一份。临时模型已经在另外一批题上练过一轮，也给这道题写七份再选一份。我们沿用两名独立 AI 审读者的旧票，问给定范围里至少有一份被双方认可的题有多少。能找到和能选对是两件事。</p>
<input type="radio" id="all" name="g" checked><label for="all">全部题</label><input type="radio" id="full" name="g"><label for="full">只看本代合规稿全满分</label>
"""+first+second+"""<footer>这批题来自公开开发材料。候选的筛选和退出均沿用原规则，缺稿不补。两个模型的生成量与更新成本不同，不据此比较等算力的训练收益。<br><a href="RESERVE.md">读口径和限制</a>　<a href="checks/reserve.json">逐层数据</a>　<a href="checks/order.json">次序敏感性</a>　<a href="checks/reserve-independent.json">独立核验</a></footer></main></body></html>"""
class Verify(HTMLParser):
 def __init__(self):
  super().__init__();self.rows={};self.links=[];self.radio=[];self.labels=[]
 def handle_starttag(self,tag,attrs):
  d=dict(attrs)
  if tag=='tr' and 'data-view' in d:self.rows[d['data-view'],int(d['data-k'])]=int(d['data-n']),int(d['data-t'])
  if tag=='a':assert (R/d['href']).is_file();self.links.append(d['href'])
  if tag=='input':self.radio.append(d['id'])
  if tag=='label':self.labels.append(d['for'])
  assert tag not in ('script','iframe','link','object','img')
check=Verify();check.feed(html);check.close()
assert check.radio==check.labels==['all','full']
assert len(check.rows)==14
for (tag,n),(a,b) in check.rows.items():
 base=r['summary'][tag]['ceiling_at_seven']['cumulative'][n-1]
 assert a==base and b-a==order['result'][tag]['marginal_later_vs_prefix'][n-1]
save(R/'index.html',html)
save(R/'checks/chart.json',json.dumps(dict(rows=len(check.rows),links=check.links,views=check.radio,remote=0,html=h(R/'index.html'),script=h(Path(__file__))),sort_keys=True,indent=1)+'\n')
print('14 chart rows, 2 views and',len(check.links),'links checked')

