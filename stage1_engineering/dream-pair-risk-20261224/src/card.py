"""Build a self-contained, no-network, no-browser-dependencies comparison card."""
from pathlib import Path
from string import Template
import json
R=Path(__file__).resolve().parents[1]
d=json.loads((R/'summary.json').read_bytes())['comparisons']
c=json.loads((R/'checks/matched.json').read_bytes())['opinions']['-1']
a=c['union']['opp'];p=c['union']['YN'];m=c['union']['NY']
frozen=json.loads((R/'checks/baseline.json').read_bytes())['measures']
groups=['reverse','forward','open']
def view(k):
 x=d[k];assert x['budget']==14
 names=['审读反例','审读示范','原反例分','随机抽题']
 bars=[]
 for mode,label in zip(['neg','pos','old','random'],names):
  part=frozen[k]['neg']if mode=='old'else x['at_budget'][mode]
  v=[part[t]['value']for t in groups];assert abs(sum(v)-14)<1e-8
  f=''.join('<span class="'+t+'" style="width:'+str(round(100*y/14,8))+'%">'+format(y,'.2f')+'</span>' for t,y in zip(groups,v))
  bars.append('<div class="row"><div>'+label+'</div><div class="bar">'+f+'</div></div>')
 details=[]
 for t,lab in [('YN','示范好，反例差'),('NY','示范差，反例好'),('NN','两份都差'),('YY','两份都好'),('rest','至少一边未定')]:
  if t=='rest':v=[sum(nn[q] for z,nn in c['counts'][k].items()if 'U'in z)for q in groups]
  else:v=[c['counts'][k][t][q]for q in groups]
  details.append('<tr><td>'+lab+'</td>'+''.join('<td>'+str(q)+'</td>'for q in [sum(v)]+v)+'</tr>')
 h='本代示范与反例' if k=='H'else '临时模型的示范与同一反例'
 ci=x['ci']['neg_minus_pos'];xx=x['same_origin_grade_length_sign']
 v=x['total']
 return (f'<section id="{k}"><h2>{h}</h2><p>139 题中有 {v["reverse"]} 题反例赢，{v["forward"]} 题示范赢，{v["open"]} 题未定。</p>'
 +'<div class="legend"><b>反例赢</b><b>示范赢</b><b>未定</b></div>'+''.join(bars)
 +'<p class="note">每行合计 14 题，取期望后四舍五入。前两行逐份随机取一张旧票，反例好或示范差时优先查。第三行按 8B 模型原先给反例的自评分从高到低查。同级随机。</p>'
 +'<h3>把两边单独看，再让另一组审读者比较</h3><div class="scroll"><table><thead><tr><th>单独看两份</th><th>合计</th><th>反例赢</th><th>示范赢</th><th>未定</th></tr></thead><tbody>'+''.join(details)+'</tbody></table></div>'
 +'<p class="note">每份稿的两票都肯定才记好，都否定才记差。右边三列来自独立的成对比较。两次制表共享题目和反例，不加总成两批。</p>'
 +f'<p class="insight">把范围放到全部能判出胜负的题，先查反例相对先查示范的区分率差为 {x["base"]["neg_minus_pos"]["value"]*100:+.1f} 个百分点，题级 95% 区间为 {ci[0]*100:+.1f} 到 {ci[2]*100:+.1f}。只比反例来源、原低分和谁更长都相同的题，该差值为 {xx["neg_minus_pos"]["value"]*100:+.2f} 个百分点。</p></section>')
