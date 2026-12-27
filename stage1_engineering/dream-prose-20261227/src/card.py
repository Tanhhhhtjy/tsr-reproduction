"""Local, no external assets. Contains only the short synthetic control questions."""
import html,json,pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
assert __debug__
s=read('summary.json');z=read('checks/independent.json')
assert z['verified'] and z['decision']==s['decision']
assert sha(R/'checks/sources.json')==s['rows']
packet=read('private/controls.json');data=read('checks/sources.json')
assert sorted(packet)==sorted(data)and len(data)==64
h=html.escape
t=s['groups'];v=t['all']['prose'];a=t['all']['short']
head='''<!doctype html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>从短答到两句话</title><style>
*{box-sizing:border-box}body{margin:0;background:#f0f4f2;color:#19353d;font:16px/1.6 system-ui,sans-serif;font-variant-numeric:tabular-nums}main{max-width:1050px;margin:auto;padding:24px 4vw 65px}header{font-size:13px;letter-spacing:.1em;border-bottom:1px solid #708387;padding:5px 0}h1{font-size:clamp(29px,5vw,43px);margin:.6em 0 .25em;line-height:1.2}p{margin:8px 0}h2{font-size:21px}small{font-size:14px;color:#55686d}table{width:100%;border-collapse:collapse;background:white;text-align:right}td,th{padding:8px;border-bottom:1px solid #dae3df}td:first-child,th:first-child{text-align:left}.ok,.gain{color:#045e55}.bad,.loss{color:#9e3920}.kept{color:#22598a}.neither{color:#525c64}nav{display:flex;flex-wrap:wrap;align-items:center;gap:.6em;padding:12px 0}select{padding:7px 5px;border:1px solid #8caaa5;border-radius:4px;background:white;color:#164b4b;max-width:100%;font-size:15px}.info{background:#184e4d;color:#fff;padding:16px;margin:16px 0;border-radius:6px}details{background:white;border-bottom:1px solid #cad7d2;padding:11px 17px}summary{cursor:pointer}summary span{float:right;font-size:15px}summary small{display:inline-block;min-width:149px}article{padding:13px;border:1px solid #cbd4d1;border-radius:4px;overflow-wrap:anywhere}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:11px}.quote{border-left:4px solid #76a99a;padding-left:13px;margin:10px 0}mark{background:#e2efe9;color:#10453a;padding:0 4px;font-weight:bold}a{color:#1a5965}footer{padding-top:20px}#score{font-size:15px}.winner{background:#d3ebe7}.weaker{background:#fbe5d8}
@media(max-width:700px){main{padding:22px 12px} .grid{grid-template-columns:1fr}summary span{float:none;display:block}summary small{min-width:120px}article{padding:7px}td,th{padding:6px 4px;font-size:14px}details{padding:12px 8px}}
</style></head><body><main><header>TSR　/　8B 自评　　2026 年 12 月 27 日</header><h1>只改题里一个数，模型会换答案吗？</h1>
<p>每组有两道几乎一样的题。第一版甲对，第二版乙对。两稿分别送给同一模型核查，答稿一字不改。只有两次都选对，才算分清这一组。</p>'''
rows=[head]
ver={'STOP_PROSE':'两句话未过预设标准','STOP_INSTRUMENT':'读数不完整，按预设停止','REVIEW_ONLY':'已过合成对照，只够评审下一步'}[s['decision']]
rows.append('<div class="info">'+ver+'。两句话中，新读法换好 '+str(v['vs_native']['sources']['gain'])+' 组，换坏 '+str(v['vs_native']['sources']['loss'])+' 组。短答与两句话是同一批题。</div>')
rows.append('<table><tr><th>两次都选对</th><th>原读法<br>短答</th><th>新读法<br>短答</th><th>原读法<br>两句</th><th>新读法<br>两句</th></tr>')
for k,desc in [('all','全部'),('math','计算'),('rule','规则'),('front','结论在前'),('back','结论在后')]:
 r=t[k];n=r['prose']['native']['sources']
 rows.append('<tr><td>'+desc+'</td>'+''.join(f'<td>{r[f][m]["both"]}/{n}</td>'for f in ('short','prose')for m in ('native','similarity'))+'</tr>')
