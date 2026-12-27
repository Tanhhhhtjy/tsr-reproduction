"""Bind the independently checked local asset receipts and the scientific draft for acceptance."""
import hashlib,json,re
from pathlib import Path
from datetime import datetime,timezone
root=Path(__file__).resolve().parents[1];ev=root/'evidence'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
draft=root/'protocol-draft.json';p=read(draft);f=read(ev/'freeze-verification.json')
a=read(ev/'qwen-acquisition.json');gpu=read(ev/'gpu-residency.json');shards=read(ev/'shard-check.json')
assert sha(draft)==f['freeze_sha256'] and a['revision']==p['models']['Qwen']['revision']
weights={v['file']:{'bytes':v['size'],'sha256':v['sha256']} for v in a['files'] if v['file'].endswith('.safetensors')}
assert weights==p['models']['Qwen']['publisher_lfs_pins'] and all((root/'assets/qwen'/file).stat().st_size==v['bytes'] for file,v in weights.items())
assert gpu['model_forward_calls']==0 and gpu['parameters']==14770033664 and shards['all_BF16'] and shards['tensors']==579
assert f['research_model_calls']==0 and f['all_pins_match'] and f['total_independent_units']==68
assert all(sha(root/p)==h for p,h in read(draft)['frozen_files'].items())
start=float((ev/'acquire.log').read_text().split()[0]);end=a['finished']
secs=round(end-start,1)
measured=gpu['elapsed_through_release'];unit=2**30
def utc(t):return datetime.fromtimestamp(t,timezone.utc).isoformat(timespec='seconds')
result={'status':'READY_FOR_MAIN_ACCEPTANCE','research_outputs_exist':False,'research_forward_calls':0,'training_steps':0,'external_model_api_calls':0,'HH400_opened':False,
'protocol_sha256':sha(draft),'source_ms_revision':a['revision'],'license':'Apache-2.0','verified_shards':len(weights),'verified_tensor_count':shards['tensors'],'all_weights_BF16':True,'full_weight_load_gpu':gpu['uuid'],'weights_resident_allocated_GiB':gpu['allocated_bytes']/unit,'weights_resident_reserved_GiB':gpu['reserved_bytes']/unit,'gpu_asset_check_seconds':measured,'gpu_asset_check_hours':measured/3600,'research_gpu_hours':0,'acquisition_and_verification_wall_UTC':[utc(start),utc(end)],'acquisition_and_verification_elapsed_s':secs,'actual_decode_speed_or_peak_measured':False,'source_interruption':'Initial full-file transport was intentionally switched after partial transfer. Publisher and mirror ranges verified against original LFS content digests.','freeze_counts':{'prompts':84,'independent_units':68,'unique_sequences_per_model':756,'duplicate_sequences_per_model':36}}
bundled=['qwen-acquisition.json','shard-check.json','gpu-residency.json','static-check.json','freeze-verification.json','sample-provenance.json','stats-check.json']
result['receipt_hashes']={n:sha(ev/n) for n in bundled}
text=(root/'ASSETS.md').read_text().split('\n## 最终核验回执')[0]
text+=f'''
## 最终核验回执

**可交主控验收。** 发布方 8/8 个分片 SHA-256 与字节数全部一致。独立读取 safetensors 头，逐个比对 579 个张量的索引键、形状和 BF16 dtype。随后用现有 Transformers 原生类把全部参数装入单张 A800，装载期间通过模块钩子禁止模型前向。实测权重装载峰值 allocated **{result["weights_resident_allocated_GiB"]:.3f} GiB**、reserved **{result["weights_resident_reserved_GiB"]:.3f} GiB**；装载后设备还报告 **{gpu["gpu_free_and_total_bytes_after"][0]/unit:.3f} GiB** 可用。以上为静态驻留峰值，正式注意力工作区、解码吞吐和端到端峰值留待验收后的冻结见证。[分片回执](evidence/qwen-acquisition.json) · [权重结构核验](evidence/shard-check.json) · [显存与 UUID](evidence/gpu-residency.json)

从初始允许列表文件落盘到最终校验，耗时 {secs/60:.1f} 分钟（含区段切换与文件核验）。显存核查占用 {measured:.1f} 秒，即 {measured/3600:.5f} 卡时；研究前向 0 次、训练 0 步、外部模型 API 0 次。HH400 封存。协议 SHA-256 为 `{result["protocol_sha256"]}`。下一动作是主控验收这一摘要值后另行授权研究执行。[交接回执](evidence/handoff.json)
'''
(root/'ASSETS.md').write_text(text)
result['ASSETS_sha256']=sha(root/'ASSETS.md')
(ev/'handoff.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
for l in re.findall(r'\]\(([^)]+)\)',text):
    if not l.startswith('https://'):assert (root/l).exists(),l
print(result['status'],result['protocol_sha256'],result['weights_resident_allocated_GiB'])
