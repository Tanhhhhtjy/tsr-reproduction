"""Standalone view from audited paired counts. Pure CSS switches, no text or sample identifiers."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
s=local('summary.json')
assert hfile(R/'summary.json')==local('checks/audit-stats.json')['result_hash']
assert local('checks/length-audit.json')['verified']
a=local('checks/length.json');g=local('checks/anchor.json')
labels=dict(base='原规则首选',current='固定本代首选',short='总选较短稿',raw='只看有题概率')
def panel(z):
 v=s[z];goal='同题两代各自的首稿' if z=='cross' else '同代内部的合规满分稿'
 head=v['relative']['base'];n=head['n']
 def stripe(title,t):
  bad,good=t['lost'],t['gained']
  return f'<div class="comp"><span>{title}</span><div class="lost"><i style="width:{bad*2.8}%"></i><b>−{bad}</b></div><div class="won"><i style="width:{good*2.8}%"></i><b>+{good}</b></div><strong>{good-bad:+d}</strong></div>'
 def row(title,t):
  return f'<tr><th>{title}</th><td>{t["baseline"]}</td><td>{t["ours"]}</td><td>{t["net"]:+d}</td><td>{t["CI"][0]:+d} 到 {t["CI"][1]:+d}</td></tr>'
 items=[(value,v['relative'][key])for key,value in labels.items() if key in v['relative']]
 cols=''.join(stripe(t,val)for t,val in items)
 nums=''.join(row(t,val)for t,val in items)
 return f"""<section id="{z}" class="cohort"><div class="intro"><div><h2>{goal} · {n} 题</h2>每一行都用同一批题。换好与换坏同时计入。</div><div class="total">{head['baseline']} → {head['ours']}</div></div>
 <div class="comp header"><span>比较对象</span><div class="l">失去合格稿</div><div>新增合格稿</div><span>净增</span></div>{cols}
 <div class="wrap"><table><thead><tr><th>对照方法</th><th>对照</th><th>新读数</th><th>差</th><th>95% 区间 · 题</th></tr></thead><tbody>{nums}</tbody></table></div>
 <p>只给会影响单答判断的 {v['conditional']['scored']} 个问题读分。其余问题的严格合格数与换稿无关，均已计入总分母。区间按题配对重抽。</p></section>"""
def side(key,title):
 v=a[key];q=v['by_approval'];wins=q['11']+q['01'];prior=q['11']+q['10']
 return f"""<div class="row"><h3>合格稿{title} · {v['n']} 题</h3><div class="bar"><div style="width:{100*prior/v['n']:.3f}%">{prior}</div><span>只看有题概率</span></div><div class="bar teal"><div style="width:{100*wins/v['n']:.3f}%">{wins}</div><span>扣掉无题概率</span></div><p>救回 {q['01']}，失去 {q['10']}，净变化 {wins-prior:+d}</p></div>"""
q=a['clear'];t=g['strict'];e=g['ordinal']
doc="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>看题目能帮模型挑稿吗</title><style>
*{box-sizing:border-box}body{margin:0 auto;padding:28px 4vw 50px;font-family:system-ui,"Noto Sans CJK SC",sans-serif;max-width:1050px;color:#152e38;background:#f5f6f1;font-size:16px;line-height:1.65;font-variant-numeric:tabular-nums}header{max-width:780px}small{font-size:.79rem;letter-spacing:.07em;color:#426162}h1{font-size:clamp(1.75rem,4vw,2.5rem);line-height:1.23;margin:9px 0 16px}p{margin:.65rem 0;color:#415964}h2,h3{font-size:1.18rem;line-height:1.4;margin:.4rem 0}section{background:#fff;border:1px solid #dce4df;border-radius:14px;padding:clamp(12px,3vw,26px);margin:12px 0}label{display:inline-block;color:#344f52;border:1px solid #a9c0b8;padding:6px 14px;cursor:pointer;border-radius:25px;margin-top:12px}input{position:absolute;opacity:0;width:1px}input:checked+label{background:#173f45;color:white}input:focus-visible+label{outline:3px solid #b96827}#c:checked~#same,#s:checked~#cross{display:none}.intro{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;color:#375052;margin-bottom:12px}.total{font-size:1.65rem;color:#143f45;font-weight:650}.comp{display:grid;grid-template-columns:28% 31% 31% 10%;min-height:42px;align-items:center}.header{color:#526767;font-size:.87rem}.comp>div{padding:0 .5em;position:relative}.l,.lost{text-align:right}.comp>:last-child{text-align:right}.comp b{position:relative;z-index:1}.lost{border-right:1px solid #687878}.lost i,.won i{top:1px;height:calc(100% - 2px);position:absolute}.lost i{right:0;background:#ffd5ac}.won i{left:0;background:#ade3d4}.wrap{overflow:auto}table{margin-top:15px;width:100%;border-collapse:collapse;text-align:right;font-size:.93rem;white-space:nowrap}td,th{border-top:1px solid #d9e0db;padding:7px 4px}th:first-child{text-align:left}.split{display:grid;grid-template-columns:1fr 1fr;gap:15px}.bar{background:#edf2f1;position:relative;margin:8px 0;border-radius:4px;overflow:hidden}.bar div{background:#526a83;color:white;text-align:left;font-weight:bold;padding:3px 9px}.bar span{position:absolute;right:6px;top:4px;font-size:.87rem;color:#142f32;background:#edf2f1e8;padding:0 4px}.teal div{background:#006b64}.row p{font-size:.94rem}a{color:#075a67}@media(max-width:700px){.split{grid-template-columns:1fr}.comp{font-size:.77rem}.comp.header{font-size:.71rem}body{font-size:.95rem}.header>div{padding:0 .14em}}@media print{.cohort{display:block!important}label{display:none}section{break-inside:avoid}}
</style><main><header><small>TSR · 2026.12.22　同一重建链的开发题</small><h1>看了题目，更容易写出的稿就更好吗？</h1><p>让同一模型读同一份答案两次。一次给题目，一次拿掉题目。选择看题后每个词元的对数概率平均提升更大的稿。合格要求两位隔离的同家族 AI 审者都认可该稿能作示范。</p><b>两种选稿场景都没有稳定超过原首选。</b></header>
<input type="radio" id="c" name="v" checked><label for="c">两代之间</label>
<input type="radio" id="s" name="v"><label for="s">同一代内</label>
"""
doc+=panel('cross')+panel('same')
doc+=f"""<section><h2>为什么一批题能多选对，另一批却选坏了</h2><p>只看两代之间明确一好一坏的 82 题。这里的长短按字符数计算，横条表示该组挑中合格稿的比例。</p>
<div class="split">{side('clear_YS','较短')}{side('clear_YL','较长')}</div>
<p>另按模型词元数核算，{q['token_unequal']} 对稿长短不同。其中 {q['boost_short']} 对在计入长稿独有的尾段后，短稿的相对分差上升。{q['to_short']} 对翻向短稿，{q['to_long']} 对翻向长稿。这是完整分数的事后拆账，没有截断回答。</p></section>
<section><h2>只拿同一份反例当参照，能辨出哪稿更好吗</h2><p>另查旧训练题的 139 组完整比较。两稿直接对比有共同胜者的 {t['direct']} 道中，{g['same_side_decisive']} 道两稿都赢反例或都输反例，只有 {t['has_order']} 道能按一胜一负排出顺序。加上胜负强弱和平局，覆盖 {e['direct_agree']+e['direct_contradict']} 道，仍漏 {e['direct_missed']} 道。</p><p>这些是重用旧票的开发观察。题组不能相加，也没有测过换稿后训练能提升多少。</p></section>
<footer><a href="REPORT.md">主报告</a>　<a href="ANCHOR.md">共同反例</a>　<a href="REPLAY.md">复算</a>　<a href="summary.json">机器结果</a></footer></main></html>
"""
out=R/'index.html'
if out.exists():assert out.read_text()==doc
else:
 with out.open('x')as f:f.write(doc)
print('local HTML',hfile(out))
