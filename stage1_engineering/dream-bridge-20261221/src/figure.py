"""Offline responsive HTML. No generation, web, external dependencies or raw answer text."""
import json,sys,os
from pathlib import Path
from html.parser import HTMLParser
assert sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
s=json.loads((R/'summary.json').read_bytes())
assert s['type']=='ARCHIVE_ONLY'
n=s['common'];samples=s['overlap']['cells']
head="""<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>两次选稿究竟换了什么</title>
<style>
:root{--ink:#182e36;--jade:#01665d;--dark:#0f3c45;--red:#983b2a;--quiet:#415764}
*{box-sizing:border-box}body{color:var(--ink);background:#f5f3ec;margin:0;font:16px/1.75 system-ui,"Noto Sans CJK SC",sans-serif;font-variant-numeric:tabular-nums}
main{width:min(100%,990px);margin:0 auto;padding:clamp(14px,4vw,48px)}header{border-top:5px solid var(--dark);padding:18px 0 10px}h1,h2,h3{line-height:1.35;letter-spacing:.01em;margin:.6em 0}h1{font-size:clamp(26px,5vw,43px)}
h2{font-size:clamp(21px,4vw,27px)}p{margin:9px 0}small,.fine{color:var(--quiet);font-size:14px}section{background:#fffefa;margin:20px 0;padding:clamp(16px,3.4vw,32px);border-radius:10px;border:1px solid #d8ddd5}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:18px 0}.cards>div{border-top:1px solid #78908e;padding:12px 2px;font-size:15px}
.cards b{color:var(--jade);font-size:clamp(24px,5vw,40px);font-weight:630;display:block;margin:0;line-height:1.24}
.muted{color:var(--quiet)}strong{color:var(--jade)}.choice{display:inline-flex;gap:.35em;min-height:42px;align-items:center;padding-right:12px;cursor:pointer}input{accent-color:var(--jade)}
.case{display:none;padding-top:12px}#v0:checked~.case0,#v1:checked~.case1,#v2:checked~.case2{display:block}
.bar{height:17px;background:#e8eeec;border-radius:2px;overflow:hidden;margin-bottom:12px}.bar i{display:block;height:100%;background:var(--jade)}.base i{background:#a26b32}.nums{display:flex;justify-content:space-between;align-items:baseline;gap:6px}
table{width:100%;border-collapse:separate;border-spacing:4px;text-align:center;font-size:15px;table-layout:fixed}td{font-size:21px;background:#f1f1ea;font-weight:620}th,td{padding:10px 3px}th{font-size:14px;color:var(--quiet)}td.r{background:#f8dfd6;color:var(--red)}td.y{color:#02544b;background:#c8ece3}
.x{font-size:14px;color:var(--red);font-weight:650}footer{font-size:14px;padding-bottom:26px}a{color:#005f5b;text-underline-offset:4px}
@media(max-width:490px){.cards>div{font-size:13px}th{font-size:12px}table{border-spacing:2px}td{font-size:19px}.nums{font-size:14px}}
@media print{.case{display:block!important}label,input{display:none}section{break-inside:avoid}body{background:white}}
</style><main><header><small>TSR　/　重建链历史清单　·　2026.12.21</small><h1>两次选稿，换掉的是哪一份？</h1>
<p>每道题有两份训练用的回答。一份是希望模型学习的正例，另一份是希望模型少写的反例。第一次选出的数据用来做临时更新。临时模型也写了答案，第二次选稿让它在同分时优先。</p></header>"""
def trip(a,b,c):
    return '<div class="cards">'+''.join(f'<div><b>{x:,}</b>{y}</div>' for x,y in (a,b,c))+'</div>'
def bar(label,x,base):
    return f'<div class="nums"><span>{label}</span><b>+{x:.2f} 字符</b></div><div class="bar {base}"><i style="width:{x/350*100:.5f}%"></i></div>'
