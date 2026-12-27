"""Generate a portable local explanation. Embed counts and nats, no prompts or answer text."""
from pathlib import Path
from html.parser import HTMLParser
import sys,os,json,math,hashlib
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];C=R/'checks'
read=lambda x:json.loads((C/(x+'.json')).read_bytes())
def h(b):return hashlib.sha256(b).hexdigest()
blocks=read('prestep-rows');local=read('links')['detail']['local'];B=read('contrast-rows')
records=read('evidence-rows')
cells=[]
for j,b in enumerate(blocks):
    assert b['step']==j+1
    k=b['k'];key=f"第 {j+1} 步，有 {k}/4 对已向指定正例偏移"
    cells.append(f'<span class="k{k}" data-step="{j+1}" title="{key}" aria-label="{key}">{k}</span>')
series=[]
for q in records:
    if q['grade']=='N'and 'Y'in q['contrasts']:
        series.append((q['i'],B[str(q['i'])]['Y']['live']))
series.sort(key=lambda x:-x[1]['D'])
assert len(series)==28 and sum(r['D']>0 for _,r in series)==27 and sum(r['S']>0 for _,r in series)==15
assert all(-.1<z[k]<1.3 for i,z in series for k in ['D','S'])
plot=[]
for i,r in series:
    p=lambda v:(v+.12)/1.44*100
    A,Z=p(r['D']),p(r['S'])
    plot.append(f'<div class="r" data-q="{i}"><span>{i}</span><b class="rail" aria-hidden="true"><i style="left:{min(A,Z):.6f}%;width:{abs(A-Z):.6f}%"></i><mark style="left:{A:.6f}%"></mark><em style="left:{Z:.6f}%"></em></b><span class="hot">{r["D"]:+.4f}</span><span class="cool">{r["S"]:+.4f}</span></div>')
rows=[]
for r in sorted((z for z in local if z['independent_review']=='-'),key=lambda z:z['step']):
    A,R0,F=r['answer'];v={'YY':'认可','NN':'否决'}
    p='已确认' if r['prior_sign'] else '无法定位'
    g={'-':'仍选原反例','+':'改选新稿','?':'未定'}[r['later_direct']]
    note='题面有截断。'if r['cut']else''
    detail=f"同一步 {r['k']}/4 条相对起点发生正向偏移。"+('因此能确定这条也已发生。'if r['prior_sign']else'不知道其中哪些条目发生了偏移。')
    rows.append(f'<details data-case="{r["i"]}"><summary>第 {r["step"]} 步　#{r["i"]}　{p}</summary><p>{detail}{note}</p><p>单独审稿时，两票{v[A]}原正例，两票{v[R0]}原反例。最终两稿对数概率比相对起点变化 {r["dpo_final"]:+.2f}，按训练全文求和。把原正例换成临时模型的新稿后，直接比较的结果为{g}。</p></details>')
q=read('tail')['rounds'];tail=[]
for yr,name in [('0','第一轮　M0 → Mf0'),('1','第二轮　M1 → Mf1')]:
    rr=q[yr]['primary'];u=rr['tail'];z=u['measures']['over']
    n=u['prompts'];net=u['measures']['total']['net']/u['slots']
    col='hot' if net>0 else 'cool'
    tail.append(f'<div><h3>{name}</h3><strong class="{col}">{net:+.0f} 字符</strong><p>未进入完整更新的 {n} 题，每题七份稿，平均每份变化如上。超长稿从 {z["before"]} 份变成 {z["after"]} 份，共 {u["slots"]} 份。</p><small>完整步中的题，每份平均变化 {rr["used"]["measures"]["total"]["net"]/rr["used"]["slots"]:+.0f} 字符。</small></div>')
