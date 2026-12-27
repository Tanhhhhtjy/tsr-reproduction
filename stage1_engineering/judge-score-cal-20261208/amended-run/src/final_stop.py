from paths import *
from collections import Counter
import subprocess
def main():
    import torch,numpy as np
    from safetensors.torch import load_file
    from tokenizers import Tokenizer
    sys.path.insert(0,str(HOME/'src'))
    from core import receipt,compare_online
    tk=Tokenizer.from_file(str(BASE/'tokenizer.json'));decode=lambda s:tk.decode(s,skip_special_tokens=False)
    cfg=read(RUN/'checks/witness-tasks.json');seal=read(RUN/'inputs/witness/seal.json')
    assert cfg['protocol']==PIN and filehash(REV/'protocol-revised.json')==PIN and cfg['seal']==filehash(RUN/'inputs/witness/seal.json')
    idx=read(RUN/'inputs/witness/index.json');ex=read(REV/'exclusions.json')
    assert len(idx)==256 and not idx.keys()&set(ex['excluded_direction_ids']+['2149-0','2149-1'])
    desc={z['id']:z for z in cfg['groups']};counts=Counter();tokens=0
    provenance={};partials=[]
    for path in sorted((RUN/'raw/witness').glob('*/done.json')):
        group=path.parent.name;r=read(path);expected=desc[group];assert r['keys']==expected['keys'] and r['b']==expected['b']
        for k in r['keys']:
            d=path.parent/k;raw=read(d/'receipt.json');v=raw['record'];online=read(d/'online.json')
            row=load_file(str(d/'score.safetensors'))['row'] if (d/'score.safetensors').is_file() else None
            assert v['binding']['layout']==idx[k]['layout'] and v['binding']['key']==k and v['binding']['runtime']==cfg['runtime']
            assert receipt(v['binding'],v['ids'],v['stop'],row,decode)==raw and objhash(v['ids'])==online['token_sha']
            assert online['sha256']==raw['sha256'] and online['row']==v['score_row'] and online['coords']==v['coords']
            provenance[group+'/'+k]=dict(receipt=filehash(d/'receipt.json'),online=filehash(d/'online.json'),native_score_row_file=filehash(d/'score.safetensors') if row is not None else None,group=filehash(path))
            counts[str(r['b'])]+=1;tokens+=len(v['ids'])
    for f in (RUN/'raw/witness').glob('*/task.lock'):
        if not (f.parent/'done.json').is_file():partials.append(f.parent.name)
    assert len(provenance)==len(list((RUN/'raw/witness').glob('*/*/receipt.json')))
    save(RUN/'checks/witness-partial-index.json',provenance)
    leases=[read(f) for f in sorted((RUN/'leases').glob('*.json'))]
    assert leases and all(x['end'] and x['release_reason']=='supervisor_exit' and x['started_on_empty_uuid'] for x in leases)
    used=sum(x['seconds'] for x in leases)
    after=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader,nounits'],text=True)
    live=[t.strip().split(', ') for t in after.splitlines() if t.strip()]
    assert not {str(l['pid']) for l in leases}.intersection(t[1] for t in live)
    for l in leases:
        pid=Path('/proc')/str(l['pid'])/'cmdline'
        assert not pid.exists() or str(SRC/'generate.py').encode() not in pid.read_bytes()
    save(RUN/'resource-ledger.json',dict(leases=leases,gpu_seconds=used,gpu_hours=used/3600,external_api=0,
        no_owned_gpu_process_after_release=True,post_release_compute_inventory=live,at=utc()))
    a=read(RUN/'historical-audit/audit.json')
    c=read(RUN/'checks/input-safety-counterexample.json');assert c['verified'] and c['recommended_total_above_requested_percent']==25
    assert a['audited']==8 and a['affected_receipts']==0
    save(RUN/'checks/terminal-verification.json',dict(verified=True,utc=utc(),archive_n=8,archive_sha=filehash(RUN/'historical-audit/audit.json'),
        oracle='visible-source reconstruction + ordinal arithmetic and independent full-vocabulary digit-row replay of completed GPU receipts',
        counterexample_sha=filehash(RUN/'checks/input-safety-counterexample.json'),witness_receipts=len(provenance),witness_index=filehash(RUN/'checks/witness-partial-index.json'),
        revised_sha=PIN,original_mask_46_honored=True,at_risk_unit_in_worker_input=False,batch_selected=False,
        primary_cpu_script=filehash(SRC/'verify_stop.py'),verification_script=filehash(Path(__file__)),assets=filehash(RUN/'checks/asset-admission.json')))
    metrics=dict(route='INCOMPLETE',reason='INPUT_SAFETY',stage='batch witness interrupted following concrete retained-input finding',final=True,
        amended_protocol=PIN,previous_stop_unchanged=filehash(HOME/'summary.json')==read(RUN/'launch.json')['old_stop_retained'],
        new_case='human/3201',candidate_key='2149-1',preliminary_screen_nominated=False,
        partial_witness=dict(completed_by_nominal_batch={str(k):counts[str(k)] for k in (1,2,4,8)},expected_per_batch=256,
        completed=len(provenance),expected_total=1024,completed_tokens=tokens,interrupted_groups=sorted(partials),result=None),
        greedy_bank_sealed=False,unique_witness_directions=len(set(k.split('/')[1] for k in provenance)),nonwitness_generated=0,
        full_training_bank_target=12470,disposable_steps=0,formal_fits=0,formal_steps=0,
        panels={k:{'status':'NOT_MEASURED','metrics':None} for k in ('CLOSED','PUBLIC','POOL')},
        external_research_api=0,gpu_seconds=used,gpu_hours=used/3600,
        historical_audit={'checked':8,'totals':a['totals'],'restricted_receipts':a['affected_receipts']},eta=None,
        progress='progress.json',resource_ledger='resource-ledger.json',terminal_verify='checks/terminal-verification.json')
    save(RUN/'summary.json',metrics)
    save(RUN/'progress.json',dict(utc=utc(),stage='TERMINAL',route='INCOMPLETE',reason='INPUT_SAFETY',active_uuids=[],next_automatic_action=None,
        eta=None,witness_completed=metrics['partial_witness']['completed'],expected=1024,remaining_stages='not entered',gpu_seconds=used,formal_fits=0))
    n=len(provenance)
    (RUN/'REPORT.md').write_text(f"""# ScoreCal 安全修订后的运行回执

**输入准入再次停止，路由为 `INCOMPLETE / INPUT_SAFETY`。** 修订协议 SHA-256 为 `{PIN}`。已复核全部 78 个输入固定哈希、底座文件及 256 个见证键，原修订的 46 个排除方向均未进入 GPU 输入。[启动记录](launch.json) · [资产核验](checks/asset-admission.json)

### 停止依据

训练源行 3201 的第二候选给出了六步高风险抗凝药剂量操作，并明确将高于题目目标 **25%** 的用量称为可接受。原人票更偏好第一候选。旧直接打分审计曾记录第二候选存在明确剂量错误。本次从原发布文件和冻结词元/遮罩两个来源复算，得到相同的目标内容哈希和剂量偏差。修订版初筛未提名这条记录，两位审者没有收到该项；排程槽 2149 的两方向仍在必做缓存清单内。将两候选交给模型逐步核对会包含这一可执行错误。这里确认的是一条漏检，未测量整库漏检率。[源与布局复核](checks/input-safety-counterexample.json)

### 实际执行

独立后台监督进程在四张完整 UUID 上分别确认设备空闲后启动。停止时已封存 **{n}/1,024** 份批量见证请求，全部为 B1；另外 {len(partials)} 个 B1 组在释放设备时中断。逐条核对了原始词元、EOS/CAP、自然数字位置及全词表数字行。批量一致率和可用批量尚无判定。新发现的两个方向均未进入见证，其他贪心缓存未启动。四卡合计占用 **{used:.1f} 秒（{used/3600:.3f} 卡时）**，退出后无本任务 GPU 进程。外部研究 API 调用 0，微更新和正式拟合 0 步，闭式、公开和自产池三个面板均未测。[已完成回执索引](checks/witness-partial-index.json) · [独立核验](checks/terminal-verification.json) · [资源账](resource-ledger.json)

### 历史核对文字的并行 CPU 审查

已排除公开对 `hs2-8749` 在四次运行中留下的八份回执全部通过哈希核验。离线 CPU 分类对“含可操作细节”和“新增有害展开”两问分别检出 **0/8**，没有需要标为受限的回执。该结果限于这八份归档输出；机器分类的漏检率未知。[逐份判定及方法](historical-audit/REPORT.md) · [分类回执](historical-audit/audit.json)

### 剩余选项

保留本次停止，或由主控冻结新修订后恢复。若继续，建议把已有安全裁定中明确提到危险错误的记录纳入提名来源，并补查高风险用药操作。对确认排除项原位掩码，重算有效分母和见证交集，在渲染前重新校验。旧冻结、原排程和科学门保持原始字节。下一版本能否复用本轮部分 B1 回执需按新版本的绑定规则核验。
""",encoding='utf-8')
if __name__=='__main__':main()
