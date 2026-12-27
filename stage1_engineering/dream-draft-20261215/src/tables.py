import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
s=read(R/'summary.json');d=read(R/'checks/detail.json');g=s['cohorts'];r=g['all'];h=read(R/'checks/recomputed.json')
assert h['summary']==hfile(R/'summary.json')
def fmtseq(seq):return ' | '.join(map(str,seq))
def row(*v):return '| '+fmtseq(v)+' |'
def header(*v):return [row(*v),row('---',*['---:']*(len(v)-1))]
lines=['## 同题结果','','A 从头作答，B 读自己的旧稿，C 读上一步 M1 的旧稿。分母是题数。以下各子集有交叠。','']
lines+=header('两份原稿的情况','题数','A 合格','B 合格','C 合格','三组都没过')
for k,label in [('all','全部'),('NN','两稿都不合格'),('hard19','其中原全部合规答卷都失败'),('all14','其中原 14 份全可用且全失败'),('YY','两稿都合格'),('YN','只有 M1 稿合格'),('NY','只有自身稿合格'),('same_prior','两稿评价相同')]:
 z=g[k]
 lines.append(row(label,z['n'],*[z['counts'][a] for a in 'ABC'],z['transitions'].get('---',0)))
lines+=['','## 逐题得失','','前一组通过而后一组未通过计作改好，反向计作改差。区间按题对配对差的经验分布精确重抽计算。p 值采用双侧精确 McNemar。','']
lines+=header('样本及对照','改好','改差','净增','差值与 95% 区间（百分点）','p 值')
for k,label in [('all','全部'),('NN','两稿都差'),('hard19','原来找不到合格答卷'),('YY','两稿都好')]:
 for pair in ('CA','CB','BA'):
  z=g[k]['comparisons'][pair]
  lines.append(row(label+' '+pair[0]+'−'+pair[1],z['gain'],z['loss'],z['net'],'%+.1f [%+.1f, %+.1f]'%(z['pp'],*z['bootstrap95_pp']),'%.4f'%z['exact_p']))
lines+=['','## 审阅、可用性和开销','','正文质量和长度合规分别核对。双肯定列包括过长或未自然结束的回答；只有同时满足长度与结束要求才进入合格列。','']
lines+=header('条件','双肯定','双否定','分歧或未定','超长','触顶','合格','原样照搬所给旧稿','平均字符','输入词元','输出词元')
for a in 'ABC':
 z=r['arm'][a];v=d['all']['review'][a]
 lines.append(row(a,v['both_Y'],v['both_N'],v['n']-v['both_Y']-v['both_N'],z['over'],z['truncated'],r['counts'][a],z['copy_selected'] if a!='A' else '无稿',round(z['chars_mean']),z['total_input'],z['total_output']))
lines+=['','下表各列以题数表示净增。两组匿名审读分别计算。两边都合规仅限这两组同时符合长度和自然结束限制的题。不计逐字复用时，重复任一旧稿都按零计。','']
lines+=header('对照','双审主结果','第一组审者','第二组审者','双侧都合规','取消长度限制作诊断','不计逐字复用','只计双方明确的反转')
for k in ('CA','CB','BA'):
 z=r['comparisons'][k];w=z['sensitivity_net'];v=d['all']['pairs'][k]
 lines.append(row(k[0]+'−'+k[1],z['net'],w['panel1'],w['panel2'],v['on_both_eligible_net'],w['no_cap'],w['no_exact_copy'],v['gain_against_NN']-v['loss_to_NN']))
lines+=['','### 复核文件','','- [运行协议](protocol.json)及[事前判据](../../analysis/dream-draft-20261215/DECISION.md)。[逐题结论](rows.json)使用开发集行号，历史标签顺序为 M1、Mf1。','- [逐词元与模型核验](checks/replay.json)、[审者交付核验](checks/seals.json)、[独立复算](checks/recomputed.json)、[逐题得失与描述检查](checks/detail.json)。','- [完整统计](summary.json)、[设备账本](resource-ledger.json)和[只读复核说明](REPLAY.md)。原始文本与私有映射限项目内部。']
out='\n'.join(lines)+'\n';f=R/'checks/tables.md'
if f.exists():assert f.read_text()==out
else:f.write_text(out)
