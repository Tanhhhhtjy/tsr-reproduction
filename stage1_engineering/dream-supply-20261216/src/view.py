"""One local HTML file, no source text or external requests. Switch outcome rules using CSS."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def num(x):
 return str(int(x)) if float(x).is_integer() else f'{x:.2f}'
def pct(x):
 return f'{x:+.1f}'.replace('-','−')
def render():
 r=read(R/'summary.json');assert read(R/'checks/independent.json')['summary']==hfile(R/'summary.json')
 sel=read(R/'checks/selection.json');bridge=read(R/'checks/bridge.json')
 n=r['n'];assert n==sel['n'];m=r['n_common'];assert m==bridge['common_n']
 labels={'H':'只用当前模型','B':'只用临时模型','mix':'两代分担 7 次','both':'合用全部 14 次'}
 status='观察到混合覆盖收益，仍需独立验证' if r['rollup']['summary']['primary']['meets'] else '没有证实平分次数对两方都占优'
 buttons='';panels='';css=''
 for j,(key,label,note) in enumerate([('primary','两票同意','每份答卷要求两位隔离审者都认可。'),('score5','仅限原满分','两票都认可，且原判官打了 5 分。'),('one','只看甲组','只看每题第一组审者认可。'),('two','只看乙组','只看第二组审者认可。'),('unconfirmed_as_good','未决从宽','仅将双否记为失败。两边同样从宽，不等于所有偏差的最坏情形。')]):
  a=r['rollup']['summary'][key];table=''
  assert a['n']==n
  buttons+=f'<input name="tab" id="tab{j}" type="radio" {"checked" if j==0 else ""}><label for="tab{j}">{label}</label>'
  css+=f'#tab{j}:checked ~ .t{j}'+'{display:block} '
  for k,x in labels.items():
   v=a['covered'][k]
   table+=f'<div class="bar {k}"><div>{x}</div><span><i style="width:{100*v/n:.4f}%"></i></span><strong>{num(v)}</strong></div>'
  for k in ('H','B'):
   v=a['contrasts']['mix-'+k];table+=f'<p class="comparison">混合相对{labels[k]} <b>{pct(v["pp"])} 个百分点</b>　95% 区间 {pct(v["lower"])} 至 {pct(v["upper"])}</p>'
  o=a['overlap']
  panels+=f'<article class="t{j}"><p>{note} 合计 {n} 题。条形长度表示至少有一份符合要求的题目比例，右侧为题数。</p>{table}<aside>只有当前代 {o.get("onlyH",0)} 题，只有临时模型 {o.get("onlyB",0)} 题，两代都有 {o.get("both",0)} 题，两代均无 {o.get("none",0)} 题。</aside></article>'
 rows=''
 for k,x in labels.items():
  z=sel['counts'][k]
  rows+='<tr><th>'+x+'</th>'+''.join('<td>'+num(z[y])+'</td>' for y in ['offered','top','selected','random_pick','unavailable'])+'</tr>'
 br=bridge['counts'].get('bad_R',{});pieces=bridge['mutually_exclusive'].get('bad_R',{})
 steps=''.join(f'<li>{what}<b>{pieces.get(code,0)} 题</b></li>' for code,what in [('F','原选择已获认可'),('alwaysH','改用上轮入选稿可以补上'),('top','需找其他满分稿'),('any_slot','只在较低分里找到'),('any_new','仅额外独立作答补上'),('unresolved','仍未找到双认可稿')])
 assert sum(pieces.values())==br.get('n',0)
 doc="""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>同样七次机会，两代合作有帮助吗</title>