doc=head+'<section><h2>两张清单都留下的题，反例全部没换</h2>'
doc+=trip((n['common'],'道题两次都入选'),(n['same_score_change'],'道同分换了正例'),(n['strict_change'],'道换成了更高分稿'))
doc+=f"""<p>另外 {n['same']} 道两篇都没变。只看第二张清单，多出的 14 题与失去的 76 题另算。两次入选总数为 3,965 和 3,903。这里只能判断选了什么，后一步选出的清单没有拿去训练。</p></section>
<section><h2>同分换稿，解释了约 {s['contribution_tied_to_total']:.0%} 的平均篇幅差增量</h2>
<p>这里的长度差是正例字符数减反例字符数。切换下方选项，只改一个环节，查看同一批 3,903 行的静态算术结果。</p>"""
tabs=[('实际清单','raw_next','以临时模型为同分优先来源。其他对照只查已存答卷，不改清单。'),
 ('换反例的来源','counterfactual_same_R_policy','第一次用本代就能配对时，两次都沿用本代反例。此处第二张清单有 428 行换反例，原临时模型稿保持不动。'),
 ('同分稿尽量接近原长度','counterfactual_same_source','保留临时模型来源、分数和反例。只在同分替换行里，取与第一张清单正例字数最接近的临时稿。')]
for j,(label,k,note) in enumerate(tabs):doc+=f'<input type="radio" name="variant" id="v{j}"'+(' checked' if j==0 else '')+f'><label for="v{j}" class="choice">{label}</label>'
for j,(label,k,note) in enumerate(tabs):
    t=s[k];m=t['signed']/t['n'];u=t['absolute']/t['n'];a=s['raw_initial']['mean_signed']
    doc+=f'<div class="case case{j}"><h3>{label}</h3>'+bar('第一次，固定参照',a,'base')+bar('第二次',m,'')+f'<p>第二次的平均绝对差为 <strong>{u:.2f} 字符</strong>，相差不超过 100 字符的有 <strong>{t["near"]:,} 行</strong>。</p><p class="fine">{note}</p></div>'
doc+='''<p class="fine">这里只算篇幅。改变第一次选择也可能改变临时模型和后续生成，静态比较不包括这种反馈。不能靠长度宣布质量提高。</p></section>
<section><h2>只有 139 道有完整的两次盲比</h2><p>固定同一份反例，分别与前后两份正例比较。行看第一次，列看第二次。每种比较要两位审者都选中同一方才记胜。</p>
<table><thead><tr><th>第一 ↓ <br>第二 →</th><th>正例胜</th><th>未一致</th><th>反例胜</th></tr></thead><tbody>'''
for i,l in zip('+?-',('正例胜','未一致','反例胜')):
    doc+='<tr><th>'+l+'</th>'
    for j in '+?-':
        t=samples[i+j];mark='y'if i+j=='++'else 'r' if i+j=='--'else ''
        doc+=f'<td class="{mark}">{t["n"]}</td>'
    doc+='</tr>'
doc+='''</tbody></table><p>两次正例都胜的 <strong>65</strong> 道中，有 29 道的两份正例单看都被双否。两次反例都胜的 <span class="x">18</span> 道中，有 9 道反例获双认可而两份正例都被双否。</p>
<p class="fine">这批是旧开发题，特意选取发生满分换稿的样本。盲比来自同一家族的隔离 AI 审者，不能据此推算整张清单的错向率。</p></section>
<section><h2>篇幅接近了，答案有没有变好？</h2>
<p>同分时改取接近原稿长度的临时稿，旧 139 题里单独看获两票认可的从 42 变成 44。换好 15 道，也丢了 13 道。另一批 459 题里有 199 份替代稿没获审读，无法断定质量不受损。</p></section>
<footer>只读归档复算　·　无新推理或训练　·　<a href="REPORT.md">工程说明</a>　<a href="summary.json">汇总数据</a>　<a href="checks/verification.json">核对记录</a></footer></main></html>'''
class Parse(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=[];self.labels=[];self.nodes=[];self.links=[];self.closed=[]
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if tag=='input':self.ids.append(d['id'])
        if tag=='label':self.labels.append(d['for'])
        if tag=='a':self.links.append(d['href'])
        if tag not in ('input','meta','br'):self.nodes.append(tag)
        assert tag not in ('script','iframe','img','object','form')
    def handle_endtag(self,tag):assert self.nodes.pop()==tag
p=Parse();p.feed(doc);p.close()
assert not p.nodes and p.ids==p.labels==['v0','v1','v2'] and len(p.links)==3 and all(':' not in link for link in p.links)
assert sum(t['n'] for t in samples.values())==139 and samples['++']['n']==65 and samples['--']['n']==18
assert s['quality_old']['gains']==[15]*2 and s['quality_old']['losses']==[13]*2 and s['quality_front']['open']==199
f=R/'index.html'
if not f.exists():f.write_text(doc)
assert doc==f.read_text()
print('HTML checked',len(doc),'characters. IDs and labels',p.ids)
