"""Render only aggregate information to a standalone HTML file. No JS, download, or prompt text."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
u=prior('summary.json');v=prior('checks/sensitivity.json')
b=prior('checks/independent.json');p=prior('checks/independent-pressure.json')
assert p['verified']and b['verified']and p['inputs']==sha(R/'checks/sensitivity.json')and v['summary']==b['summary']==sha(R/'summary.json')
def rowbar(label,lo,hi,n):
 return f'''<div class="row"><span>{label}</span><span class="value">{lo:,}–{hi:,} / {n:,}　{lo*100/n:.1f}–{hi*100/n:.1f}%</span>
 <span class="band"><span style="left:{100*lo/n:.5f}%;width:{100*(hi-lo)/n:.5f}%"></span></span></div>'''
def main(k,mode):
 a=u['domains'][k];d=a[mode];e=v['data'][k][mode]
 cells=e['HB']['cross'];f=a['population'];n=f['sampled'];N=f['positions'];t=d['joint_best'];y,m=t['sample_only'];no=n-m;unknown=m-y
 assert sum(cells.values())==n and t['design']['free']['400'][1]==e['both']['views']['all']['upper']
 rs=['H_single','both_N','R_win','joint_H','joint_best']
 nm=['本代示范双认可','本代示范和反例均双否','反例直接赢本代示范','本代首选的三项支持','可在两份首选中任选时的三项支持']
 ctr=''.join(rowbar(q,*d[h]['design']['free']['400'],N)for q,h in zip(nm,rs))
 cellshtml=''
 for i,title in zip('+-?',['至少一份符合','没有一份符合','资格不确定']):
  cellshtml+='<tr><th>'+title+'</th>'+''.join(f'<td>{cells[i+j]}</td>'for j in '+-?')+'</tr>'
 risk=e['both']['least_to_half']
 warning=(f'照此假设，若再把最有影响的 {risk} 行确定失败改作未知，允许任选时的上端就触及一半。' if risk else '即使不再改变任何意见，允许任选时的上端也跨过一半。')
 population='所有完整步'if k=='all'else'只看靠上一代才配成对的行'
 tag='原两票口径'if mode=='review_rule'else'把分歧也当成未知'
 return f'''<article id="{k}-{mode}">
 <h2>{population}　<small>{tag}</small></h2>
 <p>旧抽签里有 <strong>{n}</strong> 行进入这个范围，{f["with_HB"]} 行有两份示范的单答意见，{f["direct"]} 行还能比示范和反例。</p>
 <div class="stack" aria-hidden="true"><i style="flex:{y}"></i><i style="flex:{unknown}"></i><i style="flex:{no}"></i></div>
 <div class="legend"><span>符合 <b>{y}</b></span><span>待定 <b>{unknown}</b></span><span>无法同时符合 <b>{no}</b></span></div>
 <p class="note">给挑稿器最大的便利，让它知道该留哪篇。按这个口径，即使待定都符合，最多也只有 <strong>{m}/{n}</strong> 行能拿到三项支持。</p>
 <h3>只看两端各自能不能过</h3>
 <table><thead><tr><th>两份首选</th><th>反例双否</th><th>反例不符</th><th>反例未定</th></tr></thead><tbody>{cellshtml}</tbody></table>
 <p>本代和临时首选两篇都无法取得双认可的有 {e["HB"]["absent_exemplar"]} 行，反例无法取得双否的有 {e["HB"]["absent_reject"]} 行，重叠 {e["HB"]["both_missing"]} 行。上表只看单答，三项支持还须直接比较也认可同一份示范。</p>
 <details><summary>能否外推到这 {N:,} 个训练位置</summary>
 <p>只靠实际记录，允许任选时三项支持可为 {t["no_extrapolation"][0]:,} 到 {t["no_extrapolation"][1]:,}，不能判断全表过半与否。</p>
 <p>若接受原抽签随机、行号对齐且逐行判定不随抽签改变，下面给出条件范围。旧规则的两组共十项同时覆盖至少 95%。把分歧也放开的一页是同方法的敏感性结果，不与主页共同保证。灰色竖线表示一半。</p>
 {ctr}<p class="note">{warning}</p><p>未审的按最坏或最好处理。范围只指这些模型和审读流程下的证据，不能换算为真人评判、下游质量或训练成功率。</p>
 </details></article>'''
style='''
*{box-sizing:border-box}body{font:16px/1.63 system-ui,"Noto Sans SC","Microsoft YaHei",sans-serif;color:#153437;background:#f5f4ef;margin:0;font-variant-numeric:tabular-nums}main{max-width:900px;padding:34px clamp(14px,4vw,40px) 60px;margin:auto}
h1{font-size:clamp(1.65rem,4vw,2.4rem);line-height:1.35;margin:8px 0}h2{font-size:1.3rem;margin:0}h3{font-size:1.1rem}small{font-size:.86rem;font-weight:600;color:#41636b}
label{padding:.4em .2em .4em 0;display:inline-block;margin-right:12px;cursor:pointer}input:checked+label{color:#0a645c;font-weight:bold}input{accent-color:#086452}
article{display:none;border:1px solid #c7d4d0;background:#fff;padding:clamp(12px,3vw,25px);margin:14px 0;border-radius:11px}
#all:checked~#rule:checked~#all-review_rule,#added:checked~#rule:checked~#added-review_rule,#all:checked~#free:checked~#all-all_uncertain_free,#added:checked~#free:checked~#added-all_uncertain_free{display:block}
.stack,.legend{display:flex;overflow:hidden;justify-content:space-between;gap:3px}.stack{height:24px;border-radius:4px}.stack i:first-child{background:#147664}.stack i:nth-child(2){background:repeating-linear-gradient(135deg,#e9d89a 0 5px,#f7ecbd 5px 9px)}.stack i:last-child{background:#a84830}.legend{font-size:.88rem;padding:.5rem 0}.legend b{font-size:1.1rem}
p.note{padding:12px 15px;border-left:4px solid #126559;background:#edf6f2}table{width:100%;border-collapse:collapse;font-size:clamp(.8rem,2vw,1rem)}th,td{padding:7px 4px;border-bottom:1px solid #e0e7e5;text-align:center}th:first-child{text-align:left}thead th{color:#395764}td:nth-child(2){background:#f1f6f3}
summary{font-weight:bold;color:#0b5f56;cursor:pointer;padding:.5rem 0}a{color:#085851;text-underline-offset:.2em}.row{display:flex;flex-wrap:wrap;justify-content:space-between;margin:12px 0;font-size:.91rem}.value{font-weight:600}
.band{display:block;width:100%;height:13px;position:relative;background:#e7eeeb;margin:6px 0}.band span{position:absolute;top:0;bottom:0;background:#2d7a73}.band:after{content:"";position:absolute;left:50%;top:-4px;bottom:-4px;border-right:2px solid #554333}
'''
html='''<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>两份首选够不够</title><style>'''+style+'''</style><main><small>TSR 研究 · 历史开发记录 · 2026 年 12 月 27 日</small>
<h1>即使挑对了首选，材料够好吗？</h1>
<p>模型从本代和临时模型各留一份首选，再用一份反例教它该避开什么。我们检查三件事。示范单看是否合格，反例单看是否不合格，直接比较时两位审读者是否也都支持示范。每份判断来自两名同家族 AI 审读者。</p>
<input id="all" type="radio" name="base" checked><label for="all">全部训练位置</label>
<input id="added" type="radio" name="base"><label for="added">仅靠旧代才配成对</label><br>
<input id="rule" type="radio" name="view" checked><label for="rule">按原双票标准</label>
<input id="free" type="radio" name="view"><label for="free">把分歧也算未定</label>
'''+''.join(main(k,j)for k in ['all','added'] for j in ['review_rule','all_uncertain_free'])+'''
<p><small>这两组范围重叠，不能相加。首选不合格没有否定其他备选。页面内计算结果固定，无远程请求。</small></p>
<a href="REPORT.md">核查与口径</a>　<a href="../dream-choice-20261227/index.html">查看实际挑稿</a>　<a href="REPLAY.md">复算入口</a></main></html>'''
p=R/'index.html'
if p.exists():assert p.read_text()==html
else:
 assert not(R/'SHA256SUMS').exists()
 with p.open('x')as t:t.write(html)
print('html',sha(p))
