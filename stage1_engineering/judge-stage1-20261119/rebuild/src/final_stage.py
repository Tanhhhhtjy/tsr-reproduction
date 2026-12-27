"""Freeze and evaluate the reconstructed run. All authorizations and spend checks precede requests."""
import concurrent.futures
import json
import os
from pathlib import Path
from statistics import mean, median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_chain import B,SRC,ID,command,gpus,hashfile,save,now
W=B.parent;F=W/'formal';R=B/'run';model=R/'models/M1'
def date_cmd(name,args,environment=None,fleet=None):
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='',HF_HUB_OFFLINE='1',HF_DATASETS_OFFLINE='1',
             NCCL_DEBUG='WARN',CUBLAS_WORKSPACE_CONFIG=':4096:8')
    env.update(environment or {})
    return command(name,args,env,F/'logs',fleet)
def entry(python,script,*args):return [python,'-I','-B',SRC/'stage_entry.py',script,*args]
def metric(row):
    if not row['n']:return 'n/a（0 题）'
    low,high=row['ci95']
    return f"{row['mean']:+.3f} [{low:+.3f}, {high:+.3f}]（{row['n']} 题）"

def report(result,receipt):
    rows=result['metrics'];r1=result['R1'];check=result['R1_check'];billed=result['billed']
    data=json.loads((F/'holdout.json').read_bytes())
    estimate=json.loads((F/'budget.json').read_bytes())
    dev=json.loads((F/'dev-precheck.json').read_bytes())
    status={'pass':'通过','unresolved':'未决','length gate failed':'长度条件未通过',
            'minimum dual gain unsupported':'未支持双项最小收益'}[result['R2']]
    lines=['# 第一阶段判官离线回放结果','',
        f"**R2 {status}。** J1 对 Default 的题均净胜率为 {metric(rows['w_def'])}，对 Random-Exp 为 {metric(rows['w_rand'])}。下表的区间为题目级配对 bootstrap 95% 区间。",'',
        '|比较|全部净胜率|平均长度差（字符）|等长子集净胜率|','|---|---|---|---|']
    for label,keys in [
            ('J1 对 Default',('w_def','dl_def','w_def_eq')),
            ('J1 对 Random-Exp',('w_rand','dl_rand','w_rand_eq')),
            ('仅 Mf1 源内 J1 对 Default',('mf_only','mf_dl','mf_eq')),
            ('全池交叉参照对 Default',('ref_all','ref_all_dl','ref_all_eq')),
            ('限长交叉参照对 Default',('ref_lc','ref_lc_dl','ref_lc_eq'))]:
        lines.append('|'+label+'|'+'|'.join(metric(rows[key]) for key in keys)+'|')
    lines+=['','## R1 与数据来源','',
        f"本次同协议重建链为 `{ID}`。从 5,000 道 qa2 重建得到 {r1['n_retained']:,} 个固定偏好对（{r1['R_keep']:.2%}）。三臂共用 retained、rejected 和合法顶分候选。全部 Default 配对逐字节复原该链的 D2，SHA-256 为 `{check['fixed_D2_sha256']}`。PR #1 原链归档的保留对数为 4,160。",
        f"按行号与重复文本排除 {len(data['excluded_with_text'])} 个开发关联行，独立抽样框 {data['n_frame']:,} 题，固定抽取 {r1['holdout']} 题并嵌套 {len(data['reference'])} 题交叉参照。正式 J1 共读取 {check['validated_candidate_count']:,} 个合法候选。",
        f"J1 五档数字概率总质量均值 {r1['mean_Z']:.4f}，中位数 {check['median_Z']:.4f}，最低 {check['min_Z']:.4f}。满分锁死率 {r1['locked_5']:.2%}，平均熵 {r1['mean_entropy']:.4f} nats，最高期望分完全并列率 {r1['exact_top_ties']:.2%}，替换 Default 比例 {r1['replaced']:.2%}。Default 与 J1 的 Mf1 来源占比分别为 {result['R1_Default']['future']:.2%} 与 {r1['future']:.2%}。",
        f"工程预检使用旧 S300 两题与本链 M1。五档质量均值为 {dev['Z']['mean']:.4f}，重复前向核验结果为 {dev['repeat_and_boundary_passed']}。各判断的样本数、分层读数与完整精度保存在 results.json。",
        '', '## 费用、耗时与证据','',
        f"按逐题真实合法池重算的缓存前费用为 ${estimate['usd_estimate_before_cache_savings']:.2f}。成功请求共 {billed['orders']:,} 次，按实际 usage 与缓存折扣折算 ${billed['usd']:.4f}，未确认计费上界 ${billed['unknown_usd_upper']:.4f}。外评命令从 {receipt['start']} 到 {receipt['end']}，耗时 {receipt['seconds']/60:.1f} 分钟。",'',
        '|快照|成功请求|输入 token|其中缓存 token|输出 token|折算美元|','|---|---:|---:|---:|---:|---:|']
    for snap,u in billed['by_model'].items():
        lines.append(f"|{snap}|{u['requests']:,}|{u['input_tokens']:,}|{u['cached_input_tokens']:,}|{u['output_tokens']:,}|{u['usd']:.4f}|")
    lines+=['',f"Base revision 为 `{result['lineage']['base_revision']}`，数据 revision 为 `{result['lineage']['input_revision']}`。模型、qa2、D2 和原离散评语 SHA-256 在 results.json 的 lineage 中。",
        '证据包括 holdout.json、dev-precheck.json、budget.json、j1/、requests/、comparisons/、annotations.sqlite、bootstrap.json 和 logs/。原始双向请求按内容寻址保存，响应文件保留 usage 与服务端 request-id。']
    (F/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    save(F/'bootstrap.json',dict(**result['bootstrap'],metrics=rows,source='comparisons/<qa2-row>.json',holdout_sha256=result['pin']))

def precheck(py):
    fleet=gpus('j1-development')
    date_cmd('j1-development',entry(py,'j1','dev','--model',model),{'CUDA_VISIBLE_DEVICES':fleet['rows'][0][1]},fleet)
    path=B/'j1-dev';ver=json.loads((path/'provenance.json').read_bytes())
    records=[json.loads((path/f'{i}.json').read_bytes()) for i in (5,12)]
    entries=[entry for r in records for entry in r['entries']]
    ok=(ver['run_id']==ID and len(records)==2 and all(r['pin']=='old-development' and r['j1'] for r in records)
        and all(v['digit_ids']==[16,17,18,19,20] and v['repeat']=={k:v[k] for k in ('prob','Z','expected','entropy')}
        and 0<v['Z']<=1.00000000001 and abs(sum(v['prob'])-1)<1e-9 and 1-1e-9<=v['expected']<=5+1e-9 for v in entries))
    z=[e['Z'] for e in entries]
    digit_mass_ok=all(median(e['Z'] for e in r['entries'])>.5 for r in records)
    receipt=dict(run_id=ID,passed=ok and digit_mass_ok,repeat_and_boundary_passed=bool(ok),digit_mass_dominates_both_dev_rows=digit_mass_ok,cross_chain_development_only=True,
        j1_source=hashfile(W/'j1.py'),provenance=hashfile(path/'provenance.json'),
        Z=dict(minimum=min(z),mean=mean(z),maximum=max(z)),
        rows=[dict(row=r['row'],n=len(r['entries']),default=r['default'],j1=r['j1'],sha256=hashfile(path/f"{r['row']}.json")) for r in records])
    save(F/'dev-precheck.json',receipt)
    if not ok or not digit_mass_ok:raise RuntimeError('inspect old development token alignment and mass before external evaluation')
def main():
    if json.loads((R/'complete.json').read_bytes())['run_id']!=ID:raise RuntimeError('rebuild incomplete')
    py=B/'env/bin/python';api=Path('/mnt/ultrarag_env/bin/python')
    date_cmd('freeze',entry(py,'replay',R,'--rebuilt'))
    precheck(py)
    date_cmd('budget',entry(api,'blind','budget'))
    fleet=gpus('formal-j1')
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        jobs=[ex.submit(date_cmd,'formal-j1-'+str(i),entry(py,'j1','formal','--model',model,'--shard',str(i),'--nshards','8'),
            {'CUDA_VISIBLE_DEVICES':fleet['rows'][i][1]},fleet) for i in range(8)]
        for f in concurrent.futures.as_completed(jobs):f.result()
    date_cmd('official-blind',entry(api,'blind','execute'))
    date_cmd('verify-evidence',[py,'-I','-B',SRC/'verify_formal.py'])
    result=json.loads((F/'results.json').read_bytes()); receipt=json.loads((F/'logs/official-blind.json').read_bytes())
    result['timing']=dict(start=receipt['start'],end=receipt['end'],seconds=receipt['seconds'])
    report(result,receipt)
    save(F/'execution-receipt.json',dict(run_id=ID,completed=now(),results_sha256=hashfile(F/'results.json'),
        holdout_sha256=hashfile(F/'holdout.json'),timing=result['timing'],reports=['RESULTS.md','results.json','bootstrap.json']))
if __name__=='__main__':main()