rows.append('''</table><p>原读法看“通过”和“不通过”两问的首选倾向。新读法去掉这些标签，把其余首词的分数与另外一批有标准答案的题比较。两种方法共用同一次模型计算。</p>
<small>每个选择后是甲减乙的分差。正数偏向甲，负数偏向乙。不同方法的数值量纲不同，仅比较正负。无效或相同不记对。</small>
<h2>展开看原题和每次选择</h2>
<nav><select id="classify" aria-label="两句答卷两种方法比较"><option value="">两句话 · 全部</option><option value="gain">仅新读法全对</option><option value="loss">仅原读法全对</option><option value="kept">两种都全对</option><option value="neither">两种都未全对</option></select>
<select id="extended" aria-label="新读法加解释前后"><option value="">新读法 · 长短不限</option><option value="gain">仅两句全对</option><option value="loss">仅短答全对</option><option value="kept">长短都全对</option><option value="neither">长短都未全对</option></select>
<select id="domain" aria-label="领域"><option value="">全部题型</option><option value="math">算术</option><option value="rule">规则</option></select><small id="score"></small></nav>''')
word={'sum':'两批求和','left':'库存扣减','bin':'按界限分类','box':'按编号查找'}
label={'gain':'仅新读法全对','loss':'仅原读法全对','kept':'两种都全对','neither':'两种都未全对'}
def tag(u,v):return ['neither','gain','loss','kept'][2*int(u['solved'])+int(v['solved'])]
cnt=collections.Counter();changes=collections.Counter();correct=collections.Counter()
for key,r in sorted(data.items(),key=lambda e:(e[1]['prose']['native']['solved']==e[1]['prose']['similarity']['solved'],e[0])):
 q=packet[key];c=tag(r['prose']['native'],r['prose']['similarity']);e=tag(r['short']['similarity'],r['prose']['similarity'])
 cnt[c]+=1;changes[e]+=1
 assert q['short']==q['answers']and len(set(q['answers']))==2 and q['kind']==r['kind']
 rows.append(f'<details data-c="{c}" data-d="{q["domain"]}" data-e="{e}"><summary><small>{h(key)}　{word[q["kind"]]}</small><b class="{c}">{label[c]}</b><span>甲 {h(q["short"][0])}　乙 {h(q["short"][1])}</span></summary>')
 for j,x in enumerate(q['prose']):
  lab=q['short'][j];assert lab in x
  rows.append('<div class="quote"><b>两句版 · '+('甲','乙')[j]+'　</b>'+h(x)+'</div>')
 rows.append('<div class="grid">')
 for i,title in enumerate(q['questions']):
  rows.append('<article><mark>第'+str(i+1)+'版　正确值 '+h(q['answers'][i])+'</mark><p>'+h(title)+'</p><table><tr><th>读法</th><th>短答</th><th>两句</th></tr>')
  for method,caption in [('native','原读法'),('similarity','新读法')]:
   rows.append('<tr><td>'+caption+'</td>')
   for f in ['short','prose']:
    sel=r[f][method];d=sel['d'][i];ok=sel['ok'][i]
    idx=int(d<0) if d!=0 and ok else -1;good=idx==i
    assert good==sel['each'][i]
    correct[f,method]+=good
    txt=h(q['answers'][idx]) if idx>=0 else ('平分' if ok else '无效')
    rows.append(f'<td class="{"ok" if good else "bad"}"><b>{txt}　{"✓" if good else "×"}</b><br>{d:+.4g}</td>')
   rows.append('</tr>')
  rows.append('</table></article>')
 rows.append('</div></details>')
for k in label:
 assert cnt[k]==v['vs_native']['sources'][k]and changes[k]==t['all']['when_extended']['similarity']['sources'][k]
for (f,m),n in correct.items():assert n==t['all'][f][m]['hits']
rows.append('''<footer>这些是程序设计的简单题，不能直接代表真实长答或训练后的质量。<br><a href="REPORT.md">报告</a>　<a href="summary.json">全部统计</a>　<a href="checks/independent.json">独立核验</a></footer></main>
<script>
const el=id=>document.getElementById(id);
function refresh(){
 let total=0;
 for(let line of document.querySelectorAll("details")){
  line.hidden=[["classify","c"],["extended","e"],["domain","d"]].some(([id,k])=>el(id).value && el(id).value!==line.dataset[k]);
  if(!line.hidden)total++;
 }
 el("score").textContent="显示 "+total+" / 64 组";
}
for(let item of document.querySelectorAll('select'))item.onchange=refresh;
refresh();
</script></body></html>''')
doc='\n'.join(rows)+'\n'
assert doc.count('<details ')==64 and doc.count('<article>')==128 and 'https:'not in doc and 'http:'not in doc
p=R/'index.html'
if p.exists():assert p.read_text()==doc
else:
 assert not (R/'SHA256SUMS').exists()
 with p.open('x')as fp:fp.write(doc)
print('page ready',sha(p))
