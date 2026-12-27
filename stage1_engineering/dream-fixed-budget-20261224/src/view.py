import sys,html
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_local import *
d=rd('summary.json')
assert d['n']==459 and d['H']==311 and d['T']==290 and list(d['conditional_strict_upper'].values())==[315,311,312]
assert d['increment_over_legacy_replay']['incremental_on_both']==1562
a=rd('checks/conditional.json')['cases']['A']['strata']
assert [a[t]['n']for t in ('10','11','01','00')]==[44,267,23,125]
text='''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>七次机会怎样用 · TSR 开发记录</title>
<style>
:root{color-scheme:light;--ink:#172c37;--mute:#465d68;--teal:#03695a;--red:#924316;--line:#c8d5d3}
*{box-sizing:border-box}body{margin:0;background:#f5f6f1;font:16px/1.7 system-ui,"Noto Sans CJK SC",sans-serif;color:var(--ink);font-variant-numeric:tabular-nums}main{max-width:1020px;margin:auto;padding:30px clamp(16px,4vw,54px) 55px}
nav{border-bottom:1px solid var(--line);display:flex;justify-content:space-between;font-size:13px;padding-bottom:12px}h1{font-size:clamp(28px,4.5vw,44px);line-height:1.23;margin:1em 0 .45em;letter-spacing:-.025em}
h2{font-size:21px;line-height:1.45;margin:0 0 .6em}p{margin:.5em 0 .9em}a{color:var(--teal);text-decoration-thickness:1px;text-underline-offset:4px}nav,.muted,small{color:var(--mute)}.top{max-width:52em;margin-bottom:1.6em}.paper{border:1px solid var(--line);background:#fff;padding:clamp(15px,3vw,29px);border-radius:13px;margin-bottom:20px}
.stack{height:17px;display:flex;overflow:hidden;gap:2px;border-radius:4px;margin:16px 0}.stack span{background:var(--t);flex:var(--k)}.g{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.g b{display:block;font:600 29px/1.2 system-ui;color:var(--t)}.g p{margin:0;font-size:14px}
.note{font-size:14px;color:var(--mute);margin-top:14px;margin-bottom:0}.mono{color:var(--teal);font-weight:700}
.switch{display:flex;flex-wrap:wrap;gap:6px;position:relative}.switch input{position:absolute;clip-path:inset(100%)}label{cursor:pointer;background:#eef2f1;border-radius:6px;font-size:14px;padding:9px 12px}
input:checked+label{background:var(--ink);color:#fff}input:focus-visible+label{outline:3px solid #d47c32;outline-offset:3px}.tab{flex:0 0 100%;min-width:0;display:none;padding-top:8px}
#c0:checked~.r0,#c1:checked~.r1,#c2:checked~.r2,#c3:checked~.r3{display:block}
.stat{font-size:clamp(29px,4vw,42px);font-weight:650;color:var(--teal);line-height:1.4}.rail{position:relative;background:#e9edeb;margin:40px 0 10px;height:14px;border-radius:4px}.rail:before{content:"";position:absolute;left:46.6666667%;top:-6px;bottom:-5px;width:2px;background:var(--ink);z-index:2}
.rail:after{content:"本代 311";font-size:13px;position:absolute;left:46.6666667%;top:-33px;transform:translateX(-50%)}.rail i{display:block;height:100%;border-radius:4px;background:#45ad97}.axis{font-size:12px;color:var(--mute);display:flex;justify-content:space-between}
details{border-top:1px solid var(--line);margin-top:1.1em;padding-top:14px}summary{cursor:pointer;color:#1b625a;font-weight:600}.pair{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-bottom:0}
footer{font-size:14px;margin-top:24px;display:flex;gap:8px 19px;flex-wrap:wrap}
@media(max-width:620px){.g{grid-template-columns:1fr 1fr}.pair{grid-template-columns:1fr;gap:0}label{width:calc(50% - 4px);text-align:center;padding-inline:5px}nav{font-size:12px}}
@media print{.switch .tab{display:block!important}.switch label{display:none}.paper,.tab{break-inside:avoid}}
</style></head><body><main>
<nav><span>TSR　/　开发记录　/　12.24</span><span>459 道已审公开题</span></nav>
<h1>总共只能答七次，<br>要不要分几次给临时模型？</h1>
<p class="top">目前不建议为这个固定比例再投入一批生成和审读。沿用原来对余稿顺序的假设，三次加四次的组合比本代独答七次，<strong>期望最多还可能多覆盖不到 4 道题</strong>。这批题上，本代已经写出合格稿却没有把它挑出来的有 <strong>133 道</strong>。</p>
<section class="paper"><h2>先看两边各答七次的实际记录</h2>
<p>本代是原有模型，临时模型在本代基础上多学了一轮。两位隔离的同家族 AI 审读者都认可一份答卷，才算题里出现了合格稿。</p>
<div class="stack" aria-hidden="true">'''
legend=''
for key,title,color in [('10','仅本代','#167766'),('11','两边都有','#2d6486'),('01','仅临时','#a65225'),('00','两边都没有','#67707a')]:
    k=a[key]['n']
    text+=f'<span style="--t:{color};--k:{k}"></span>'
    legend+=f'<p style="--t:{color}"><b>{k}</b>{title}</p>'
