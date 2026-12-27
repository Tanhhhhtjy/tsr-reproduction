"""Small offline viewer. Cases, status and displayed counts come only from sealed files."""
import pathlib,sys,html
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
assert read('checks/independent.json')['verified']
a=read('summary.json');d=read('checks/decisions.json')
raw={q['uid']:q for q in read('raw/outputs.json')['rows']}
s=read(S/'checks/sources.json');x=source('private/controls.json')
assert len(x)==len(s)==len(d)==64 and len(raw)==128
h=html.escape
g=a['groups']['all'];z=g['vs_check']
style='''body{font:16px/1.6 system-ui;color:#183041;background:#f5f4f0;margin:auto;max-width:1020px;padding:1.5em 4%}header,summary{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}header{color:#12635c;font-size:14px}h1{font-size:clamp(23px,4vw,40px);line-height:1.3;margin:.75em 0 .3em}small,label{color:#536272}details{margin:9px 0;background:white;border:1px solid #d5dedf;border-radius:10px}summary{padding:13px 16px;cursor:pointer}summary:hover{background:#eeeae0}summary:after{content:"＋"}details[open] summary:after{content:"−"}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;padding:0 16px 16px}article{background:#f6f7f9;padding:13px;border-radius:7px;overflow-wrap:anywhere}pre{white-space:pre-wrap;margin:6px 0;font:14px/1.53 ui-monospace,monospace;color:#162c42}b,span{font-variant-numeric:tabular-nums}.gain{color:#085e52}.loss{color:#983c24}select{margin-left:6px;font:inherit;border:1px solid #b2babb;border-radius:7px;padding:6px;background:white}nav{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:1.3em 0}a{color:inherit}hr{border:0;border-top:1px solid #cbd3d5}@media(max-width:650px){.grid{grid-template-columns:1fr}}'''
page=['<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>自己答与看稿选 · 64 组对照</title><style>'+style+'</style><header>TSR　/　64 组机械对照　·　同一 8B 模型 <a href="REPORT.md">回到报告</a></header><h1>自己答对和看稿选对，差在哪几题？</h1>',
 f'<p>只改一个数字，正确答案就要跟着换。每组两版都选对才计入。看稿核对有 <b>{z["start"]}/64</b> 组，独答末尾匹配有 <b>{z["end"]}/64</b> 组。能读到末尾结果的有 {g["readable"]}/128 题。独答多写了解释时，末尾匹配不代表整段都对。</p>',
 '<nav><label>两种办法<select id="diff"><option value="">全部 64 组</option>'+''.join(f'<option value="{k}">{n} {z[k]} 组</option>'for k,n in [('gain','仅独答对'),('loss','仅核对对'),('kept','两种都对'),('neither','两种都没通过')])+'</select></label><label>类型<select id="type"><option value="">全部题型</option><option value="math">计算</option><option value="rule">规则</option></select></label><small id="count"></small></nav><hr>']
cats={'sum':'相加','left':'扣减','bin':'按界限分档','box':'查箱号'}
labels={'gain':'仅独答对','loss':'仅核对对','kept':'两种都对','neither':'两种都没通过'}
cnt=collections.Counter()
for k,r in sorted(d.items(),key=lambda kv:(kv[1]['check']==kv[1]['success'],kv[0])):
 cls=('kept'if r['check']else'gain') if r['success'] else('loss' if r['check']else'neither')
 cnt[cls]+=1;q=x[k]
 page.append(f'<details data-d="{r["domain"]}" data-c="{cls}"><summary><small>{k} · {cats[r["kind"]]}</small><b class="{cls}">{labels[cls]}</b><span>两份稿　{" / ".join(map(h,q["answers"]))}</span></summary><div class="grid">')
 for i,v in enumerate(r['views']):
  y=raw[v['uid']];right=q['answers'][i]
  delta=s[k]['native']['d'][i];valid=s[k]['native']['ok'][i]
  picked=q['answers'][int(delta<0)] if valid and delta!=0 else '无明确选择'
  assert (picked==right)==v['check']
  page.append(f'<article><b>第{i+1}版　正确值 {h(right)}</b><pre>{h(q["questions"][i])}</pre><hr>看稿选 <b>{h(picked)}</b>　<small>前稿减后稿 {delta:+.4f}</small><br>独答末尾 <b>{h(v["value"]or "未读出")}</b>　<small>{"原生结束"if v["stop"]else"截断"}</small><pre>{h(y["text"])}</pre></article>')
 page.append('</div></details>')
for k in labels:assert cnt[k]==z[k]
page.append('''<script>const by=id=>document.getElementById(id);function refresh(){let a=by('diff').value,b=by('type').value,n=0;for(let e of document.querySelectorAll('details')){e.hidden=!!((a&&a!==e.dataset.c)||(b&&b!==e.dataset.d));if(!e.hidden)n++}by('count').textContent='显示 '+n+' 组'}for(let e of document.querySelectorAll('select'))e.onchange=refresh;refresh()</script></html>''')
text='\n'.join(page)+'\n'
assert text.count('<details ')==64 and text.count('<article>')==128 and 'http:'not in text and 'https:'not in text
out=R/'index.html'
if out.exists():assert out.read_text()==text
else:out.write_text(text)
print('full set of matched items',dict(cnt),sha(out))
