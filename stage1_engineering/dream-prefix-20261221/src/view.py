"""Single-file local comparison. Radio inputs, no JavaScript, only aggregate statistics."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
s=json.loads((R/'summary.json').read_bytes())
assert s['n']==5000
styles="""
*{box-sizing:border-box}body{font:16px/1.65 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;background:#f6f4ee;color:#172d38;margin:0}main{max-width:1040px;padding:32px 24px 48px;margin:auto}
h1,h2,h3,p{margin:.55em 0}h1{font-size:clamp(25px,4.5vw,40px);line-height:1.25}h2{font-size:20px}h3{font-size:17px}.muted,small{color:#475f65}.label{color:#216459;letter-spacing:.09em;font-size:13px;font-weight:700}
section{margin-top:22px}.panes,.cost{display:grid;grid-template-columns:1fr 1fr;gap:14px}.panes{display:none}
article,.cost{background:#fff;border-radius:14px;border:1px solid #d2dbd5;padding:18px}.count{font:700 38px/1.2 system-ui;font-variant-numeric:tabular-nums;display:inline-block}
input{opacity:0;position:absolute}label{display:inline-grid;place-items:center;width:min(10vw,59px);height:46px;background:#e5e9e5;border-radius:9px;cursor:pointer;margin:4px 0 16px;color:#123f3d;font-weight:750}
input:checked+label{background:#1b5451;color:white}input:focus-visible+label{outline-offset:2px;outline:3px solid #ae4b2a}
.bars{height:17px;display:flex;border-radius:5px;overflow:hidden;background:#e8edee;margin:11px 0}.om{background:#b5462d}.ex{background:#67488a}.ch{background:#d29316}
dl{display:grid;grid-template-columns:auto auto;margin:0;padding:0}dd{text-align:right;margin:0;font-variant-numeric:tabular-nums}.cost p{font-size:15px}
.track{height:12px;background:#d9e2df;border-radius:4px;overflow:hidden}.track div{height:100%;background:#236c64}
a{color:#215955}.example{border-left:3px solid #d29316;padding-left:15px}
@media(max-width:670px){.panes,.cost{grid-template-columns:1fr}main{padding:21px 14px}.count{font-size:30px}label{width:10.4vw;margin-right:0}}
@media print{label{display:none}.panes#panel1{display:grid}.panes:not(#panel1){display:none!important}}
"""
styles+=''.join('#k%d:checked~#panel%d{display:grid}'%(j,j) for j in range(8))
parts=['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>保留前几份，训练对会改变多少</title><style>',styles,'</style><main>',
'''<div class="label">TSR　｜　同协议重建链 · 5,000 道原训练题</div>
<h1>最后一份答案，能改变多少训练对？</h1>
<p>本代七份答卷都保留。左边看上一代补反例，右边看临时模型补示范。两边分别与原来给足七份的训练清单比较。每题最多保留一对。这里的“改变”指收录或正文变了，不评好坏。</p>
<section aria-label="保留的追加答卷份数"><h2>按原顺序只拿前几份</h2>''']
for j in range(8):
    parts.append(f'<input type="radio" aria-label="前{j}份" name="k" id="k{j}"'+(' checked' if j==1 else '')+f'><label for="k{j}">{j}</label>')
cards=[]
for j in range(8):
    parts.append(f'<div class="panes" id="panel{j}">')
    for side,title in zip('PF',['上一代 · 反例','临时模型 · 示范']):
        a=s['curves'][side][j]
        val=a['text_or_membership']
        k=[a['counts'].get(t,0) for t in ('missing','extra')]+[a['changed_both_retained']]
        assert sum(k)==val
        details=''.join(f'<dt>{name}</dt><dd>{n:,}</dd>' for name,n in zip(('少收','多收','都收录但换稿','仅来源、分数或失选原因有变'),k+[a['different']-val]))
        bars=''.join(f'<div class="{z}" style="width:{v/50:.2f}%"></div>' for z,v in zip(['om','ex','ch'],k))
        cards.append([side,j,val,*k])
        parts.append(f"""<article><h3>{title} · 前 {j} 份</h3><span class="count">{val:,}</span> / 5,000 题的训练内容改变
        <div class="bars" aria-hidden="true">{bars}</div><dl>{details}</dl><p class="muted">共收 {a['retained']:,} 对。仅凭眼前的记录能保证再看也不变的有 {a['certified_by_k']:,} 题。</p></article>""")
    parts.append('</div>')
parts.append('''</section><small>红色表示少收，紫色表示多收，黄色表示换稿。灰色部分的收录与正文相同。左边使用第一张表，右边始终保留完整的旧反例，使用第二张表。没有重训临时模型。</small>
<p class="example">看右边从一份加到七份。311 道题第一份满分稿太长，后来才找到能用的。另有 244 道题换了同分示范，6 道换到了更高分的示范。分数由模型自评。</p>
<section><h2>想保留原表，可以换个办法省评分</h2><p>仍然生成七份。有把握后面的稿不会被选中时，才停下评分。下面每条绿色表示原来 35,000 次评分里仍要做的部分。</p><div class="cost">''')
for k,title,note in [('P','上一代','这套判断在反例上很少能提前确定，建议保持原队列。'),('F','临时模型','只查能配反例的稿。没有拿到合法满分就补齐余下评分。')]:
    a=s['lookup']['eligible'][k]
    parts.append(f"""<div><h3>{title}</h3><div class="track"><div style="width:{a['lookups']/350:.3f}%"></div></div><p>需查 {a['lookups']:,} 次，少查 {a['omitted']:,} 次。</p><p>{note}</p></div>""")
parts.append('''</div><p class="muted">旧档条件下两张训练表的字节指纹全相同。若还要审计整个候选池，需要保留全部评分。未测部署速度或训练收益。</p>
<a href="REPORT.md">工程报告</a>　<a href="summary.json">汇总数据</a>　<a href="REPLAY.md">复算</a></section></main></html>''')
text=''.join(parts).encode()
f=R/'index.html'
if not f.exists():
    with f.open('xb') as g:g.write(text)
assert f.read_bytes()==text and len(cards)==16
save('visual',dict(sha256=h(text),columns=['side','k','text_or_membership','missing','extra','retained_with_changed_text'],panels=cards))
print('16 states',h(text))
