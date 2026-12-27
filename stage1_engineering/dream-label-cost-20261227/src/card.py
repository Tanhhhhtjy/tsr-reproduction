"""Offline display. All amounts precomputed from the sealed records. No model or client data."""
import json,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
s=read('summary.json')
assert sha('summary.json')==read('checks/independent.json')['summary']and sha('checks/rows.json')==s['rows']
rows=read('checks/rows.json');data=[]
for k,caption in [('full','训练全位置'),('live','到第一个结束符'),('body','仅正文')]:
 t=s['means']['all'][k]['sign'];moves=[]
 for line in t['adverse_order']:
  x=rows[str(line)];r=x['v']
  moves.append([line,('旧代'if r['old']else'本代'),abs(r[k]),('两人均判明显' if r['clear']else'至少一人判略胜'),('反例' if r['sign']==-1 else '示范')])
 assert math.isclose(sum(x[2]for x in moves),t['cost']*139)
 balance=[t['sum_upper']+sum(r[2]for r in moves[:i])for i in range(len(moves)+1)]
 assert next(i for i,v in enumerate(balance)if v>=0)==t['min_reversals']
 data.append(dict(caption=caption,all_good=t['best_sum'],labels=t['nominal_saved_sum'],upper=t['upper'],lower=t['lower'],n=t['min_reversals'],moves=moves,balance=balance))
