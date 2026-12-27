"""Attach independent CPU evidence to the driver's pre-comparison terminal receipt."""
from paths import *
import shutil
from collections import Counter
os.umask(0o077)
original=RUN/'automatic-stop';original.mkdir(exist_ok=True)
for name in ['summary.json','progress.json','REPORT.md']:
    if not (original/name).exists():shutil.copyfile(RUN/name,original/name)
auto=read(original/'summary.json');assert auto['route']=='INCOMPLETE' and auto['stage']=='authorize'
ver=read(RUN/'independent.json');assert ver['verified'] and ver['check_sha256']==sha(SRC/'verify_stop.py')
collision=read(RUN/'layout-stop.json');assert collision['protocol']==pin()==ver['protocol']
ledger=read(RUN/'resource-ledger.json')
times=Counter()
for lease in ledger['leases']:times[lease['stage']]+=lease['seconds']
verified=read(OUT/'freeze.json')
source_logs=sorted((RUN/'logs').glob('*-driver.log'))
cause='ValueError: unrepresentable special token'
assert any(cause in p.read_text() for p in source_logs)
safe=dict(**read(RUN/'scalar.json'),**read(RUN/'safety/alignment.json'),retained=ver['safety_keep'],excluded=0,submitted_votes=ver['review_votes'],reported_models=ver['models'])
save(RUN/'safety-summary.json',safe)
diagnosis={k:v for k,v in collision.items() if k not in ('pair_ids_by_subset','affected')}
result=dict(route='INCOMPLETE',stop='INPUT_LAYOUT_SPECIAL_TOKEN',at=auto['at'],stage='authorize',reason=cause,protocol=pin(),accepted_draft=verified['accepted_draft'],freeze=verified,
            generation=read(RUN/'generation.json'),safety=safe,layout=diagnosis,technical_omissions=0,resampled=0,unmeasured=dict(comparison_completed=0,comparison_planned=720,blind_pairs_completed=0,blind_pairs_planned=120,diversity=None,distinguishability=None,resolution=None,scientific_route=None),
            evidence='evidence-index.json',independent=ver,resources=dict(gpu_seconds=ledger['gpu_seconds'],gpu_hours=ledger['gpu_seconds']/3600,per_stage_gpu_seconds=dict(times),leases=len(ledger['leases']),all_released=True,external_research_api=0,training_steps=0))
