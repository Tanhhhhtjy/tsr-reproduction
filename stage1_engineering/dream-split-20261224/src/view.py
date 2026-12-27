import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Rebuild human inspection views from sealed rows. Generated text is HTML-escaped."""
import collections,csv,html,io
from html.parser import HTMLParser
esc=lambda z:html.escape(str(z))
def put(name,text):
 path=R/name;data=text.encode('utf-8')
 if path.exists():assert path.read_bytes()==data,name
 else:
  assert not (R/'SHA256SUMS').exists()
  with path.open('xb')as f:f.write(data)
 return digest(data)
def emit():
 s=read('summary.json');cov=read('checks/coverage.json')
 worked=s['extraction_ok']
 raw={t['uid']:t for t in read('raw/outputs.json')['rows']}
 masks={t['id']:t for t in read('checks/agreement-decisions.json')['rows']}
 groups=read('private/cross.json')
 byroot={t['group']:t for t in read('checks/by-source.json')}
 byview={t['view']:t for t in read('checks/by-state.json')}
 common='判读按两项终值完全匹配。能读出却找不到匹配稿，仍记失败。触顶、缺值和歧义均不记成功。'
 headings=dict(both='两种都过',neither='两种都没过',gain='拆开后全对',loss='合问才全对',clean='两种都读全',missing='有读数缺失')
 if worked:
  kind={'both':'both','neither':'neither','split-only':'gain','joint-only':'loss'}
  label=lambda g:kind[byroot[g]['transition']]
  stats=s['paired']['sources']
  card=[('合起来问',stats['joint'],'四次都对'),('分开问',stats['split'],'四次都对'),('拆开救回',stats['gained'],'组'),('拆开丢掉',stats['lost'],'组')]
  title='同一道题拆开做，四次都选对了吗？'
  verdict=dict(REVIEW_ONLY='达到本次复议条件，尚未在真实长文上试用。',GAIN_NOT_ESTABLISHED='没有通过配对增益检验。',BELOW_PRACTICAL_FLOOR='拆开后四次全对的组数不足 22。')[s['route']]
  sub=f'32 组全保留。分问至少 22 组全对且配对单侧 p ≤ 0.05 才进入复议。实测 p = {stats["exact_p"]:.4g}。'
  buttons=['gain','loss','neither','both']
  rows1=['题组','题面','计算类型','规则','先问','正确数目','正确颜色','合问数目','合问颜色','分问数目','分问颜色','合问选稿','分问选稿','正确稿','合问全对','分问全对','合问状态','分问状态','题面哈希']
 else:
  label=lambda g:'clean'if byroot[g]['joint']['read']==byroot[g]['split']['read']==4 else 'missing'
  card=[(a,s['coverage'][k]['readable'],'/ 128 读全')for a,k in [('合问','joint'),('分问','split')]]+[(a,s['coverage'][k]['one_or_more_invalid'],'/ 32 有缺失')for a,k in [('合问','joint'),('分问','split')]]
  title='哪些回答没能完整读出？'
  verdict='数据未达到预设的可读标准，本次不比较谁选得更好。'
  sub='两种提问方式各需至少 122 个题面返回两个可读取的终值。下面只展示读数及缺失，不公布优劣排序。'
  buttons=['missing','clean']
  rows1=['题组','题面','计算类型','规则','先问','合问可读','分问可读','合问数目','合问颜色','分问数目','分问颜色','题面哈希']
 totals=collections.Counter(label(g['source']) for g in groups)
 lines=io.StringIO();tab=csv.writer(lines,lineterminator='\n');tab.writerow(rows1)
 css="""
 *{box-sizing:border-box}body{color:#17343d;background:#f4f5f2;font:16px/1.65 system-ui,'PingFang SC','Microsoft YaHei',sans-serif;margin:0}main{max-width:944px;margin:auto;padding:40px 20px 52px}h1{font-size:clamp(24px,4.5vw,38px);line-height:1.3;margin:.5em 0}h2{font-size:21px;margin:1.3em 0 .4em}small,.muted{color:#476573}
 .eyebrow{font-weight:700;letter-spacing:.09em;font-size:13px;color:#1f635b}
 .cards{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
 .card,details.src{background:white;border:1px solid #d6e0df;border-radius:12px}
 .card{padding:16px 18px}.card b{display:block;font-size:34px;line-height:1.25;margin:4px 0;font-variant-numeric:tabular-nums}
 .notice{background:#dce9e5;padding:15px 20px;border-radius:10px;margin:22px 0}
 details.src{padding:12px 16px;margin:10px 0}
 summary{cursor:pointer}summary:focus-visible, label:focus-within{outline:2px solid #237469}
 .row{display:inline-grid;grid-template-columns:60px auto 160px;gap:10px;width:calc(100% - 30px);align-items:center;font-variant-numeric:tabular-nums}
 .chip,.cell{font-size:.85em;font-weight:600;padding:4px 9px;border-radius:8px;display:inline-block}
 .gain .chip,.good{background:#d9efe6;color:#165842}.loss .chip,.bad,.missing .chip{background:#ffecd7;color:#7c3f0e}
 .neither .chip,.blank{background:#f1efef;color:#495360}
 .both .chip,.clean .chip{background:#e5edf7;color:#345378}
 .chip{text-align:center}.option~label{margin-right:5px;display:inline-block;padding:6px 10px;border-radius:8px;color:#345378;font-size:14px;cursor:pointer}
 .option{position:absolute;opacity:0;pointer-events:none}.option:checked+label{background:#183b44;color:#fff}.option:focus-visible+label{outline:3px solid #42968d}
 .guide{font-size:14px;color:#3e5b68}section{padding:14px 0;border-top:1px solid #e5ebea;margin-top:12px}
 .answer{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;font-variant-numeric:tabular-nums}
 .answer>div{background:#f6f8f8;border-radius:8px;padding:8px 12px;overflow-wrap:anywhere}
 .answer strong{display:block;font-size:17px}.case{font-size:15px;margin:6px 0 12px;overflow-wrap:anywhere}
 pre{white-space:pre-wrap;margin:7px 0;background:#f5f5f5;border-radius:5px;padding:10px;font:14px/1.45 ui-monospace,monospace;overflow-wrap:anywhere}
 .case b{margin-right:10px}.minor{font-size:14px;margin-top:8px}footer{font-size:.8em;color:#4a6368;margin-top:26px;word-break:break-all}
 @media(max-width:640px){main{padding:22px 12px}.cards{grid-template-columns:1fr 1fr}.card{padding:10px}.row{grid-template-columns:48px auto;gap:4px}.row span:last-child{grid-column:2}.chip{justify-self:start}details.src{padding:10px}.answer{gap:4px}.answer>div{padding:6px}.answer strong{font-size:.92em}.cell{font-size:.7em;padding:2px 4px}.answer small{font-size:.73em} }
 @media print{.option,label{display:none}section{break-inside:avoid}}
 """
 for k in buttons:css+=f'#f-{k}:checked ~ .src:not(.{k})'+'{display:none}\n'
 body=[f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src &#39;none&#39;; style-src &#39;unsafe-inline&#39;"><title>{title}</title><style>{css}</style></head><body><main>',
 '<div class="eyebrow">TSR  /  DREAM　·　2026-12-24　·　M1 8B</div>',f'<h1>{title}</h1>',
 '<p>每组题都要算出一个数，并查出一种颜色。只改数目、只改颜色、两项都改，加上原题共四次。同一个模型看不到备选稿，先独立作答，再按两项的字面结果找稿。</p>','<div class="cards">']
 for a,b,c in card:body.append(f'<div class="card"><span>{a}</span><b>{b}</b><small>{c}</small></div>')
 body.append(f'</div><div class="notice"><b>{verdict}</b><br>{sub}</div>')
 if worked:
  v=s['paired']['worlds'];ab=s['agreement_when_valid']['same']
  body.append(f'<p>按单次题面看，合问答对 {v["joint"]}/128，分问答对 {v["split"]}/128。如果只交两种问法都选中的同一稿，能交出 {ab["supplied"]} 份，其中 {ab["wrong"]} 份仍然有错。相同子问只算一次，不能把四次变化算成四个独立样本。</p>')
 body.append('<h2>逐组查看</h2><p class="guide">点选类别，再展开题组。每个题面下可查看模型原答。横线代表未识别。题目仅用于检查可逐项核实的短答。</p>')
 for k in ['all']+buttons:
  text='全部 32'if k=='all'else f'{headings[k]} {totals[k]}'
  attr=' checked' if k=='all' else ''
  body.append(f'<input type="radio" class="option" name="f" id="f-{k}"{attr}><label for="f-{k}">{text}</label>')
 def describe(u):
  return esc(' · '.join((u['Count']or '—',u['Color']or '—')))
 def pill(d):
  if not d['read']:return '<span class="cell blank">未读全</span>'
  if not worked:return '<span class="cell good">可读</span>'
  if d['pick']==None:return '<span class="cell blank">没有匹配稿</span>'
  return '<span class="cell good">全对</span>' if d['passed']else '<span class="cell bad">选错稿</span>'
 def condition(v):
  return '未读全'if not v['read']else '无匹配'if v['pick']==None else '正确'if v['passed']else '错稿'
 def idx(n):return ''if n is None else n+1
 for group in groups:
  g=group['source'];row=byroot[g];b=label(g)
  meta=['加法' if row['op']=='addition'else '减法','查表' if row['rule']=='lookup' else '区间','先算数'if row['first']=='Count'else '先查颜色']
  f='passed' if worked else 'read'
  jt,st=row['joint'][f],row['split'][f]
  body.append(f'<details id="{g}" class="src {b}"><summary><span class="row"><b>{g}</b><span>{" · ".join(meta)}　合问 {jt}/4 · 分问 {st}/4</span><span class="chip">{headings[b]}</span></span></summary>')
  if worked:body.append('<p class="guide">备选稿按输入文件顺序排列，模型作答时看不到。<br>'+'　 /　'.join(describe(x)for x in group['candidates'])+'</p>')
  for j,w in enumerate(group['worlds'],1):
   key=w['combined'];a=byview[key];u=a['joint'];v=a['split']
   assert masks[key]['joint']==u['pick']and masks[key]['split']==v['pick']
   description='<br>'.join(esc(w['lines'][k])for k in group['order'])
   body.append(f'<section data-view="{key}"><div class="case"><b>题面 {j}</b>{description}</div><div class="answer">')
   if worked:body.append('<div><small>两项真值</small><strong>'+describe(w['truth'])+'</strong></div>')
   for z,tag in [(u,'合问'),(v,'分问')]:
    body.append(f'<div><small>{tag}</small><strong>{describe(z["pred"])}</strong>{pill(z)}</div>')
   parts=[(key,'合问原答')]+[(w['split'][k],'单独回答数目' if k=='Count' else '单独回答颜色')for k in group['order']]
   body.append('</div><details class="minor"><summary>核对原始回答</summary>')
   for uid,nm in parts:
    z=raw[uid];desc='正常结束'if z['finish']=='stop'else '达到上限'
    body.append(f'<b>{nm}</b> · {len(z["gen"])} 个词元 · {desc}<pre data-uid="{uid}">{esc(z["text"])}</pre>')
   body.append('</details></section>')
   line=[g,j,*meta];pr=[v1['pred'][t]for v1 in (u,v)for t in ('Count','Color')]
   line+=([w['truth']['Count'],w['truth']['Color'],*pr,idx(u['pick']),idx(v['pick']),idx(w['index']),u['passed'],v['passed'],condition(u),condition(v)]if worked else [u['read'],v['read'],*pr])
   assert all(not (isinstance(vv,str)and vv and vv[0]in '=+@') for vv in line)
   tab.writerow(line+[key])
  body.append('</details>')
 body.append(f'<footer>32 组独立构造的受控问题 · 128 个组合 · 本机 CPU · 不涉及训练或正式评测<br>原始回执 SHA-256　{esc(s["received"])}</footer></main></body></html>')
 text='\n'.join(body)+'\n'
 class Probe(HTMLParser):
  def __init__(self):
   super().__init__();self.kinds=collections.defaultdict(list);self.ix=None;self.plain=''
  def handle_starttag(self,tag,args):
   assert tag not in ('script','iframe','link','img','form','object')
   d=dict(args)
   if 'id'in d:self.kinds['elements'].append(d['id'])
   if tag=='details'and 'id'in d:self.kinds['groups'].append(d['id'])
   if tag=='section':self.kinds['views'].append(d['data-view'])
   if tag=='pre':self.ix=d['data-uid'];self.plain=''
  def handle_data(self,val):
   if self.ix:self.plain+=val
  def handle_endtag(self,tag):
   if tag=='pre':
    assert self.plain==raw[self.ix]['text']
    self.kinds['answers'].append(self.ix);self.ix=None
 ap=Probe();ap.feed(text);ap.close();k=ap.kinds
 assert len(k['elements'])==len(set(k['elements']))
 assert sorted(k['groups'])==sorted(byroot) and sorted(k['views'])==sorted(byview)
 assert len(k['answers'])==384 and set(k['answers'])==set(raw)
 assert all(k['answers'].count(q)==(2 if y['cap']==64 else 1)for q,y in raw.items())
 grid=list(csv.reader(io.StringIO(lines.getvalue())))
 assert len(grid)==129 and all(len(g)==len(rows1)for g in grid)
 assert set(r[-1]for r in grid[1:])==set(byview)
 print(save('checks/view.json',dict(html=put('index.html',text),csv=put('paired.csv','\ufeff'+lines.getvalue()),rows=128,distinct=256,html_payload_checks=384,program=sha(Path(__file__)))))
if __name__=='__main__':emit()