page='''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>139 对旧答案 · 把误判的代价算回来</title>
<style>
*{box-sizing:border-box}body{background:#f8f6f1;color:#1a3035;max-width:970px;padding:2em 4%;font:16px/1.7 system-ui,sans-serif;margin:auto;font-variant-numeric:tabular-nums}header,footer{display:flex;flex-wrap:wrap;justify-content:space-between;font-size:14px;color:#355e5f}h1{font-size:clamp(25px,4.4vw,41px);margin:.62em 0 .15em;line-height:1.32}h2{font-size:20px;margin-bottom:.3em}p{margin:.65em 0}a{color:#146664}small,footer{color:#586870}section{background:#fff;border:1px solid #dfe4df;border-radius:12px;padding:1.1em 1.25em;margin:1.2em 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}.grid>div{display:flex;flex-direction:column;gap:5px}strong{font-size:clamp(20px,4vw,32px)}.pos{color:#066657}.neg{color:#a2381c}.loss{border-left:4px solid #bc6542;padding-left:12px}.line{display:grid;align-items:center;grid-template-columns:136px 1fr 74px;gap:10px;margin:.5em 0;font-size:15px}.note{font-size:14px}.track{height:20px;background:#f3f2ed;border-radius:3px}.bar{height:100%;border-radius:3px}.line b{text-align:right}select{background:white;color:inherit;padding:5px;font:inherit;border-radius:6px;border:1px solid #879699}input{width:100%;accent-color:#146664;cursor:pointer}table{width:100%;font-size:14px;border-collapse:collapse}td,th{text-align:left;border-top:1px solid #e3e6e2;padding:6px 4px}th{color:#254849}summary{cursor:pointer;color:#156963}details{margin:.8em 0}.switch{margin-top:1em}#n{font-weight:bold}tr.reversed{background:#fff1e5}.scroll{overflow-x:auto}@media(max-width:600px){body{padding:1em 3%}.grid{grid-template-columns:1fr}section{padding:.8em}.line{grid-template-columns:108px 1fr 55px;font-size:13px}table{min-width:510px}}
</style>
<header><b>TSR　/　同一批答案，两种记账方向</b><a href="REPORT.md">核查记录</a></header>
<h1>学得很坚定，方向对了吗？</h1>
<p>每道题都有一份示范和一份反例。139 道题中，另两位 AI 审读者都支持示范的有 <b>75</b> 道，都更喜欢反例的有 <b>34</b> 道，另有 <b>30</b> 道没有一致赢家。下面对同一次训练前后的权重算账，未定题都往最有利的方向算。</p>
<div class="switch"><label>计分到哪里　<select id="mode"><option value="0">原训练的全部位置</option><option value="1">模型真正停止的位置</option><option value="2">只算答案正文</option></select></label></div>
<section>
<div class="grid"><div><small>按训练清单 · 每对节省的损失</small><strong id="orig" class="pos">+0.575</strong><span>始终把原示范当胜方。</span></div>
<div><small>按双审意见 · 每对至多节省</small><strong id="best" class="neg">−0.247</strong><span id="range">这里负数表示损失增加。</span></div></div>
<h2>把 139 题加在一起</h2>
<div class="line"><span>假设全选对</span><div class="track"><div class="bar" style="background:#197b70" id="maxbar"></div></div><b id="max"></b></div>
<div class="line"><span>扣去逆向代价</span><div class="track"><div class="bar" style="background:#bb5734" id="costbar"></div></div><b id="cost"></b></div>
<p class="note" id="total"></p>
<p class="note">用原训练的偏好损失计算。模型向正确方向移动再多，每题最多省约 0.693。往错的方向移得很远时，损失可以超过这个数很多倍。这个量不等于读者打分或生成胜率。</p>
</section>
<section><h2>如果审读者也会看错</h2>
<p id="need"></p>
<label>把代价最大的 <span id="n">0</span> 道争议改判成对模型有利</label>
<input aria-label="假设改变的题数" id="slider" type="range" min="0" max="35" value="0" step="1">
<p id="outcome"></p><small>这里只是假定，未改历史审读意见、模型和训练清单。橙色行是滑块假设涉及的题。</small>
<details><summary id="list"></summary><div class="scroll"><table><thead><tr><th>原行号</th><th>反例来自</th><th>双审偏好</th><th>强度</th><th>相对最优代价</th></tr></thead><tbody id="rows"></tbody></table></div></details></section>
<p class="loss">把结束后仍计分的两个位置算进去，原标签每题多省 0.101。按两人共同意见算，同一组未定方向无论怎样取，反而每题多损失 0.226 至 0.443。不能据此断言去掉末尾再训练一定有效。</p>
<footer>同分换稿开发题 · 同家族 AI 可能共同误判 · 不代表新题　<a href="REPLAY.md">来源与复算</a></footer>
<script>
const D=__DATA__;
const el=k=>document.getElementById(k);
function sg(x,f=3){return (x>=0?'+':'−')+Math.abs(x).toFixed(f)}
function show(){const d=D[Number(el('mode').value)],t=Number(el('slider').value);
let cost=d.all_good-d.balance[0],set=(k,x)=>el(k).textContent=x;
set('orig',sg(d.labels/139));set('best',sg(d.upper));el('best').className=d.upper>=0?'pos':'neg';
set('range','所有可能平均值从 '+sg(d.lower)+' 到 '+sg(d.upper)+'。');
set('max',sg(d.all_good,2));set('cost',sg(-cost,2));
el('maxbar').style.width=d.all_good/1.2+'%';el('costbar').style.width=cost/1.2+'%';
set('total','对照双审方向，共有 '+d.moves.length+' 题往反方向移动。按最有利情况，139 题合计 '+sg(d.balance[0],2)+'。');
set('need',d.n?'即使未定题都站在模型这边，也至少得推翻 '+d.n+' 题的双审意见，才有可能不亏。':'这个口径下，未定题都朝有利方向时已可能不亏。');
set('n',String(t));set('outcome','每题平均改进的上界变为 '+sg(d.balance[t]/139)+'。');el('outcome').className=d.balance[t]<0?'neg':'pos';
set('list','查看 '+d.moves.length+' 道逆向题的代价');
el('rows').innerHTML=d.moves.map((r,i)=>'<tr class="'+(i<t?'reversed':'')+'"><td>'+r[0]+'</td><td>'+r[1]+'</td><td>'+r[4]+'</td><td>'+r[3]+'</td><td>'+r[2].toFixed(3)+'</td></tr>').join('')}
el('mode').onchange=()=>{el('slider').value='0';el('slider').max=D[Number(el('mode').value)].moves.length;show()};el('slider').oninput=show;show();
</script></html>'''
p=R/'index.html';b=page.replace('__DATA__',json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))).encode()
if p.exists():assert p.read_bytes()==b
else:
 with p.open('xb')as out:out.write(b)
print(sha(p))
