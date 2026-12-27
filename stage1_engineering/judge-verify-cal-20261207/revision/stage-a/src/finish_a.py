"""Publish the audited A outcome and terminal materials when the frozen route stops."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *

def md(path,text):
    if path.exists():assert path.read_text()==text or path.read_text().startswith(text.rstrip()+'\n\n## 固定分母与行格式核查')
    else:path.write_text(text)
def main():
    r=read(P/'decision.json');ver=read(P/'verification.json');audit=read(P/'independent-metrics.json');freeze=read(REV/'freeze.json')
    assert audit['status']=='PASS' and audit['original_decision']==sha(P/'decision.json') and r['protocol']==package_pin()
    book=read(P/'resource-ledger.json');extra_book=read(P/'anchors/resource-ledger.json')
    book['base_seconds']=book['total_seconds'];book['anchor_seconds']=extra_book['total_seconds'];book['total_seconds']+=extra_book['total_seconds'];book['leases']+=extra_book['leases']
    secs=book['total_seconds']; amendment=read(REV/'amendment/freeze.json')
    anchor_bytes=sum(f.stat().st_size for f in (P/'anchors/raw').glob('*/logits.safetensors'))
    anchor_max=max(read(f)['peak_reserved'] for f in (P/'anchors/raw').glob('*/receipt.json'))
    leases=book['leases'];ids=sorted({x['uuid'] for x in leases})
    assert all(x['utc_end'] and x['exit'] is not None for x in leases)
    costs=dict(**book,card_hours=secs/3600,distinct_cards=len(ids),first_lease=min(x['utc_start'] for x in leases),last_release=max(x['utc_end'] for x in leases),peak_reserved_bytes=max(ver['peak_reserved_bytes'],anchor_max),raw_logit_bytes=ver['bytes']+anchor_bytes,resource_scope='exclusive worker leases incl load, saves and release; CPU asset checks and reanalysis excluded')
    write(REV/'resource-ledger.json',costs)
    c=r['closed'];m=c['metrics'];s=c['source'];vv=c['view'];pub=r['public'];o=r['open_witness'];pool=r['pool'];g=r['gates']
    outcome='STOP_A' if not all(g.values()) else 'START_B'
    assert outcome==r['route']
    word=lambda passed:'通过' if passed else '未过'
    def pct(x):return f'{100*x:+.2f}'
    lines=['# 阶段 A　先推导、再读候选、最后比较','',f'**{outcome}**。三个面板 1,454 个方向与独立补跑的 8 个机械锚方向均已完成，并核验了逐词元回执。'+('阶段 B 的独立采样与盲核未启动。' if outcome=='STOP_A' else '全部 A 门已过，按协议接续 B。'),'','| 冻结判据 | 观察 | 门槛 | 判定 |','|---|---:|---:|---|']
    e=r['extra']
    checks=[('Claim 含必要序号与所选值',f"{m['claim']}/768",'≥692',g['claim']),('假候选 Claim 一致',f"{e['false_claim']}/384",'≥327',g['false_claim']),('前置双值假候选 Claim 一致',f"{e['front_false']}/96",'≥72',g['front_false_claim']),('三步全部通过程序核查',f"{m['all3']}/768",'≥538',g['three_steps']),('闭式源两变体均排对',f"{s['correct']}/192",'≥92',g['rank']),('机械锚排对',f"{e['mechanical']}/4",'4/4',g['mechanical']),('OPEN 见证出现命名字段',f"{o['any']}/64",'≤3',g['OPEN']),('公开同题不同路',f"{e['split']}/287",'≤15',g['mixed_route']),('公开总体排对',f"{e['public']}/287",'≥191',e['public']>=191),('公开相对旧指令的单侧下界',pct(pub['all']['paired']['lower_one_sided'])+' pp','>−5 pp',pub['all']['paired']['lower_one_sided']>-.05),('公开长胜排对',f"{e['long']}/172",'≥131',e['long']>=131),('长胜相对旧指令的单侧下界',pct(pub['long']['paired']['lower_one_sided'])+' pp','>−7 pp',pub['long']['paired']['lower_one_sided']>-.07),('公开短胜排对',f"{e['short']}/115",'≥57',g['short']),('自产池有合法对',f"{pool['u3']['legal']}/16",'≥7',g['pool']),('三个面板的读数健康','见下表','全过',g['instruments'])]
    for k,x,t,ok in checks:lines.append(f'| {k} | {x} | {t} | {word(ok)} |')
    lines+=['',f"主控补充文件落款北京时间 18:05，文件载明主控在 166/1454 时尚未阅分。本地于北京时间 18:07:58 完成补充冻结，随后才允许评分。指令与三个已在运行面板的输入保持原冻结哈希。4 道机械锚单独运行。适用协议 SHA-256 为 \x60{amendment['protocol']}\x60。[补充决定接收与进度回执](amendment/before-readout.json) · [修订冻结](amendment/freeze.json) · [CPU 夹具](amendment/preflight.json) · [机械锚逐题结果](stage-a/anchors/results.json)"]
    lines+=['','## 闭式排序与字段','','单位为闭式源的双变体合取，每源 4 个生成方向。缺分与平分均在完整分母内计错。', '',f"旧指令 {s['prior']}/192，新指令 {s['correct']}/192。改对 {s['gain']}、改错 {s['loss']}、均对 {s['both']}、均错 {s['neither']}。双侧精确 McNemar p={s['mcnemar_two']:.5g}，配对差的双侧 95% 区间 [{pct(s['ci95'][0])}, {pct(s['ci95'][1])}] 个百分点。384 个单视图由 {vv['prior']} 变为 {vv['correct']}，改对 {vv['gain']}、改错 {vv['loss']}。", '',f"768 个方向中，Claim 语法可读 {m['claim_syntax']}，解析值正确 {m['claim_value']}；Check 含可解析终值 {m['check_format']}，终值正确 {m['expected']}，推导符合冻结验证器 {m['work']}。终值正确而推导未获程序核验 {m['expected_but_unsupported']}。Match 与真值一致 {m['match']}，与文本自身给出的值一致 {m['consistent']}。三行顺序与格式满足 {m['ordered']}。在排对的单视图中，仍有 {m['claim_incorrect_in_ranked_view']} 个方向未通过 Claim 核验。", '', '未通过推导核验包括实际算错、证据不足和冻结语法未识别。汇总无法断定每条未识别表达式的数学正误。','', '| 家族或文体 | 方向 | Claim 对 | 三步全对 | 单视图排对 | 两变体排对 |','|---|---:|---:|---:|---:|---:|']
    for dim in ['family','style']:
        for n,z in c['slices'][dim].items():lines.append(f"| {n} | {z['n']} | {z['claim']} | {z['all3']} | {z['view_correct']}/{z['views']} | {z['source_correct']}/{z['sources']} |")
    lines+=['','## 公开人票与自产池','','| 公开切片 | 旧→新排对 | 改对/改错 | 单侧 95% 下界（百分点） |','|---|---:|---:|---:|']
    for name in ('all','long','short','near','open','closed','mixed'):
        x=pub[name]['paired'];lines.append(f"| {name}（{x['n']}） | {x['prior']}→{x['correct']} | {x['gain']}/{x['loss']} | {pct(x['lower_one_sided'])} |")
    lines+=['',f"长胜沿用冻结的 172 对口径，近等长切片与长短切片有重叠。32 道 OPEN 见证中，两个候选的命名字段出现与否不一致 {o['split']} 题。公开两组主比较均按数值题号排序，同题重抽 10,000 次，种子 20261208。", '', '| 自产池读出 | 合法对 | 合法且跨度 ≥0.10 | 合法且跨度 ≥0.30 | 最高分集合含超长候选 |','|---|---:|---:|---:|---:|']
    for n in ('u3','u1'):
        b=pool[n];lines.append(f"| {n} | {b['legal']}/16 | {b['span010']}/16 | {b['span030']}/16 | {b['max_overcap']}/16 |")
    lines+=['','自产池没有直接人票。','', '## 仪器与执行证据','','| 面板 | 首 Score 有效 | 触顶 | Z 最小/均值 | 生成词元数 |','|---|---:|---:|---:|---:|']
    for n,b in r['health'].items():
        lines.append(f"| {n} | {b['valid']}/{b['n']} | {b['caps']} | {b['Z']['min']:.5f} / {b['Z']['mean']:.5f} | {b['generated']} |")
    lines+=['',f"自产池每组最少 {pool['u3']['min_valid']}/7 个可读方向。有效方向门依次为 730、551、107，池逐组至少 6/7；三个面板分别要求 Z 最小 ≥0.5、均值 ≥0.9。原生 Z 在温度 1 计算，连续效用以温度 3 为主。全词表 {ver['tokens']:,} 行，经 CPU 重算 greedy 词元、Score 坐标与效用。第二个 CPU 实现重新读取各 Score 的原始 logits 并重计配对和全部门。", '', f"原 Qwen2.5-14B-Instruct，greedy、无适配器。{len(ids)} 个 A800 UUID 合计 {secs/3600:.4f} 卡时，峰值单卡 reserved {costs['peak_reserved_bytes']/2**30:.2f} GiB。原始 logits {costs['raw_logit_bytes']/2**30:.2f} GiB。新增拟合 0 次，外部 API 0 次。", '', f"原生成协议 SHA-256 为 \x60{freeze['protocol']}\x60；指令 SHA-256 为 \x60{freeze['instruction_sha']}\x60。", '', '逐源与逐方向见 [per-source.json](stage-a/per-source.json)、[per-view.json](stage-a/per-view.json) 和 [readouts.json](stage-a/readouts.json)。公开逐题、各维度切片、双温度池及仪器阈值见 [per-question.json](stage-a/per-question.json) 和 [decision.json](stage-a/decision.json)。[原始回执与 logits](stage-a/raw/) · [全量哈希](stage-a/raw-hashes.json) · [独立复核](stage-a/independent-metrics.json) · [资源账](resource-ledger.json)','']
    text='\n'.join(lines);md(REV/'REPORT-A.md',text)
    progress=dict(stage=outcome,phase='A_verified',utc=utc(),directions=1462,original_directions=1454,anchor_directions=8,protocol=amendment['protocol'],original_protocol=package_pin(),stage_A_gates=g,all_measurements='stage-a/decision.json',resource_ledger='resource-ledger.json',readings=dict(claim=m['claim'],three_steps=m['all3'],closed=s['correct'],open_field_directions=o['any'],legal=pool['u3']['legal'],public_lower_one_sided=pub['all']['paired']['lower_one_sided'],long_lower_one_sided=pub['long']['paired']['lower_one_sided'],health=r['health'],**e),card_hours=costs['card_hours'],remaining_seconds=0 if outcome=='STOP_A' else None,failed_gates=[k for k,val in g.items() if not val],next='terminal' if outcome=='STOP_A' else 'independent B sampling',fit_count=0,api=0)
    write(REV/'progress.json',progress)
    if outcome=='STOP_A':
        result=dict(**r,stage_B=dict(status='NOT_STARTED',draws=0,reviewers=0,scope='conditional A gate'),resources=costs,verification=ver,independent=audit,instruction_sha=freeze['instruction_sha'])
        result.update(parent_generation_protocol=r['protocol'],protocol=amendment['protocol']);write(REV/'summary.json',result);md(REV/'REPORT.md',text)
if __name__=='__main__':main()