text+='</div><div class="g">'+legend+'''</div>
<p class="note">本代 311 道，临时模型 290 道，合起来 334 道。合起来用的是十四次机会，不能直接和七次比。</p></section>
<section class="paper"><h2>如果每题合计只给七次</h2>
<p>从两边现有七份稿中随机取三份和四份，两种分法等权。选择不同假设，看这批题的<strong>期望上界</strong>怎样变。图轴从 290 起，着色条右端表示上界。</p>
<div class="switch">'''
cases=[('不假定顺序','324.003',d['without_assumptions'][1],'所有未知票都往有利方向算，仍只到约 324 道。往不利方向算则可低至 235.11。这个范围不依赖抽签假设。'),
('固定首选','不足 315',315,'首选按原记录固定，余稿的哈希顺序视作随机，审读结论稳定，各题相互独立。仍不能排除小幅改善。'),
('同分机会均等','不足 311',311,'额外假设同一侧满分稿成为首选的机会相同。允许两边共用采样编号产生相关性。只有这一较强假设下才排除 311。'),
('首位机会差两倍','不足 312',312,'让同分稿中一份成为首选的机会最高可为另一份的两倍，便不能排除 311。本项只用来检查结论对假设有多敏感。')]
for i,(title,val,cut,subtitle)in enumerate(cases):
    text+=f'<input id="c{i}" name="tier" type="radio"'+(' checked'if i==1 else '')+f'><label for="c{i}">{title}</label>'
for i,(title,val,cut,subtitle)in enumerate(cases):
    text+=f'<div class="tab r{i}"><div class="stat">{val} 道</div><div class="rail" aria-hidden="true"><i style="width:{(cut-290)*100/45:.7f}%"></i></div><div class="axis"><span>290</span><span>335</span></div><p>{subtitle}</p></div>'
text+='''</div><details><summary>为什么不能直接断言临时模型更差？</summary>
<p>原来找到一份合格稿就停止审读，留下 2,650 份未知。找到的早晚能帮助限制还有多少好稿，但这取决于审读次序。首位稿的长短出现了相反的偏差，所以不把“同分机会均等”当成定论。</p>
<p>上界基于当时这批回答。主分析的两种条件各用单侧 2.5% 误排除界，属于探索性复盘，不代表独立新题或最终训练表现。</p></details></section>
<div class="pair"><section class="paper"><h2>下一步的质量问题</h2>
<p>311 道有合格稿，原判官只选中 178 道。已有至少 122 道的好稿也被打了满分。优先检查哪种办法能保住原有好稿并且真的换好。</p>
<p class="note">最近一次拆题尝试，两种问法都只有 35/128 个题面能读全，无法比较选稿质量。<a href="../dream-split-20261224/REPORT.md">查原结果</a></p></section>
<section class="paper"><h2>已验证的工程改进</h2>
<p>临时稿全查 70,000 次，旧版早停需 30,631 次，新版 29,069 次。与旧版比又少查 1,562 次，8,531 对训练输入逐字节相同。</p><p class="note">固定回执的离线重放，未测实际提速。<a href="../dream-lazy-pairs-20261224/REPORT.md">查原文件核验</a></p></section></div>
<footer><a href="REPORT.md">工程核查</a><a href="METHOD.md">计算原理</a><a href="REPLAY.md">独立复算</a><a href="summary.json">机器结果</a></footer></main></body></html>
'''
p=R/'index.html'
if p.exists():assert text==p.read_text()
else:
    assert not (R/'SHA256SUMS').exists()
    with p.open('x')as f:f.write(text)
print(sha(p))
