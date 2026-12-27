from pathlib import Path
import sys,json,os,hashlib
R=Path(__file__).resolve().parents[1]
assert sys.flags.isolated and __debug__
J=lambda s:json.loads((R/s).read_bytes())
a=J('summary.json');b=J('checks/independent.json');c=J('checks/independent-footprint.json')
assert b['verified'] and c['verified'] and b['summary']==hashlib.sha256((R/'summary.json').read_bytes()).hexdigest()
line=lambda x:f'{x:0.3f}'
f=c['totals']['steps'];t=a['tables'];m=t['all']
S='''<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>答案一样，训练分会变吗</title><style>
*{box-sizing:border-box}body{margin:0;color:#142f39;background:#f5f3e9;font:16px/1.65 system-ui,sans-serif;font-variant-numeric:tabular-nums}main{max-width:945px;margin:auto;padding:3.8vw 4vw 70px}header{display:flex;justify-content:space-between;border-bottom:1px solid #778d96;font-size:13px;letter-spacing:.07em}h1{font-size:clamp(30px,5vw,50px);margin:.55em 0 .2em;letter-spacing:-.03em;line-height:1.3}h2{font-size:22px;margin:0 0 13px}p{margin:.6em 0}small,footer{color:#44626a}section{padding:22px;background:#fffdf7;border:1px solid #d0d7d3;border-radius:13px;margin:1.5em 0}
button,select{font-size:15px;border:1px solid #90a2a5;border-radius:6px;background:#fff;color:#1a4852;min-height:42px;padding:7px 10px;cursor:pointer}button[aria-pressed=true]{background:#125d59;color:white;border-color:#125d59}button[aria-pressed=true].extra{background:#994321;border-color:#994321} .grid{display:grid;grid-template-columns:1.4fr 1fr;gap:9px}.grid>div{display:grid;gap:7px}.block{background:#e6f2ee;padding:12px;border-radius:6px;text-align:center;color:#125d59;font-weight:bold} .block.second{background:#fcebdd;color:#83391e}#inference{margin:10px 0 17px}.bars{display:grid;grid-template-columns:130px 1fr 55px;align-items:center;gap:9px;line-height:1.4;margin-top:16px} .rail{height:18px;background:#edeae1;border-radius:4px} .fill{height:100%;background:#859a9b;border-radius:4px}.selected{color:#933c16;font-weight:700}.selected .fill{background:#a54920}.bars b{text-align:right}#number{font-size:clamp(30px,6vw,54px);font-weight:bold;color:#963f1e;margin-right:8px}.result{padding-top:12px} .notes{border-top:1px solid #ccd4d0;padding-top:12px;font-size:15px}a{color:#155b65}footer{font-size:14px}@media(max-width:530px){section{padding:14px}main{padding:22px 14px 40px}.bars{grid-template-columns:105px 1fr 47px;font-size:14px;gap:6px} .grid{grid-template-columns:1fr} header{font-size:11px}}
</style></head><body><main><header><span>TSR　/　训练指标核查</span><span>2026 年 12 月 27 日</span></header>
<h1>回答完全一样，训练损失却能下降</h1>
<p>模型写到第一个结束符就停了。但旧训练程序还给换行和第二个结束符算了分。用归档里的两套概率做一次交换，可以只换那两个用户看不到的位置。</p>
<section>
<h2>选择哪一段改用更新后的读数</h2>
<div class="grid">
<div><div class="block">正文　→　首次结束</div><button id="live" type="button" aria-pressed="false">首次结束前用起点</button></div>
<div><div class="block second">换行　→　再结束</div><button id="tail" type="button" class="extra" aria-pressed="true">结束后用更新值</button></div>
</div>
<p id="inference"></p>
<label for="group">查看范围　</label><select id="group"><option value="all">全部 139 对</option><option value="clean">剔除重复和边界异常</option><option value="no_early">没有早期重复</option><option value="M0">以前一代的稿作反例</option><option value="M1">以本代稿作反例</option><option value="supported">两票支持指定方向</option><option value="opposed">两票支持相反方向</option><option value="undecided">没有共同胜方</option></select>
<div aria-live="polite"><div class="result"><span id="number"></span>平均损失，越小越好</div><div id="detail"></div></div>
<div id="bars"></div>
</section>
<p><b>怎么读</b>　只换结束后的读数，平均损失从 0.693 降至 0.317。从未改变任何自然回答的概率。反过来，先把正文和首次结束都改成更新后的读数，再换尾部，平均损失只会从 0.219 降到 0.118。两种计算顺序给出的增量不同。</p>
<section><h2>这两个位置有多常见</h2>
<p>三次历史训练中，按完整训练步还原的 <b>_N_</b> 个配对，双方都出现这个结构。训练一共计入 _TOT_ 个位置，这些结尾占 _EX_ 个，约 _RATE_%。</p>
<p class="notes">上面四个损失用的是其中 139 对有完整模型概率的开发题。不能将这 139 对上的降幅推到全部步骤。两票来自同一家族的两位 AI 评审。无论切到哪类题，图中损失始终按原训练方向计算。</p></section>
<footer>这是一次固定权重的离线演算，只证明指标可以变化。实际模型也改了正文和首次结束，图中无法读出重训以后的质量。<br><a href="REPORT.md">读报告</a>　<a href="summary.json">查看数字</a>　<a href="checks/independent-footprint.json">查阅输入审计</a></footer></main>
<script>
const D=_JSON_;
const $=n=>document.getElementById(n);
let live=false,tail=true;
function draw(){
 const a=D[$('group').value],arm=(live?2:0)+(tail?1:0),key=['base','tail','live','full'][arm],info=a.arms[key];
 $('live').setAttribute('aria-pressed',String(live));$('tail').setAttribute('aria-pressed',String(tail));
 $('live').textContent='至首次结束用'+(live?'更新值':'起点值');$('tail').textContent='结束后用'+(tail?'更新值':'起点值');
 $('inference').textContent=live?'与完整更新模型生成概率相同，单靠本页不能判断答得更好还是更差。':'与起点模型的每一种自然回答概率完全相同，包括提前结束和写满上限。';
 $('number').textContent=info.loss.toFixed(3);
 $('detail').textContent='共 '+a.n+' 对，较起点的平均损失下降 '+info.train.toFixed(3)+'。其中 '+info.gain_count+' 对更低，'+info.decrease_count+' 对更高。';
 $('bars').innerHTML=['base','tail','live','full'].map((k,i)=>'<div class="bars '+(i===arm?'selected':'')+'"><span>'+['都不换','只换停止后','只换到首次结束','两段全换'][i]+'</span><div class="rail"><div class="fill" style="width:'+(100*a.arms[k].loss/Math.log(2))+'%"></div></div><b>'+a.arms[k].loss.toFixed(3)+'</b></div>').join('');
}
$('live').onclick=()=>{live=!live;draw()};$('tail').onclick=()=>{tail=!tail;draw()};$('group').onchange=draw;draw();
</script></body></html>
'''
S=S.replace('_N_',format(f['pairs'],',')).replace('_TOT_',format(f['scored'],',')).replace('_EX_',format(f['after_eos'],',')).replace('_RATE_',format(100*c['fraction'],'.2f')).replace('_JSON_',json.dumps(t,separators=(',',':'),allow_nan=False))
p=R/'index.html'
if p.exists(): assert S==p.read_text()
else:
 assert not(R/'SHA256SUMS').exists()
 with p.open('x') as a:a.write(S)
print('card',len(S),hashlib.sha256(p.read_bytes()).hexdigest())
