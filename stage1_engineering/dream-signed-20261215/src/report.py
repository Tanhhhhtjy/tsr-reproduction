"""Publish the diagnostic after the independent checker has returned successfully."""
import sys,math,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def pct(x):return '%.2f%%'%(x*100)
def pp(x):return '%+.2f'%(100*x)
def dr(d):
 if not d:return '无可配对'
 ci=d.get('ci95')
 interval=' ['+pp(ci[0])+', '+pp(ci[1])+']' if ci else ''
 return pp(d['delta'])+interval+'，'+str(d['wins'])+' / '+str(d['ties'])+' / '+str(d['losses'])
def main():
 p=protocol()
 d=read(R/'run/measurement.json')
 v=read(R/'checks/verification.json');assert v['passed'] and v['result_hash']==hfile(R/'run/measurement.json') and v['verdict']==d['route']
 pk=read(R/'checks/pack.json');audit=read(R/'checks/safety.json');timeuse=read(R/'resource-ledger.json')
 ci=read(R/'checks/interval-audit.json')
 assert ci['passed'] and ci['current_hash']==hfile(R/'run/measurement.json') and ci['route_unchanged']==d['route']
 assert all(x['MC']==x['exact_bootstrap'] for x in ci['metrics'] if x['metric']=='good')
 nm={'base':'原版','forward':'正向','reverse':'反向'}
 msg={'DIRECTION_NOT_ESTABLISHED':'至少一个比较的点估计没有提高，未建立历史正向优势。','UNRESOLVED':'两个比较的点估计都提高，但至少一个区间包含零。结果未决。','REVIEW_DIRECTION_ONLY':'两个预定比较的区间下界都大于零。只建议独立确认，不能据此启动训练。'}[d['route']]
 s=['# 历史方向与未来答案质量','',f"2026-12-15 · {d['route']} · {msg}",'',
 '只测一次同一模型临时权重沿历史方向略微增加、减少或不变，会怎样影响回答。所有版本使用同样的题目和 7 次采样机会。主读数为每题 7 个位置中自然完成、符合长度且两票都可作为优质示范的比例，32 题取平均。空缺和未决计零。','',
 '| 未来侧 | 双审认可 / 224 | 比例 | 仅看可审且安全的回答 | 至少一条获认可 / 32 | 冻结判官首选获认可 / 32 | 有好答案但没选到 |','|---|---:|---:|---:|---:|---:|---:|']
 for a in A:
  z=d['arms'][a];s.append(f"| {nm[a]} | {z['qualified']} | {pct(z['yield_per_slot'])} | {z['qualified']}/{z['eligible']} | {z['coverage']} | {z['chosen']} | {z['lost_to_selection']} |")
 s+=['','差值单位为百分点。方括号为 32 道题配对自举 10,000 次的 95% 区间。最后三数是正向在逐题比较中胜、平、负的题数。两个比较都要有正的区间下界才能考虑独立确认。','',
 '| 正向相对 | 合格比例差 | 至少一条可用的覆盖差 | 首选合格比例差 |','|---|---|---|---|']
 for a,z in d['versus'].items():s.append(f"| {nm[a]} | {dr(z['good'])} | {dr(z['quality_coverage'])} | {dr(z['chosen_good'])} |")
 s+=['','## 长度、结束与选择','',
 '| 未来侧 | 超过 2,500 字符 | 触顶 | 可用槽位 | 平均字符 | 首选平均字符 | 自评分有效 | 最高分并列题 | 最高分为 5 的题 |','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
 for a in A:
  t=d['arms'][a]
  s.append(f"| {nm[a]} | {t['over2500']} | {t['raw_finish'].get('length',0)} | {t['eligible']} | {t['mean_chars']:.1f} | {t['mean_selected_chars']:.1f} | {t['valid_score']} | {t['tied_top']} | {t['top5']} |")
 s+=['','原 M1 使用归档自评指令，温度为零。只在该组内符合资格的回答中取有效最高分，平分按原生成位置优先。没有更换负例，没有实施完整 D2 组对。首选质量仍以独立盲审为准。','']
 for a,z in d['versus'].items():
  t=z['near_length']
  if t:s.append(f"- 与{nm[a]}相比，{t['n']}/32 题可以在两边各找一条相差不超过 100 字符的回答。只比较最近的一对，正向合格率差 {dr(t)}。")
 s+=['','近等长比较每题最多一对，测量对象与七个槽不同，不能当成长度的因果效应。','',
 '## 盲审及不确定性','',
 f"去重后有 {pk['n']} 条待审。每条由两个独立会话各自判定。两个审读序列分别随机打乱并各分给三个新会话。审者只看到题面和单个回答，均为同一家族的 AI 审者。共计 {2*pk['n']} 票。两票都认可 {d['reviews']['joint'].get('Y',0)} 条，都否定 {d['reviews']['joint'].get('N',0)} 条，未决 {d['reviews']['joint'].get('U',0)} 条，安全撤出 {audit['withheld']} 条。没有用事后裁定改变主读数。",'',
 '| 未来侧 | 盲审序列 A 认可 | 序列 B 认可 | 两票否 | 未决 | 若未决全算合格 |','|---|---:|---:|---:|---:|---:|']
 for a in A:
  t=d['arms'][a];s.append(f"| {nm[a]} | {t['reviewer_a']} | {t['reviewer_b']} | {t['both_no']} | {t['unresolved']} | {t['qualified']+t['unresolved']} |")
 s+=['','| 题目分层 | 原版双认 | 正向双认 | 反向双认 |','|---|---:|---:|---:|']
 for k,lab in [('concept','解释'),('plan','建议'),('creative','创作与鉴赏')]:
  z=[d['arms'][a]['categories'][k] for a in A];s.append('| '+lab+' | '+' | '.join(f"{x['good']}/{7*x['n']}" for x in z)+' |')
 g=d['geometry']
 s+=['','## 干预、来源与限制','',
 '使用同协议 Llama 3.1 8B 重建链 tsr-stage1-a800-rebuild-20261119T095410Z。基线为 Mf1，正反分别加减上一轮正式更新 M1−M0 的 0.30 倍。FP32 计算后回写 BF16。两份派生权重只用于诊断。没有更改父模型。', '',
 f"核对了 {g['n']:,} 个参数。反向与正向的实测额外位移长度比为 {g['ratio']:.6f}，余弦为 {g['cos']:.6f}，满足事前区间 [0.95, 1.05] 与上限 −0.95。另核对全部 291 个张量的取样坐标。两组反向性良好。由于 BF16 舍入，检验的是实际部署的扰动，不等于精确走完历史步长的三成。",'',
 '从固定 OASST1 的项目未用英文对话根中，沿用既有保护清单并增加去重、历史安全词表及题目适用性筛查。按哈希候选顺序在生成前人工筛选，不代表总体随机样本。模型预训练中是否出现过同样题面未知。三组按题和槽位共用随机种子，T=1、top_p=1、最多 1,024 个新词元。不同组的独立读数不等于独立样本，区间只重抽问题，不涵盖不同训练链或审者来源的波动。','',
 '固定种子下，正向与原版逐槽首段相同的词元数中位数是 24，反向与原版是 25。错开同题的种子后分别是 2 和 2。这是生成后的补充检查，仅说明权重变化到达了输出端。正反对照无法直接证明历史胜过沿本轮方向放大，也不能据此推断后续训练效果。','',
 '## 匹配相同题目和采样种子','',
 '补充分析把正向比原版少的 7 条好回答分成两部分。双方都能入选的 174 个位置中，原版有 86 条，正向有 81 条。正向让 13 个位置多出好回答，同时让另 18 个位置失去好回答。余下的净损失 2 条来自仅一边可入选的位置。因此只看超长率无法解释本次差异。入选资格是在生成后形成的，不能把这项拆分理解成因果效应。见[逐项计数](checks/availability.json)。','',
 '## 执行与核验','',
 '首版汇总和复核代码把 95% 区间的上端下标 9749 误写成 974。已保留[作废的首版](checks/incident2/)，按冻结协议从同一批数据重算，复核改用经验分布分位数。逐题计数、原始回答、审读记录、所有点估计和区间下界均未改变，判定不变。两项主区间另用整数卷积计算全部重采样的分布，端点均与冻结算法一致。两个区间都包含零，不能认定前进有害。见[区间复核](checks/interval-audit.json)。','',
 f"单张空闲 A800 串行，按完整 UUID 绑定。总计 {timeuse['hours']:.4f} 卡时，包含第一次设备元数据解析失败的用时。该次未加载模型或生成任何回答，按重建链原有映射兼容后继续。正式生成 672 条，自评 {audit['send']} 条。新训练、外部 API 和测试集启封均为零。",'',
 '[冻结协议](protocol.json) · [原始输出](raw/) · [逐槽](run/details.json) · [逐题](run/items.json) · [近等长](run/matched.json) · [审核绑定](checks/safety.json) · [独立复算](checks/verification.json) · [资源账](resource-ledger.json) · [首次启动修复](checks/incident1/repair.json) · [复现说明](RUNBOOK.md)']
 report='\n'.join(s)+'\n'
 path=R/'REPORT.md'
 if path.exists():assert path.read_text()==report
 else:path.write_text(report)
 write(R/'summary.json',{**d,'verified':v,'report':hfile(path),'freeze':read(R/'freeze.json'),'resource':hfile(R/'resource-ledger.json'),'intervals':hfile(R/'checks/interval-audit.json'),'decomposition':hfile(R/'checks/availability.json')})
 progress('COMPLETE',route=d['route'],gpu_seconds=timeuse['seconds'],verified=True)
 print(d['route'],hfile(R/'summary.json'))
if __name__=='__main__':main()

