"""Build a factual report and file digests from completed stages only."""
import datetime,hashlib,json,sys
from pathlib import Path
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_chain import B,ID,ARCH,hashfile,save,now
r=B/'run';data=r/'data';done=json.loads((r/'complete.json').read_bytes())
if done['run_id']!=ID:raise ValueError('wrong completion record')
records={p.stem:json.loads(p.read_bytes()) for p in (r/'logs').glob('*.json')}
lines=['# 同协议重建链执行记录','',f'运行标识 `{ID}`。完成于 {done["time"]}。归档参考运行是 `{ARCH.name}`。本次直接执行 PR #1 原生归档源码与 run plan，合并提交 a9aaafb 用于逐文件核对；四组核心文件与 BOS 检查、硬件适配及权重来源见 [出处对照](PROVENANCE_COMPARISON.md)。','',
    '|权重|实际优化器步数|训练进程耗时（秒，含导出）|文件清单|','|---|---:|---:|---|']
lineage={'M0':(B/'base',B/'data/sft_data'),'Mf0':(r/'models/M0',data/'iter0/D1'),
         'M1':(r/'models/M0',data/'iter0/D2'),'Mf1':(r/'models/M1',data/'iter1/D1')}
allowed={'model_name_or_path','dataset_mixer','output_dir','per_device_train_batch_size','gradient_accumulation_steps',
         'save_only_model','save_strategy','save_total_limit','save_steps','push_to_hub'}
audit={}
for n in done['models']:
    receipt=json.loads((r/f'models/{n}/.done.json').read_bytes())
    if receipt['run_id']!=ID or records[n]['exit']!=0:raise ValueError('model completion mismatch')
    reference=ARCH/'configs'/(n+'.yaml');executed=r/'configs'/(n+'.yaml')
    original=yaml.safe_load(reference.read_bytes());actual=yaml.safe_load(executed.read_bytes())
    diff={k:{'archive':original.get(k),'executed':actual.get(k)} for k in sorted(original.keys()|actual.keys())
          if original.get(k)!=actual.get(k)}
    parent,training_data=lineage[n]
    if (set(diff)-allowed or actual['dataset_mixer']!={str(training_data):1.0} or actual['model_name_or_path']!=str(parent)
        or actual['output_dir']!=str(r/'models'/n)
        or any(c['per_device_train_batch_size']*c['gradient_accumulation_steps']*8!=32 for c in (actual,original))):
        raise ValueError(f'archived configuration or lineage mismatch at {n}')
    audit[n]=dict(original_yaml_sha256=hashfile(reference),executed_yaml_sha256=hashfile(executed),
        exactly_matched_keys=sorted(k for k in original if k not in diff),changes=diff,
        parent=str(parent),training_input=str(training_data),actual_command=records[n]['argv'])
    lines.append(f"|{n}|{receipt['global_step']}|{records[n]['seconds']:.1f}|run/models/{n}/.done.json|")
save(B/'training-config-audit.json',audit)
lines+=['','各段有效偏好对','', '|迭代|数据|有效对数|训练文件 SHA-256|','|---|---|---:|---|']
for name in ['iter0/D1','iter0/D2','iter1/D1','iter1_future_tie_charcap_distinct/D2']:
    d=json.loads((data/name/'complete.json').read_bytes());lines.append(f"|{name.split('/')[0]}|{name.split('/')[1]}|{d['rows']}|`{d['sha256']}`|")
lines+=['','全局 batch 为 32，8 卡每卡 microbatch 为 1，梯度累积 4 次。M0 使用 run/configs/deepspeed.json。Mf0、M1 与 Mf1 的实际启动 YAML 和 ZeRO 配置由各自 run/logs/<阶段>.json 的 argv 定位，文件名含 cpu-optimizer。Mf0 第一次在 rank 6 遇到 OOM，实际错误、重试起止和硬件调整记于 hardware-adaptations.json。DPO 使用 ZeRO-3 将优化器状态移至 CPU，保留 torch.optim.AdamW。',
    '各阶段起止时间、GPU UUID、命令、退出码与分片吞吐在 run/logs/。原始逐候选与逐条评语在 run/data/；阶段权重及优化器状态在 run/models/。',
    '生成与自评使用 8 个原序分片，vLLM seed 为 42 加分片号，训练生成 T=1、自评 T=0。正式回放使用本次重建的 D2 retained/rejected。',
    'Base、数据、源码版本见 base-verification.json、data-verification.json、source-verification.json。四阶段训练配置逐字段对照和父模型、数据路径见 training-config-audit.json。环境声明与验证见 ENVIRONMENT.md 和 environment-receipt.json。一次性优化器 smoke 使用旧开发池配对，正式链四段训练均使用固定输入或重建产生的偏好对。',
    'PR #1 的 iter1 D2 为 4,160 对。下游三臂以本次 run 的 D2 为配对基准。各模型的 .done.json 包含权重、优化器及训练状态文件的 SHA-256。其他阶段产物摘要见 run-files-sha256.json。']
manifest={}
for p in sorted(r.rglob('*')):
    if not p.is_file() or 'cache' in p.relative_to(r).parts:continue
    if p.is_relative_to(r/'models'):
        n=p.relative_to(r/'models').parts[0]; rel=str(p.relative_to(r/'models'/n))
        if rel!='.done.json':continue  # these are indexed by the separate per-stage model manifest
    manifest[str(p.relative_to(r))]=hashfile(p)
save(B/'run-files-sha256.json',manifest)
(B/'REBUILD_REPORT.md').write_text('\n'.join(lines)+'\n')
print(ID,len(manifest),now())