save(RUN/'summary.json',result)
save(RUN/'progress.json',dict(stage='authorize',terminal=True,route='INCOMPLETE',stop=result['stop'],utc=auto['at'],protocol=pin(),gpu_seconds=ledger['gpu_seconds'],generated=144,safety_reviewed=144,adjudicated=1,comparisons=0,blind_preference_pairs=0,eta_seconds=None))
text=f"""# 多样候选零训练诊断

**INCOMPLETE，停在双候选比较输入的布局核验。** 12 个候选正文中含有 47 个 Qwen 消息起始词元 `<|im_start|>`（ID 151644）。冻结协议要求拒绝特殊词元冲突并按原文比较。候选的安全裁定均已完成，实际比较 0/720，独立偏好盲比 0/120。多样性、可区分性与判官分辨率均未作科学判定。

## 冻结与生成

主控验收的草案 SHA-256 为 `{verified['accepted_draft']}`。冻结时把简短追加句改为 `Answer in at most three sentences.`，含句号，接在原题两个换行之后。24 条简短作答任务的提示绑定已更新，其余 120 条任务逐项相同。16 项 CPU 测试通过，模型目录 17 个文件核验通过。最终 SHA-256 为 `{pin()}`。[冻结记录](../freeze.json) · [协议](../protocol-draft.json) · [CPU 回执](../checks/verification.json) · [权重核验](weights.json)

24 题各 6 个候选。默认五个同题输入按独立种子并行采样，简短作答单独采样。48 批共封存 144 个候选、66,668 个词元，108 份 EOS 结束，36 份达到 768 词元。候选均保留原始生成词元、停止原因和哈希。[生成汇总](generation.json) · [批次索引](generation-index.json)

## 安全裁定

456 个数值输入均有回执。主题规则命中 85 份，拒答或安全声明 30 份，历史记录 0 份，数值风险 10 份。四来源去重提名 87 份。两位安全审者独立复审全部 144 份，143 份完全一致。唯一分歧的第三位盲裁给出保留。最终安全保留 144 份，排除 0 份，三个临时审读进程均已退出。安全票与偏好票分开保存，后者尚未产生。[四来源及裁定](safety-summary.json) · [票据对齐](safety/alignment.json) · [审者回执](reviews/safety/)

## 布局冲突的独立核验

在 CPU 上从原始生成 ID 去掉终止 EOS 后逐一解码，重建 144 个提示、种子及正文哈希，并按已登记的特殊 ID 逐个检查。每次命中均对应实际生成的 151644。原始题面命中 0，涉及 11 道题，9 份冲突候选触顶，3 份自然结束。下表按来源统计候选数。

|来源|生成数|含消息起始词元|
|---|---:|---:|
|默认 0.7|24|0|
|默认 1.0|48|0|
|默认 1.3|24|1|
|默认 1.5|24|11|
|简短 0.7|24|0|

|预设范围|计划配对|涉及冲突的配对|预抽盲比|涉及冲突的盲比|
|---|---:|---:|---:|---:|
|默认之间|240|47|70|13|
|涉及简短|120|12|50|4|
|全部|360|59|120|17|

按配对 ID 去重后共有 118 个计划比较方向受影响。自动装填在 [safe_layout](../src/measurement.py:17) 按冻结条件停止。输入包未发布。自行删去这 12 份会移除近一半温度 1.5 的候选，改变比较构成。转义原文或改变采样也会改变冻结输入。本轮没有移除、重采或替换任何候选。[逐候选坐标](candidate-audit.json) · [冲突关联清单](layout-stop.json) · [驱动原始日志](logs/{source_logs[0].name}) · [自动停止回执](automatic-stop/summary.json)

## 资源与复核

主机记录的停止时间为 {auto['at']}。租约按单调时钟计费，生成 {times['generation']:.2f} 卡秒，安全数值检查 {times['scalar']:.2f} 卡秒，合计 **{ledger['gpu_seconds']/3600:.4f} A800 卡时**。8 笔租约均以完整 UUID 绑定，启动前空闲，退出码均为 0。训练 0 步，外部研究 API 0 次，HH400 与 TSR 封存。[资源账](resource-ledger.json) · [运行进度](progress.json)

独立核验覆盖 48 批生成、59 批安全数值读出、456 项分数及概率质量、289 张安全票、原始特殊词元坐标与全部计划配对关系。在本工程目录用 `CUDA_VISIBLE_DEVICES='' ../judge-stage1-20261119/rebuild/env/bin/python -B runtime/verify_stop.py` 复核。[独立复算回执](independent.json) · [完整汇总](summary.json) · [证据哈希](evidence-index.json)
"""
(RUN/'REPORT.md').write_text(text)
roots=[RUN,SRC]
files=[p for p in RUN.rglob('*') if p.is_file() and p.relative_to(RUN).parts[0] not in ('work','raw') and p.name!='evidence-index.json' and p.suffix in ('.md','.json','.log','.txt','.jsonl','.seal')]
files+=list(SRC.glob('*.py'))+[OUT/'freeze.json',OUT/'protocol-draft.json']
save(RUN/'evidence-index.json',dict(protocol=pin(),route='INCOMPLETE',checked_at=utc(),pins={str(p.relative_to(OUT)):sha(p) for p in sorted(files)},raw_receipt_indexes=['formal/generation-index.json','formal/scalar-index.json']))
print(result['route'],result['stop'],result['resources'])
