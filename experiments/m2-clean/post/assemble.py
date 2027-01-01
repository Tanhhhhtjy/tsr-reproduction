"""CPU-only assembly after the full two-judge seal."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from tables import *
def inputs():
 guard(True);protocol()
 assert read(R/'inference-seal.json')['ledger']==file(D/'resource-ledger.json')
 assert read(V/'handoff.json')['final_return']
 g=read(V/'integer-gates.json');op=read(V/'open-stats.json');tr=read(V/'transitions.json')
 judge=read(V/'judge.json');bench=read(V/'benchmark-stats.json');aux=read(V/'paired-detail.json')
 groups=into_groups()
 for name,k in groups.items():
  if name in CONTROL:
   d=read(K/'reuse.json')['checks'][name]
   assert [d['over'],d['ifeval'],d['parsed'],d['correct']]==[k['lengths']['open']['n_over'],k['ifeval'],k['parsed'],k['correct']]
  if name in tr['models']:
   m=tr['models'][name]
   assert m['state'].get('Y',0)==k['correct'] and m['state'].get('U',0)==k['unknown']and m['state'].get('W',0)==k['wrong']
  assert k['parsed']+k['unknown']==600*k['nseeds']
  assert k['parsed']==k['correct']+k['wrong']
 for j in JUDGES:
  now0=op['judges'][j]['A2-vs-M1']
  prior=read(checked_old('verification/open-stats.json'))['judges'][j]['A2-vs-A0']
  for seed in SEEDS:
   second.same(now0[seed]['counts'],prior[seed]['counts'])
   for slot in now0[seed]['scores']:
    for fn in ('ci95','point'):second.same(now0[seed]['scores'][slot][fn],prior[seed]['scores'][slot][fn])
 return (g,groups,op,judge,tr,aux,bench)
def collect(g,groups,op,judge,tr,aux,bench):
 receipt=read(V/'resources.json');diagnostic=read(V/'cap-effect.json')
 plans=readplan()
 training=read(V/'training.json')
 comp=read(K/'composition.json')
 assert comp['training_freeze']==LOCK and comp['unchanged']
 d=g['verdict'];rows_ref=read(K/'reuse.json')
 measured=dict(project=D.name,state='COMPLETE',verdict=d['route'],gate_decision=d,signed_margin=g['margins'],contract=file(R/'inference-seal.json'),protocol=PROT,freeze=LOCK,
  stage0=file(V/'stage0.json'),binding=software(),selected=read(K/'selection-verify.json'),composition_descriptive_only=comp,
  student=read(K/'assets.json')['run'],step=read(K/'assets.json')['step'],training=training,old_control_files=file(K/'reuse.json'),
  old_judgments=rows_ref['judges'],outcomes=groups,cap_effect=diagnostic,adjudication=dict(physical_per_judge=plans['n'],logical_per_judge=plans['calls'],n_pairs=1836,identical=plans['counts'].get('identical',0),readout=judge),
  open=op,assessment=bench,paired=aux,missing_sensitivity=g['cap_missing_sensitivity'],GSM8K_transitions=tr['transitions'],GSM8K_profiles=tr['models'],
  accounting=receipt,api_calls=0,manual_review=False,new_round_started=False,extra_runs=False,
  scope='Development only. Unit = prompt. Reused controls. Two seeds of one training arm. No alternate decision or human regrading.',
  verified=hashes([V/(name+'.json')for name in ['stage0','handoff','training','decoded','judge','open-stats','benchmark-stats','benchmarks-second','transitions','integer-gates','resources','gsm-readability','cap-effect','paired-detail']]))
 return measured
def report(x):
 g=x['gate_decision'];route=x['verdict'];m=x['outcomes'];tr=x['GSM8K_transitions'];o=x['open'];d=x['paired'];env=x['accounting'];a=x['adjudication']
 fail=[LABELS[k] for k in LABELS if not g['passed'][k]]
 verdict='三道开发门全部达到，只建议评审下一轮准备工作。' if not fail else '三道开发门有 '+str(sum(g['gates']))+' 道通过。未达标的指标为'+'、'.join(fail)+'。按约定停在这一轮。'
 lines=['# M2-Clean 单臂双种子受控验证','**'+route+'**。'+verdict+' 未启动 M3。',gates_table(dict(verdict=g,margins=x['signed_margin'])),
 '三道门分别核对两位裁判的限长结果、超长答卷数、指令遵循与数学终值。所有门取交集。表中正余量表示超过门槛的计数。A2 是已封存的同代同池控长对照。裁判的分母是 918 次比较各计两分，胜得 2 分，平得 1 分，负得 0 分。其余指标按双种子合计。',
 '## 在相同题号上看改变量',task_table(m,True)]
 delta=d['differences']['C5-vs-A2']
 lines.append('相对 A2，C5 开放答卷的平均字符数变化为 '+summaryci(delta['open_chars'],'c')+'，超长率变化为 '+summaryci(delta['open_over'],'d')+' 个百分点。IFEval 的整题通过率变化为 '+summaryci(delta['ifeval'],'d')+' 个百分点。数学终值可提取率和匹配率分别变化 '+summaryci(delta['gsm_read'],'d')+'、'+summaryci(delta['gsm_correct'],'d')+' 个百分点。')
 lines+=['下表 C5 即 M2-Clean。方括号为双侧 95% 区间，括号内单个数为单侧 95% 下界。按题号配对抽样 10,000 次，两种子使用同一组重抽题号。裁判各自计算，不合并票数。',open_table(o,True)]
 lines.append('原始胜率给平局半分。限长胜率要求答卷非空、自然结束且不超过 2,500 字符。仅一方合规时判其胜，双方违规时记平。控长残差为对字符差做无截距回归后的得分差均值，单位为评分分差。合并时先逐种子拟合再取均值。回归不消除未观测混杂。')
 notes=[]
 for j in JUDGES:
  t=o['judges'][j]['C5-vs-A2']['mean']
  q=x['cap_effect'][j]['C5-vs-A2']
  t0=t['counts'];joint=q['both']
  change=d['common_M1_judge_difference'][j]['cap']
  notes.append([j,t0['raw']['wins'],t0['raw']['ties'],t0['raw']['losses'],q['only_left']['n'],q['only_right']['n'],q['neither']['n'],joint['n'],joint.get('raw_1',0),summaryci(change,'d')])
 lines.extend(['### 直接交手与同一对手的区别',
 table(['裁判','C5 原胜','原平','原负','仅 C5 合规','仅 A2 合规','都违规','都合规','其中 C5 胜','各自对 M1 的限长胜率差〔百分点〕'],notes),
 '前八个计数来自 C5 与同种子 A2 的直接交手。最后一列将每道题上两者各自对 M1 的限长得分相减。两者使用不同对手，只有 C5 对 M1 的绝对限长胜分计入开发门。完整分解见 [双序及长度明细](TABLES.md)。',
 '## 数学终值与末段',
 'Y 表示提取值匹配，W 表示已提取但不匹配，U 表示原提取器拒读。M1 在两个种子中配对复用，转移表按 1,200 次对齐计数，独立题目为 600 个。',compact_gsm(dict(transitions=tr))])
 q=tr['A2-to-C5'];v=q['recovered_to']
 lines.append(f"从 A2 到 C5 有 {q['became_readable']} 份恢复可读，其中 {v.get('Y',0)} 份读到正确数值，{v.get('W',0)} 份读到不同数值。另有 {q['became_unparsed']} 份从可读转为拒读。原分支、尾段类别与逐题转移见 [明细](TABLES.md) 和 [机器表](verification/transitions.json)。拒读项不补值，也不能据此推断数学推理必然有错。")
 head=['模型','窄口径结尾','置信度末段','尾部超过 95 字符触发拒读','缺少结论信号','不确定或连接词触发拒读']
 blocks=[]
 for mname in ['M1','A2','C5']:
  u=x['GSM8K_profiles'][mname];n=u['n']
  blocks.append([mname,pc(n-u['narrow'].get('none',0),n),pc(u['tail'].get('confidence',0),n),*[pc(u['branch'].get(k,0),n) for k in ['suffix_longer_than_95','missing_conclusion_cue','uncertainty_or_connector']]])
 lines.extend([table(head,blocks),'末段分类只记录表面特征。窄口径保留题面要求和风险提示豁免。置信度一列用既有诊断分类器，分支只记录提取器首次返回的原因。未编辑输出，未使用替代提取器改判。'])
 lines.extend(['## 控制条件和证据边界',
 '基座是本地同协议重建的 Llama-3.1-8B M1 第 144 步。以冻结的 M1 为参考，在七类线性层加 LoRA，秩 16、缩放参数 32、无 dropout。每个种子 338 对训练一次，43 步中前 42 步为 8 对，末批 2 对。学习率 1e−5，预热 5 步后按余弦退火，β 为 0.1，梯度裁剪上限 1。两次首批损失与 ln 2 最大绝对误差为 '+f"{x['training']['max_first_error']:.3g}"+'。全部终态、优化器、排程和单对损失已核对。见 [训练核验](verification/training.json)。',
 '选对进程只读同题 M1 七稿及实测对决，不接触外部质量标签。正例多字和少字各 169 对，平均字符差 −0.39，正例不新增未豁免的短末段类别。相对 A2 有 235 道同题，其中完全相同的有向稿对 129 对。冻结后的描述性外部票显示，仅正例通过从 92 减至 81，仅负例通过从 17 增至 25。题目、负例、长短配比和末段分布同时变化。此实验识别整套选对策略的结果，无法单独识别去尾段的因果贡献。见 [输入审计](STAGE0.md)。',
 'M1 和两个 A2 的 4,800 份旧答卷及对 M1 的 1,836 组双裁判判断均验证后复用。C5 仅生成 3,200 份，按两个种子、三个面板贪心生成。开放题和 GSM8K 上限 1,024 词元，IFEval 上限 2,048。只用未参与选稿的原 Qwen2.5-14B 和 PairCal 末步做双序盲评。两者共享基座。评委按 0–5 评分位温度 3 连续期望消偏。两种子区间反映题目重抽的不确定性，未覆盖额外训练种子的波动。开发题曾用于方案设计，结论只适用于本次开发验证。',
 '## 运行与核验',
 f"每位裁判新增 {a['n_pairs']} 组逻辑比较，含同文 {a['identical']} 组。各有 {a['logical_per_judge']} 个非同文顺序，按模型输入去重后各实际推理 {a['physical_per_judge']} 次。"+'，'.join(f"{j} 无效读出 {v['n']-v['valid']} 次"for j,v in a['readout']['judges'].items())+'。缺少一个顺序则原始计中性，限长按合规性处理。缺失敏感性见明细。',
 f"仅使用授权的 0、1 号 A800，共 {len(env['leases'])} 段，租约合计 {env['total_seconds']:.3f} 秒，按占用窗口为 {env['allocated_hours']:.4f} 卡时。按工作进程退出计 {env['card_hours']:.4f} 卡时。逐段交还核验见 [资源账](resource-ledger.json) 与 [双侧回执](verification/resources.json)。外部 API 费用 $0。未访问受保护终评集。",
 'CPU 准备期间修复了隔离进程的依赖读取、原子写入、统计模块导入和测试中逻辑方向与去重物理方向混用的问题。科学协议、选对和门槛没有随结果修改。',
 '[机器汇总](SUMMARY.json) · [统计表](TABLES.md) · [逐项整数复算](verification/integer-gates.json) · [复算说明](REPLAY.md) · [证据哈希](evidence-index.json)'])
 return '\n\n'.join(lines)+'\n'
def run():
 z=inputs();summary=collect(*z)
 put(D/'TABLES.md',body(*z).encode());dump(D/'SUMMARY.json',summary)
 put(D/'REPORT.md',report(summary).encode())
 print(summary['verdict'],summary['gate_decision']['values'],file(D/'SUMMARY.json'))
if __name__=='__main__':run()