txt=Template("""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>训练对里，哪边更值得复核</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#faf9f5;color:#213634;font:16px/1.65 system-ui,sans-serif}
main{margin:30px auto 60px;width:min(94%,805px)}header,section{border:1px solid #d5dbd4;padding:clamp(14px,3vw,30px);border-radius:15px;background:#fff}
h1,h2,h3,p{margin:0 0 12px}h1{line-height:1.35;letter-spacing:-.02em;font-size:clamp(24px,4.4vw,34px)}h2{font-size:21px}h3{font-size:18px;margin-top:23px}
.kicker{font-size:13px;color:#43625a;letter-spacing:.055em}header{background:#163734;color:white}header small{color:#cee6d9}header p{font-size:17px;color:#e5eee9}header p strong{font-size:20px;color:#ffda94}a{color:#0a5d52}input{position:absolute;opacity:0}
.switch{margin:20px 0 12px;display:flex;gap:6px}.switch label{cursor:pointer;border-radius:8px;background:#e8ebe5;text-align:center;flex:1;padding:10px 5px;font-weight:600}
section{display:none}#one:checked~#H,#two:checked~#B{display:block}#one:checked~.switch label[for=one],#two:checked~.switch label[for=two]{background:#246c60;color:white}
#one:focus-visible~.switch label[for=one],#two:focus-visible~.switch label[for=two]{outline:3px solid #c6782e}
.legend{display:flex;gap:16px;font-size:13px;margin:10px 0}.legend b:before{display:inline-block;content:"";width:.8em;height:.8em;border-radius:2px;margin-right:5px}.reverse,.legend b:first-child:before{background:#a14121;color:white}.forward,.legend b:nth-child(2):before{background:#25635a;color:white}.open,.legend b:last-child:before{background:#dfe3df;color:#1b3536}
.row{margin:9px 0;display:grid;grid-template-columns:82px 1fr;align-items:center}.bar{border-radius:7px;display:flex;overflow:hidden}.bar span{font:600 15px/2.65 system-ui;text-align:center;font-variant-numeric:tabular-nums}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}td,th{padding:8px;text-align:right;border-bottom:1px solid #e4e7df;white-space:nowrap}th{font-size:14px;color:#385d56}td:first-child,th:first-child{text-align:left}tbody tr:nth-child(-n+2){background:#f9f3e4}td:nth-child(3){font-weight:bold;color:#8c3d20}td:nth-child(4){font-weight:bold;color:#285c4c}.note,footer{color:#45605b;font-size:14px;margin-top:10px}.insight{background:#f2f5ef;padding:13px;margin:16px 0 0}footer{padding:4px 8px}
@media(max-width:520px){.row{display:block;font-size:14px}.bar span{font-size:12px}.switch label{font-size:14px}td,th{padding:5px;font-size:12px}}
@media print{section{display:block;break-inside:avoid}.switch{display:none}}
</style>
<main><p class="kicker">TSR　/　旧开发档案　/　2026.12.24</p>
<header><small>139 道同分换稿题 · 两次制表</small><h1>只有 14 个复核名额，先查哪一边？</h1>
<p>训练清单让模型模仿一份示范、避开一份反例。若另一组审读者更喜欢反例，就有必要复查。这里先用单独看一份答卷的旧意见排优先级，再用两份放一起的旧比较检验。</p>
<p>两张表中至少一次出现“一好一差”的共 <strong>$n / 139</strong> 题，其中 <strong>$m / $n</strong> 题的相关成对比较都支持单看合格的那一份。其余 $rest 题不能靠这个信号分出胜负。</p></header>
<input type="radio" name="round" id="one" checked aria-label="本代示范"><input type="radio" name="round" id="two" aria-label="临时模型示范">
<div class="switch"><label for="one">首次制表 · 本代</label><label for="two">第二次制表 · 临时模型</label></div>
$views
<footer>旧意见来自同模型家族的隔离 AI 会话。本次没有新增审读，未改训练数据。这里只估计有多少值得复查，未测得新的自动筛查器或训练收益。<br><a href="REPORT.md">读数字与局限</a>　<a href="REPLAY.md">核验方式</a>　<a href="checks/independent.json">独立回执</a></footer></main></html>""").substitute(n=a['n'],m=a['all_match'],rest=139-a['n'],views=view('H')+view('B'))
p=R/'index.html'
if p.exists() and (p.read_bytes()==txt.encode() or (R/'SHA256SUMS').exists()):assert txt.encode()==p.read_bytes()
else:
 assert not(R/'SHA256SUMS').exists()
 with p.open('wb')as f:f.write(txt.encode())