style="""
:root{color-scheme:light;--paper:#f5f5ef;--text:#162f34;--muted:#486368;--light:#d2deda;--c:#006658;--h:#a33a18}*{box-sizing:border-box}
body{background:var(--paper);color:var(--text);font:17px/1.72 "Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;margin:0;overflow-wrap:anywhere}
main{max-width:910px;padding:16px 24px 44px;margin:auto}header,section{border-bottom:1px solid #b8cbc6;padding:26px 0}
h1,h2,h3{line-height:1.35;letter-spacing:-.02em;margin:0 0 16px}h1{font-size:clamp(2rem,5vw,3.45rem);max-width:780px}h2{font-size:clamp(1.3rem,3vw,1.86rem)}h3{font-size:1.04em}
p{margin:.65em 0}small,.meta,footer{font-size:.87em;color:var(--muted)}.meta{letter-spacing:.06em;font-weight:700;margin-bottom:13px}
strong{display:block;font-size:clamp(1.85rem,4.2vw,2.4rem);font-weight:710;line-height:1.2;font-variant-numeric:tabular-nums}
.hot{color:var(--h)}.cool{color:var(--c)}.duo{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:16px 0}
.duo>div,.paper{background:#fff;padding:18px;border:1px solid #d5dfdb;border-radius:10px}
.line{display:block;background:#eaece7;height:8px;margin-top:12px;border-radius:8px;overflow:hidden}.line i{display:block;height:100%;background:currentColor}
details{border-top:1px solid var(--light);padding:8px 2px}summary{cursor:pointer;font-weight:650;color:#164d51;min-height:30px}
summary:focus-visible,a:focus-visible{outline:3px solid var(--h);outline-offset:4px}
details[open]{background:#fff;padding:11px;border-radius:8px}details[open]>summary{padding-bottom:5px}
.grid{display:grid;grid-template-columns:repeat(15,1fr);gap:3px;margin:15px 0}
.grid span{font:14px/1.9 ui-monospace,monospace;text-align:center;border-radius:3px}
.k0{background:#edece6}.k1{background:#d8ebe6}.k2{background:#a2d6cb}.k3{color:white;background:#31786e}.k4{color:white;background:#104b48}
.r{display:grid;grid-template-columns:45px 1fr 72px 72px;gap:9px;text-align:right;align-items:center;font:14px/1.9 ui-monospace,monospace;border-bottom:1px dotted #d1ddd9}
.rail{position:relative;background:#f2f5f4;border-left:1px solid #ddd;display:block;height:20px}
.rail:before,.rail i,.rail mark,.rail em{position:absolute;display:block}.rail:before{content:"";height:100%;width:1px;left:8.33333333%;background:#718384}
.rail i{top:9px;height:2px;background:#9caeab}.rail mark,.rail em{transform:translate(-50%,-50%)}
.rail mark{width:9px;height:9px;border-radius:50%;background:var(--h);top:34%}.rail em{width:7px;height:7px;background:var(--c);top:68%}
a{color:#005f62;text-underline-offset:3px}footer{margin-top:20px}
@media(max-width:600px){body{font-size:16px}main{padding:12px}.duo{grid-template-columns:1fr}.grid{grid-template-columns:repeat(10,1fr)}
.r{font-size:12px;grid-template-columns:32px 1fr 53px 53px;gap:4px}details[open]{padding:8px}}
"""
page="""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>偏好拉开了，就选对了吗？</title><style>"""+style+"""</style></head><body><main>
<header><div class="meta">TSR　/　Llama 3.1 8B 重建链　/　2026 年 12 月 21 日</div>
<h1>模型越来越偏爱指定答案，<br>就说明选对了吗？</h1>
<p>模型为同一道题写出多份回答，还给自己打分。训练鼓励高分稿，压低另一份低分稿。如果低分稿其实更好，训练数字照样可能变漂亮。</p>
<p><b>这次只回看旧记录。</b> 下面的审读票来自相互隔离、同一模型家族的 AI 会话。它们能帮助找反例，不能给出人类总体偏好率。</p></header>
<section><div class="meta">01　/　训练顺序</div><h2>有些偏移在轮到这道题前就发生了</h2>
<div class="duo"><div><strong>404 / 492</strong><p>主进程里，轮到自己的更新前，模型已经相对起点更偏向指定正例。这个数字不衡量好坏。</p></div>
<div><strong class="hot">至少 5 / 7</strong><p>可接上审读结果的反向案例里，两票都选了反例，但模型之前就已朝指定正例偏移。另两条无法确定。</p></div></div>
<details><summary>怎样从日志分清“已偏移”和“无法确定”</summary>
<p>一次更新的主进程会看四个题，日志只留下其中几条已向正例偏移。若数字是 4，四条都能确认。若是 2，知道有两条，却不能给单个题目下结论。下面依时间顺序显示全部 123 步。</p>
<div class="grid">""" + ''.join(cells)+"""</div><small>进程 0 的 492 次观察。其他 7 个进程没有留下同样的逐步方向记录。</small></details>
<p><b>逐条展开下面 7 题。</b> 题号从零计，均为直接比较时两票支持反例。</p>"""+''.join(rows)+"""</section>
<section><div class="meta">02　/　换一个比较对象</div><h2>把同题落选的好稿也摆上来</h2>
<p>28 道旧题里，指定正例单看被两票否定，另有同分稿被两票认可。比较训练前后，每份稿都用正文到第一个结束符的平均逐词元对数概率，每题先对好备选求平均。</p>
<div class="duo"><div><strong class="hot">27 / 28</strong><span class="line hot"><i style="width:96.42857%"></i></span><p>指定正例相对原反例更占优势。</p></div><div><strong class="cool">15 / 28</strong><span class="line cool"><i style="width:53.57143%"></i></span><p>指定正例相对获认可的好稿更占优势。其余 13 题相反。</p></div></div>
<p>相对优势增大，也可能是两份稿都在下降，其中一份降得更多。两次比较都用同一批模型权重，没有把其他稿真的换进去重训。</p>
<details><summary>查看 28 个题的同尺度变化</summary>
<p class="meta">圆点表示对原反例，方点表示对好备选。正数代表指定正例的相对优势增加。灰线只连接同题的两个参照，竖线标 0。</p>
<div class="r"><span>题号</span><span>−0.12　至　+1.32</span><span class="hot">对反例</span><span class="cool">对好稿</span></div>""" +''.join(plot)+"""</details>
<p>有 12 题还留有某份获认可备选与反例的直接比较，11 份备选赢。第 1527 题中，备选能胜过临时模型换上的新稿，却仍输给原反例。</p></section>
<section><div class="meta">03　/　尾部对照</div><h2>连没有凑成完整更新的题，回答长度也变了</h2>
<div class="duo">"""+''.join(tail)+"""</div>
<p>两轮起点、题集和答案来源都变过，不能凭此确定原因。不同题目可以一起受到已学内容的影响。把每次偏移都解释为单纯偏长或偏短，也无法重现原记录。</p></section>
<footer><b>结论</b>　先核对方向，分别确认正例值得模仿、反例确实更差。不能用偏好差变大代替这两项证据。<p><a href="REPORT.md">工程报告</a>　<a href="ORDER.md">训练顺序</a>　<a href="LENGTH.md">长度与余数</a>　<a href="REPLAY.md">复算方法</a></p></footer>
</main></body></html>
"""
class Check(HTMLParser):
    def __init__(self):
        super().__init__();self.stack=[];self.info={'case':[],'q':[],'step':[]};self.summaries=0
    def handle_starttag(self,tag,attrs):
        assert tag not in {'script','form','iframe','img','link','object','embed','video','audio','base'}
        if tag not in {'br','meta'}:self.stack.append(tag)
        if tag=='summary':self.summaries+=1
        for x,y in attrs:
            assert not x.startswith('on')
            if x=='href':assert y in ('ORDER.md','REPORT.md','REPLAY.md','LENGTH.md')
            if x.startswith('data-'):self.info[x[5:]].append(int(y))
    def handle_endtag(self,tag):
        assert self.stack.pop()==tag
check=Check();check.feed(page);check.close()
assert not check.stack and check.summaries==9 and check.info['step']==list(range(1,124))
assert len(set(check.info['q']))==28 and len(set(check.info['case']))==7
assert read('prestep')['summary']['k']==404 and len(cells)==123 and all(r['k']<=4 for r in blocks)
path=R/'index.html';b=page.encode()
if not path.exists():path.write_bytes(b)
assert path.read_bytes()==b
print('document',h(b),'summary controls',check.summaries,'step cells',len(cells),'rows',len(plot),'cases',len(rows))
