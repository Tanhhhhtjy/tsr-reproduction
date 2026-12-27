"""Static HTML: actual numeric results only. CSS radio tabs, no network or JS."""
from pathlib import Path
import json,os,re,html
from collections import Counter
from html.parser import HTMLParser
R=Path(__file__).resolve().parents[1]
assert not os.environ.get('CUDA_VISIBLE_DEVICES')
def load(n):return json.loads((R/'checks'/(n+'.json')).read_bytes())
def f(n):return format(n,',.0f') if float(n).is_integer() else format(n,',.2f')
def bar(v,maxi,c):return f'<div class="track"><span class="{c}" style="width:{100*v/maxi:.6f}%"></span></div>'
def main():
    assert load('archive-verification')['ok'] and load('past-verification')['ok']
    d=load('past')['groups']['all'];x=load('fixed-seven')['all'];s=d['statistics']
    views=[('7 次都给当前',s['M1']['n'],s['M1']['mean_d'],s['M1']['long']/s['M1']['n'],0,0,7)]
    for t,k in [('mixed','各分三四次'),('four_current','当前 4 ＋ 旧代 3'),('three_current','当前 3 ＋ 旧代 4')]:
        u=x[t];views.append((k,u['mix'],u['if_kept']['sum'],u['if_kept']['long_pos'],u['only_mix'],u['only_current'],7))
    views.append(('两代各 7 次',s['D1']['n'],s['D1']['mean_d'],s['D1']['long']/s['D1']['n'],d['counts']['added'],0,14))
    radio='';labels='';cards='';extra=''
    for i,(label,n,mean,long,gain,loss,times) in enumerate(views):
        check=' checked' if i==1 else ''
        radio+=f'<input id="u{i}" type="radio" name="budget"{check}>'
        labels+=f'<label for="u{i}">{label}</label>'
        extra+=f'#u{i}:checked~.tabs [for="u{i}"]{{color:white;background:var(--ink)}}#u{i}:focus-visible~.tabs [for="u{i}"]{{outline:3px solid #cf743b}}#u{i}:checked~.pages .m{i}{{display:block}}'
        caption='原始清单。作答次数翻倍，不属于七次对照。' if times==14 else '每题只选三、四个槽，两个分配等权平均。' if i==1 else '七份旧存档按原顺序配对。' if i==0 else '在每代原七次中等概率、无放回地取相应次数。'
        cards+=f'''<article class="measure m{i}"><h3>{label} · 共 {times} 次</h3><div class="grid">
        <section>能进入训练清单的行数<strong>{f(n)}<small> / 5,000</small></strong>{bar(n,5000,'blue')}<small>占 {n/50:.2f}%</small></section>
        <section>正例平均多多少字符<strong>+{mean:.2f}</strong>{bar(mean,200,'amber')}<small>以 200 个字符为满格</small></section>
        <section>正例长逾 100 字符的比例<strong>{100*long:.2f}%</strong>{bar(long,1,'amber')}<small>分母为入选配对</small></section></div>
        <p>相比七次都给当前模型，新增 {f(gain)} 行，失去 {f(loss)} 行，净增 {f(n-1447)} 行。</p><small>{caption}</small></article>'''
    pool=load('pool')['groups']
    sat=load('pool-rows')
    for tag,n,y,near in [('front_h',82,115,31),('front_b',71,85,28)]:
        g=[t for t in sat if t['panel']==tag]
        assert len(g)==459
        assert sum(t['lower']['tie_only'] and not t['opportunities']['strict'] for t in g)==n
        assert sum(t['lower']['tie'] for t in g)==y and sum(t['lower']['tie_near'] and not t['opportunities']['strict'] for t in g)==near
    assert pool['old']['classes']==dict(none=73,kept=24,positive=24,negative=10,both=8)
    parts=[('kept','两侧原本就满足',24,'blue'),('positive','只需换示范',24,'teal'),('negative','只需换反例',10,'amber'),('both','两边都得换',8,'red'),('none','现有稿中未找到',73,'dim')]
    strip='';detail=''
    for tag,title,n,col in parts:
        strip+=f'<span class="{col}" style="width:{100*n/139:.6f}%"></span>'
        detail+=f'<div><i class="{col}"></i>{title}<b>{n} 题</b></div>'
    head='''<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>旧模型能帮上什么忙？</title><style>
    :root{--ink:#132f39;--tone:#415864}
    *{box-sizing:border-box}body{margin:0;color:var(--ink);background:#f5f4ee;font-family:"PingFang SC","Noto Sans CJK SC",system-ui,sans-serif;font-size:16px;line-height:1.75;font-variant-numeric:tabular-nums}
    main{max-width:1040px;margin:auto;padding:42px 24px}header{border-top:4px solid var(--ink);padding-top:12px}aside{font-weight:650;color:#24655e;font-size:.88em;letter-spacing:.06em}
    h1,h2,h3{line-height:1.4}h1{font-size:clamp(1.8rem,5vw,3rem);letter-spacing:-.03em;margin:20px 0}h2{font-size:1.36rem;margin-top:42px}h3{margin:0 0 15px;font-size:1rem}
    p{max-width:53em;margin:14px 0 6px}.intro{font-size:1.15em}small{font-size:.89rem;color:var(--tone)}fieldset{border:0;min-width:0;padding:0;margin:18px 0}legend{font-size:.86em;margin-bottom:7px}
    input{position:absolute;opacity:0;width:1px;height:1px}.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}
    label{cursor:pointer;border:1px solid #99a7a7;border-radius:30px;padding:6px 13px;font-size:.92rem}label:hover{border-color:var(--ink)}
    article{padding:24px;background:white;border-radius:12px;border:1px solid #dce1dc}.measure{display:none}.grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:22px}
    strong{display:block;font-size:2.15rem;line-height:1.3;margin:8px 0 12px}.track,.strip{background:#e7ece9;border-radius:6px;height:12px;overflow:hidden;display:flex}.track span,.strip span{height:100%}.strip{height:30px;margin:16px 0 14px}
    .blue{background:#135b76}.teal{background:#328375}.amber{background:#bc692a}.red{background:#a94648}.dim{background:#bcc7c8}i{display:inline-block;width:.85em;height:.85em;margin-right:.6em;border-radius:2px}
    .legend{display:grid;grid-template-columns:repeat(2,1fr);gap:4px 30px}.legend b{float:right}.legend div{border-bottom:1px solid #e7ece9;padding:6px 0}
    .box{background:#e3eee9;padding:20px 24px;border-radius:10px}.box strong{display:inline;font-size:1.25em}
    footer{border-top:1px solid #a2b6b7;margin-top:36px;padding-top:16px;font-size:.91rem}a{color:#12556a;text-underline-offset:3px}a:hover{text-decoration-thickness:2px}
    @media(max-width:700px){main{padding:24px 14px}.grid,.legend{grid-template-columns:1fr}article{padding:16px}strong{font-size:1.8em}.tabs{gap:6px}}
    @media print{body{background:white}main{padding:0}.measure{display:none}.tabs,legend{display:none}article,.box{break-inside:avoid}}
    '''
    body='''</style></head><body><main><header><aside>TSR　/　离线配对研究　·　2026 年 12 月 21 日</aside><h1>旧模型能帮上什么忙？</h1>
    <p class="intro">让同一道题有两份得分不同的答案，模型才有机会学“多像第一份，少像第二份”。旧模型让更多题能成对，但被打低分的答案往往也更短。</p></header>
    <h2>1　题目相同，改变谁来回答</h2><p>在原来 5,000 行训练材料里，正例只能出自当前模型。旧模型参与时只提供反例候选。下面可以切换作答次数的分配。</p>
    <fieldset><legend>选择分配方式，第一至第四项总共都是七次</legend>'''
    tail='''</fieldset><small>小数是逐行枚举全部取法后的期望。计数相等不意味着计算量完全相同；这里没有训练新模型。长度差为带符号均值。</small>
    <h2>2　为什么要保留“得分不同”这个条件？</h2>
    <div class="box">在另一批先抽出的 459 道开发题中，至少有 <strong>82 题</strong>，当前模型既写出了两位审读者都认可的稿，也写出了两位都否定的稿，可是所有合规稿都拿了满分。其中 31 题连相差不超过 100 字符的好坏组合都找得到。</div>
    <p>如果只靠原分数，模型无法判断同分稿该选哪一份。旧模型能带来分差，也可能把可学的答案排成反例。</p>
    <h2>3　哪些问题只换一边就有机会解决？</h2>
    <article><h3>139 道特选旧题，假设已经知道审读意见</h3>'''
    end='''<p>这里要求正例获得双认可、反例获得双否。允许从已有的满分稿里分出好坏时，最多 66 题满足；保留严格分差时只剩 48 题。剩下的 73 题也可能含未决稿。</p></article>
    <footer>三组材料回答不同问题，不能合并。审读来自同家族的隔离 AI 会话。结果只说明旧资料中有什么机会，不能推出训练后会更好。
    <p><a href="PAST.md">旧模型如何影响样本</a>　<a href="POOL.md">同分稿与已知好坏</a>　<a href="checks/past-verification.json">组合复算凭据</a>　<a href="checks/archive-verification.json">旧票复算凭据</a></p></footer></main></body></html>'''
    page=head+extra+body+radio+'<div class="tabs">'+labels+'</div><div class="pages">'+cards+'</div>'+tail+'<div class="strip" aria-hidden="true">'+strip+'</div><div class="legend">'+detail+'</div>'+end
    page=page.replace('；这里没有训练新模型。','。这里没有训练新模型。')
    class Facts(HTMLParser):
        def __init__(self):super().__init__();self.ids=[];self.links=[];self.shows=[];self.tags=[];self.ctrl=[]
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag not in ['meta','input']:self.tags.append(tag)
            assert tag not in ('script','iframe','embed','img','object') and 'src' not in a
            if 'id' in a:self.ids.append(a['id'])
            if 'for' in a:self.links.append(a['for'])
            if tag=='input' and 'checked' in a:self.ctrl.append(a['id'])
            if tag=='article' and 'measure' in a.get('class',''):self.shows.append(a['class'].split()[-1])
            if 'href' in a:assert (R/a['href']).exists()
        def handle_endtag(self,tag):assert self.tags.pop()==tag
    obj=Facts();obj.feed(page)
    assert obj.ctrl==['u1'] and obj.ids==obj.links==['u'+str(i) for i in range(5)]
    assert len(set(obj.shows))==5 and len(obj.tags)==0
    for i,(u,m) in enumerate(zip(obj.ids,obj.shows)):
        assert '#'+u+':checked~.pages .'+m+'{display:block}' in page
        assert f(views[i][1]) in page
    (R/'index.html').write_text(page)
    print('passed structure and CSS-only tab mapping, no remote assets, not browser rendered')
if __name__=='__main__':main()
