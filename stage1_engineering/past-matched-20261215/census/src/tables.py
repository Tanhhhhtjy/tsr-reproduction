from pathlib import Path
import json,hashlib
p=Path(__file__).resolve().parents[1]
get=lambda n:json.loads((p/n).read_bytes())
z=get('results.json');assert hashlib.sha256((p/'results.json').read_bytes()).hexdigest()==get('checks/recomputed.json')['source']
lines=['# 两轮合并计数','',f"原始 200 题，第一批撤出 {len(z['previous_risk'])} 题，补审又撤出 {len(z['extra_risk'])} 题。撤出按整题处理，不补题。",'']
for k,title in [('all','不另限总长'),('cap','正负例均不超过 2,500 字符')]:
 h=z[k];c=h['coverage'];a=h['rules'];v=a['nearest']
 lines+=[f'## {title}','',f"有候选 {c['n']}/200 题，去重后 {c['n_answers']} 条。下表每题最多选一条。略胜包含在正例胜内，要求两票均认为略好。反向是双审同意待选负例更好。其余包含意见相反、仅一方判平以及依据不足。",'','| 先于盲票可执行的选法 | 选到 | 略胜 | 正例胜 | 反向 | 双平 | 其余 | 略胜 / 200 |','|---|---:|---:|---:|---:|---:|---:|---:|']
 for m,name in [('older_only','只用旧代'),('current_only','只用当前代'),('nearest','合池最接近长度'),('positive_gap','仅原自评正分差，再取最近'),('one_point','仅原自评恰差 1 分，再取最近')]:
  t=a[m];assert t['positive']+t['reversed']+t['both_tie']+t['other']==t['n']
  lines.append('| '+name+' | '+' | '.join(str(t[q]) for q in ('n','primary','positive','reversed','both_tie','other'))+f" | {t['primary']/2:.1f}% |")
 lines+=['',f"如果事后按票找合适回答，旧代能找到 {c['old_slight']} 题，当前代能找到 {c['current_slight']} 题，两者同时有 {c['old_slight']+c['current_slight']-c['any_slight']} 题。合并有 {c['any_slight_in_prior']} 题在首轮就有合格配对，审完后有 {c['any_slight']} 题。其中 {c['any_slight_with_positive_gap']} 题能在已有自评正分差的回答里找到。上限只适用于这组固定回答和这两票，不是部署效果。",'',f"放宽到正例不论优势大小均可，有 {c['any_win']} 题至少一条被双审认为弱于正例。有 {c['any_reverse']} 题至少一条强于正例，二者交集为 {c['both_directions']} 题。没有一致优劣的有 {c['neither_direction']} 题。所有可选回答都被判强于原正例的有 {c['only_reverse']} 题。",'']
 lines+=['| 可选回答数 | 题数 | 有正例略胜的配对 | 存在反向配对 |','|---:|---:|---:|---:|']
 for num,d in sorted(h['n_options'].items(),key=lambda kv:int(kv[0])):
  lines.append(f"| {num} | {d['n']} | {d['any_slight']} | {d['any_reverse']} |")
 lines+=['']
lines+=['同一个题的多个回答不视作相互独立的题。原始分数与槽位数不一致或同文多分时不猜分，分差选法跳过该回答。补审按先应用绝对长度上限再在完整池中按长度选择，第一轮的固定选法另表报告。']
out=p/'TABLES.md';s='\n'.join(lines)+'\n'
if out.exists():assert out.read_text()==s
else:out.write_text(s)