<style>
:root{--ink:#132d37;--muted:#4e6572;--pop:#096757;--thin:#d4e2df}
body{background:#f6f6ef;color:var(--ink);font:17px/1.65 system-ui,'PingFang SC',sans-serif;margin:0;font-variant-numeric:tabular-nums}
main,header{max-width:900px;margin:auto;padding:1.5rem 3.5vw}
h1{font-size:clamp(29px,4.7vw,49px);line-height:1.17;letter-spacing:-.02em;margin:.4em 0}
h2{line-height:1.3;font-size:1.37em}small,footer,p{color:var(--muted)}
section{border-top:1px solid #8da7a5;padding-bottom:1.6rem}aside{color:var(--pop);background:#e4f0e9;padding:.75rem 1rem}
span{background:#dbe6e3;display:block;height:14px}span i{display:block;height:100%;background:#44798b}
.mix i{background:#096757}.both i{background:#819293}.both{margin-top:.7rem;border-top:1px dashed #a1b7b8}
.bar{display:grid;grid-template-columns:minmax(7.3em,22%) 1fr 4.1em;align-items:center;padding:.5rem 0}
strong{text-align:right}input{position:absolute;opacity:0}
label{display:inline-block;cursor:pointer;border:1px solid #b4c6c4;padding:.3rem .65rem;margin:0 .45rem .4rem 0;border-radius:.35rem}
input:focus-visible+label{outline:2px solid #98571c;outline-offset:3px}
input:checked+label{background:var(--pop);color:white;border-color:transparent}
article{display:none}table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:.92rem}
th,td{text-align:right;padding:.65rem .55rem;border-bottom:1px solid var(--thin)}th:first-child{text-align:left}
.scroller{overflow:auto}.comparison{margin:.5em 0}.comparison b,li b{color:var(--pop)}
ol{padding:0;list-style:none}li{display:flex;justify-content:space-between;padding:.35rem 0;border-bottom:1px solid var(--thin)}
footer{font-size:.9rem;border-top:1px solid #8da7a5;padding-top:.75rem}a{color:var(--pop);text-decoration-thickness:.08em}
@media(max-width:570px){body{font-size:15px}.bar{grid-template-columns:8em 1fr 3.8em}section{padding-bottom:.8rem}}
@media print{section{break-inside:avoid}label,input{display:none}article{display:none!important}article.t0{display:block!important}}
"""+css+f"""</style></head><body><header><small>TSR　/　开发集存档复核　/　2026.12.16</small>
<h1>只给七次机会，两代合作能多覆盖几题？</h1><p>每题有两代模型各自写的七份答卷。我们固定这些旧答卷，只改变允许使用哪些槽位。第一步先检查能不能找到好回答，第二步才看训练时的打分规则能不能挑中它。</p>
<aside><b>{status}。</b> 主判断要求七次混合相对两个单代的配对区间下界都高于零。</aside></header><main>
<section><h2>一　至少有一份合格答卷的题数</h2>{buttons}{panels}
<p>混合方案中，一半组合取当前代 3 份与临时模型 4 份，另一半相反。每题遍历 2,450 种组合，所以会有小数。同一道题只贡献一个期望值。14 次一行增加了作答次数，分开阅读。区间用题级配对自举计算。</p></section>
<section><h2>二　有这样一份答卷，最后能挑中吗</h2>
<div class="scroller"><table><thead><tr><th>可用答卷</th><th>有好稿</th><th>有满分好稿</th><th>按优先级选到</th><th>随机选到</th><th>无可用满分</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>表中只计两票同意。固定原负例、2,500 字符限制和原始 5 分要求。并列时优先取临时模型，再按原顺序。随机列也只从合规的 5 分槽里取。没有可用满分稿计零题。改变取样次数没有改变模型当时经历的训练。</p></section>
<section><h2>三　把原来的负例也算进来</h2>
<p>两项研究共同保留 {m} 题。以下仅限原负例被两位审者都否定的 {br.get('n',0)} 题，按首次找到好稿的地方归类，每题只计一次。表中独答是另写的工作草稿，没有被放入原候选池。</p><ol>{steps}</ol>
<p>这只是可供选择的上限。单独审读回答的结果不足以证明它们适合配成对训练，也没有直接测量训练后的效果。</p></section>
<footer>这里只审查两代入选稿本来都拿满分且发生替换的开发题。双审为同家族、相互隔离的 AI 会话。审者可能共同误判。<br>
<a href="REPORT.md">供给分析完整报告</a>　<a href="../dream-disagreement-20261216/index.html">独立作答与直接选稿的比较</a>　<a href="REPLAY.md">复算办法</a></footer></main></body></html>"""
 dst=R/'index.html'
 if dst.exists():assert dst.read_text()==doc
 else:dst.write_text(doc)
 print('rendered',n,'topics',hfile(dst))
if __name__=='__main__':render()
