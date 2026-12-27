from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
stat=read(R/'summary.json');assert read(R/'checks/recomputed.json')['summary']==hfile(R/'summary.json')
def row(*ls):return '| '+' | '.join(map(str,ls))+' |'
def header(*ls):return [row(*ls),row('---',*['---:']*(len(ls)-1))]
def ci(s):return '%+.1f [%+.1f, %+.1f]'%(s['pp'],*s['bootstrap95_pp']) if s['n'] else '无'
lines=['## 两个口径逐题比较','','Q 只看原题提检查项，H 额外读 M1 的同题稿。两组第二步均只给题目和检查项，模板相同，均由临时模型 Mf1 从头回答。改好与改差均按 H 对 Q 计算。区间为题级精确经验自举 95% 区间，p 值为双侧精确 McNemar。','']
lines+=header('口径与指标','题数','Q','H','改好','改差','差值 [区间]，百分点','p 值')
for k,label in [('original','原方案'),('supplement','补充')]:
 d=stat[k]['groups']
 for group,title,test in [('all','最终合格',False),('bad','旧稿差时最终合格',False),('good','旧稿好时最终合格',False),('bad','实际传入且命中旧错',True),('hard','旧库全否时最终合格',False)]:
  z=d[group];m=z['hit_diff' if test else 'diff'];j='hits' if test else 'qualified'
  lines.append(row(label+' · '+title,z['n'],z['Q'][j],z['H'][j],m['gain'],m['loss'],ci(m),'%.4f'%m['exact_p'] if m['n'] else '无'))
lines+=['','## 补充口径的分解','','两位都认可才计入。检查项即使正确，最后的回答仍需满足全部要求。一次未通过可能与其他缺陷有关，不能自动判为没有落实检查项。','']
lines+=header('分组','题数','历史直接答','历史整稿改写','Q 合格','H 合格','Q 或 H 合格','旧库未确认且这次通过')
d=stat['supplement']['groups']
for k,title in [('all','全部'),('bad','M1 稿不合格'),('good','M1 稿合格'),('both_bad','两份旧稿都不合格'),('hard','原合规备选全被否定'),('all14','其中原 14 份皆合规'),('unconfirmed','旧库未决')]:
 z=d[k];lines.append(row(title,z['n'],z['A'],z['C'],z['Q']['qualified'],z['H']['qualified'],z['union'],z['new_to_archive']))
lines+=['','各子集相互交叠。历史两列使用旧审阅结果，调用次数、提示和审者均不同，只用于描述。','']
lines+=header('M1 稿不合格层','具体可用','至少一票认为有错误前提','双票命中','命中且答好','命中但未答好','未双命中但答好')
for a in 'QH':
 z=d['bad'][a];lines.append(row(a,*[z[k] for k in ('useful_visible','wrong_flag','hits','hit_pass','hit_failed','nohit_pass')]))
lines+=['','## 核验定位','','- [原方案](../../analysis/dream-check-20261215/DECISION.md)、[触顶补充](../../analysis/dream-check-20261215/CAP_SUPPLEMENT.md)、[冻结时间](freeze.json)和[补充冻结时间](cap/freeze.json)。','- [检查项盲审口径](audit/RUBRIC.md)、[独立回答盲审口径](review/RUBRIC.md)、[逐题结论](rows.json)、[汇总](summary.json)和[描述性分解](checks/secondary.json)。','- [检查项前向复核](checks/notes-tokens.json)、[原回答复核](checks/answers-tokens.json)、[补充复核](cap/checks/answers-tokens.json)、[独立统计核验](checks/recomputed.json)、[设备账本](checks/combined-ledger.json)和[复算方法](REPLAY.md)。']
f=R/'checks/tables.md';t='\n'.join(lines)+'\n'
if f.exists():assert f.read_text()==t
else:f.write_text(t)
