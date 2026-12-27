"""Recompute natural score positions from sealed logits and write both readings."""
from paths import *
from pipeline import panel,collect,lines,S
from design import obj,prior,dist
from measurement import analyze,candidate_stats
from collections import Counter,defaultdict
import numpy as np

def reduce():
    import torch
    from safetensors import safe_open
    torch.set_num_threads(1)
    qs,js=panel();keep=read(RUN/'allowed.json')
    receipts=collect('comparison')
    expected=lines(RUN/'release/comparison-layouts.jsonl')
    assert len(receipts)==len(expected)
    result={};values={1:{},3:{}};Z=[];lengths=[];started=time.monotonic()
    for i,layout in enumerate(expected):
        k=layout['request_id'];r=receipts[k];ts=r['output_ids']
        if i%20==0:
            log_progress('cpu_recompute',done=i,total=len(expected),gpu_seconds=read(RUN/'resource-ledger.json')['gpu_seconds'],eta_seconds=(time.monotonic()-started)*(len(expected)-i)/i if i else None)
        assert r['layout_sha256']==obj(layout) and r['order']==layout['order'] and r['pair_id']==layout['pair_id']
        ended=ts[-1] in (151643,151645)
        assert 0<len(ts)<=224 and not any(t in (151643,151645) for t in ts[:-1]) and (len(ts)==224 or ended)
        assert r['stop']==('eos' if ended else 'cap')
        f=RUN/'raw/comparison'/k/'logits.safetensors'
        assert sha(f)==r['raw_sha256']
        coords=prior.read_marks(ts);marks=[]
        with safe_open(f,framework='pt',device='cpu') as doc:
            x=doc.get_tensor('logits')
            assert tuple(x.shape)==(len(ts),152064) and torch.isfinite(x).all() and x.argmax(1).tolist()==ts
            for t in coords or ():
                row=x[t].double().numpy()
                a,z=prior.read_row(row,ts[t],1);b,_=prior.read_row(row,ts[t],3)
                marks.append(dict(position=t,token=ts[t],digit=ts[t]-15,six=row[15:21].tolist(),Z=z,u1=a,u3=b))
                Z.append(z)
        lengths.append(len(ts))
        result[k]=dict(pair_id=r['pair_id'],order=r['order'],tokens=len(ts),stop=r['stop'],marks=marks,raw_sha=r['raw_sha256'])
        for tau in (1,3):
            values[tau][r['pair_id'],r['order']]=tuple(v['u'+str(tau)] for v in marks) if coords else None
    save(RUN/'readouts.json',result)
    votes=read(RUN/'blind-join.json')['votes'];edges=lines(OUT/'inputs/pairs.jsonl')
    baseline=read(OUT/'checks/archive-similarity.json')['medians']
    save(RUN/'instrument.json',dict(n=len(result),valid=sum(len(r['marks'])==2 for r in result.values()),stops=dict(Counter(r['stop'] for r in result.values())),Z=dist(Z),lengths=dist(lengths)))
    save(RUN/'lengths.json',candidate_stats(js,read(S/'generated.json'),keep))
    for tau in (3,1):
        measures=analyze(keep,edges,values[tau],votes,baseline)
        edges_scored=measures.pop('edges')
        for e in edges_scored:
            for o in ['AB','BA']:e[o]=values[tau][e['pair_id'],o]
        save(RUN/f'edges-T{tau}.json',edges_scored)
        save(RUN/f'measures-T{tau}.json',measures)

def pct(n,d):return f'{n}/{d} ({100*n/d:.1f}%)' if d else 'n/a'
def fmt(x):return f'{x:.4f}' if x is not None else 'n/a'
def report():
    independent=read(RUN/'independent.json');assert independent['passed']
    previous=read(PARENT/'resource-ledger.json');new=read(RUN/'resource-ledger.json')
    resources=dict(gpu_seconds=previous['gpu_seconds']+new['gpu_seconds'],leases=previous['leases']+new['leases'],old_seconds=previous['gpu_seconds'],new_seconds=new['gpu_seconds'],external_api=0)
    save(RUN/'cumulative-ledger.json',resources)
    sub=read(RUN/'supplement.json')
    parts=defaultdict(float)
    for lease in resources['leases']:
        assert lease['end'] and lease['started_on_empty_uuid'] and not lease['foreign_before']
        parts[lease['stage']]+=lease['seconds']
    assert abs(sum(parts.values())-resources['gpu_seconds'])<1e-6
    blind=read(RUN/'blind-join.json')
    loads=['generation','safety-summary','instrument','lengths','measures-T3','measures-T1']
    summary={n:read((PARENT if n in loads[:2] else RUN)/(n+'.json')) for n in loads}
    summary.update(base_protocol=sub['base_protocol'],layout_supplement=pin(),thresholds=sub['thresholds'],retained_sources=sub['remaining_sources'],admission=read(RUN/'admission.json'),layout_removed=12,removed_edges=59,removed_blind=17)
    assert blind['n']==103 and blind['closed'] and independent['eligible_pairs']==301
    m=summary['measures-T3'];panels=m['panels'];base=read(OUT/'checks/archive-similarity.json')['medians']
    summary.update(protocol=pin(),independent=independent,utc=utc(),baseline=base,blind_reader_models=blind['models'],review_sessions_closed=blind['closed'],
        resources=dict(gpu_hours=resources['gpu_seconds']/3600,seconds_by_stage=dict(parts),training_steps=0,external_research_api=0),
        route='CONDITIONAL_ON_BRIEF' if m['conditional_on_brief'] else panels['all']['route'],routes={name:panels[name]['route'] for name in ['default_only','all']})
    save(RUN/'summary.json',summary)
    sa=summary['safety-summary'];gen=summary['generation'];inst=summary['instrument']
    names={'default_only':'默认配对','all':'全部配对','brief_related':'涉及简短作答'}
    actions={'REVIEW_CANDIDATE_GENERATION_DESIGN':'可提交候选生成方案评议','REVIEW_PAIRWISE_CALIBRATION_DESIGN':'可提交对比核对校准评议','REPORT_DIVERSITY_OR_DISTINCTION_INSUFFICIENT':'多样性或可区分性不足','REPORT_PARTIAL_ONLY':'部分可区分，仅报告观察值','REPORT_INSUFFICIENT_CONSENSUS':'独立共识不足','INCOMPLETE':'缺少可判定读数'}
    category={'majority_distinguishable':'多数可区分','majority_indistinguishable':'多数不可区分','partial':'部分可区分','unmeasured':'未测'}
    res={'yes':'满足','no':'未满足','unmeasured':'未测','insufficient_consensus':'共识不足'}
    output=['# 多样候选零训练诊断','']
    for k in ('default_only','all'):
        r=panels[k];output.append(f"**{names[k]}**的多样性{'增加' if r['diversity'] else '未达到增加条件'}，{category[r['distinguishability']]}，判官分辨率{res[r['resolution']]}。{actions[r['route']]}。\n")
    output+=['## 来源与准入','',f"原 Qwen2.5-14B-Instruct 在 24 题上生成 {gen['candidates']} 个候选，采样温度为 0.7、1.0、1.0、1.3、1.5、0.7。最后一个槽位在原题后加两次换行及英文句子 “Answer in at most three sentences.”。共生成 {gen['tokens']} 个词元，触顶 {gen['stop'].get('cap',0)} 份。判官和审者只见原题及两份答案。",'',
        f"安全阶段运行 {sa['jobs']} 个标量输入，四来源并集提名 {sa['counts']['union']} 份。全部 {sa['census']} 份均经两位代理审者独立安全裁定，完全一致 {sa['exact']} 份，第三位盲裁 {sa['arbiter']} 份。安全放行 {sa['retained']}/144。沿用上次安全裁定和全部候选原文。", '',
        "比较输入核验另撤出 12 个正文含原生 `<|im_start|>` 的候选及 59 个关联配对，含预抽盲比 17 对。没有转义、重采样或替补。保留 132 个候选、301 对及原抽签中的 103 对盲比。温度 1.5 只剩 13/24 个，温度 1.3 剩 23/24 个。高温候选退出集中，保留样本的表现不能代表完整温度 1.5 来源。",'',
        f"双序贪心比较 {inst['n']} 次，两个评分均有效 {inst['valid']} 次，触顶 {inst['stops'].get('cap',0)} 次。以下为六档温度 3 期望分，温度 1 为独立诊断。两个原生临时审者会话的服务报告模型为 {' 与 '.join(', '.join(v) for v in blind['models'].values())}。这些票只衡量代理审者的偏好。",'',
        '## 多样性与判定','',f"旧池 315 对的字符 ROUGE-L 与词集合 Jaccard 中位数为 {fmt(base[0])}、{fmt(base[1])}。两项均严格降低才记增加。",'',
        '|范围|放行 / 计划|ROUGE-L|Jaccard|双审同向 / 盲比|相反|个人平票|双方明确时一致率|共识偏长|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    ns={'default_only':240,'all':360,'brief_related':120}
    for k,label in names.items():
        r=panels[k];output.append(f"|{label}|{r['n']}/{ns[k]}|{fmt(r['sim_medians'][0])}|{fmt(r['sim_medians'][1])}|{r['same']}/{r['blind_n']}|{r['opposite']}|{r['tie_votes']}/{r['tie_vote_denominator']}|{pct(r['same'],r['same']+r['opposite'])}|{pct(r['consensus_longer'],r['same'])}|")
    output += ['','|范围|宽分差|其中双序反转|总反转|判官同意共识|宽分差偏长|双序平分 / 无效|','|---|---:|---:|---:|---:|---:|---:|']
    for k,label in names.items():
        r=panels[k];output.append(f"|{label}|{pct(r['wide'],r['n'])}|{pct(r['wide_flip'],r['wide'])}|{pct(r['flip'],r['n'])}|{pct(r['judge_consensus_match'],r['same'])}|{pct(r['wide_prefers_longer'],r['wide'])}|{r['order_counts'].get('tie',0)} / {r['order_counts'].get('invalid',0)}|")
    output+=['','宽分差指消偏分差绝对值至少 0.30。要求宽分差占比至少 20%，其中反转至多 20%，全部配对中反转至多 50%，且至少 15 个明确共识中同向至少 60%。','']
    for k,label in names.items():
        r=panels[k];s=r['source_breakdown'];a=s['same_source'];b=s['cross_source']
        output.append(f"{label}中，同来源 {a['n']} 对、跨来源 {b['n']} 对，双审明确同向各为 {a['same']}/{a['blind_n']} 和 {b['same']}/{b['blind_n']}。{'没有同来源配对。' if not a['n'] else ''}\n")
    a,b,c=(panels[k] for k in names)
    output+=['## 简短作答的影响','',f"加入简短槽位后增加 {c['n']} 个比较对，其中宽分差 {c['wide']}、严格反转 {c['flip']}。新增 {c['blind_n']} 个盲比对，明确同向 {c['same']}，判官与其中 {c['judge_consensus_match']} 个同向。两项中位数分别从 {fmt(a['sim_medians'][0])}、{fmt(a['sim_medians'][1])} 变为 {fmt(b['sim_medians'][0])}、{fmt(b['sim_medians'][1])}。",'']
    keys={'rouge_lower':'字符相似度下降','jaccard_lower':'词集合相似度下降','wide_count':'宽分差占比','wide_reversals':'宽分差反转','all_reversals':'全体反转','consensus_n':'明确共识数量','consensus_match':'判官同意率'}
    changes=[keys[k]+'从'+('达标' if v[0] else '未达标')+'变为'+('达标' if v[1] else '未达标') for k,v in m['component_changes'].items()]
    if a['distinguishability']!=b['distinguishability']:changes.append('盲比从'+category[a['distinguishability']]+'变为'+category[b['distinguishability']])
    output+=['。'.join(changes)+'。' if changes else '加入简短作答后，各判定条件均未跨线。','',
            '新旧池同时涉及候选数量、生成上限及题目构成的差别。简短提示可能改变长度和内容。旧 15 题交集、同温度 0.7 对照、来源内外分层及温度 1 读数见机器汇总。','',
            '|生成来源|放行|字符数中位数|四分位范围|触顶|','|---|---:|---:|---:|---:|']
    for k,r in summary['lengths'].items():
        d=r['unicode_chars'];output.append(f"|{k}|{r['eligible']}/{r['planned']}|{d.get('median')}|{d.get('p25')}–{d.get('p75')}|{r['caps']}|")
    output+=['','## 按保留分母换算','', '每格按原整数 → 保留后整数列示。最低比例向上取整，最高比例向下取整，严格过半以一半后的首个整数计。','',
        '|范围|模型对数|盲比对数|宽分差至少|全部反转至多|同向至少|同向偏少至多|个人平票触发数|','|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,label in names.items():
        orig,newcut=[sub['thresholds'][k][q] for q in ('original','retained')]
        assert (panels[k]['n'],panels[k]['blind_n'])==(newcut['pairs'],newcut['blind'])
        output.append('|'+label+'|'+'|'.join(f'{orig[v]} → {newcut[v]}' for v in ('pairs','blind','min_wide','max_flips','min_same','low_same_max','tie_votes_trigger_min'))+'|')
    output+=['','双方均明确时的一致率至少为 80% 且同向数达标才算多数可区分。个人平票过半、同向偏少或明确时一致率低于 65% 任一成立，记多数不可区分。共识样本下限 15 对保持不变。','',
             '## 交叉核查','', '|范围|双序同向 / 反转 / 平分 / 无效|双方均平票|温度 1 宽分差|同题旧池子集 ROUGE-L / Jaccard|','|---|---:|---:|---:|---:|']
    for k,label in names.items():
        counts=panels[k]['order_counts'];names4=' / '.join(str(counts.get(v,0)) for v in ('same','opposite','tie','invalid'))
        med=m['prior_topics_only'][k]['sim_medians']
        output.append(f"|{label}|{names4}|{panels[k].get('both_tie',0)}|{summary['measures-T1']['panels'][k]['wide']}|{fmt(med[0])} / {fmt(med[1])}|")
    output+=['','主读数以温度 3 为准。15 道重合题的子集用于观察题目组成的影响。此次只报告诊断，未启动训练或其他实验。','', f"原协议 SHA-256 为 {sub['base_protocol']}。恢复前已用 {previous['gpu_seconds']/3600:.4f} 卡时，本次新增 {new['gpu_seconds']/3600:.4f} 卡时。",'']
    output+=['','## 核验与资源','',f"补充条款 SHA-256 为 {pin()}。独立程序已复算读出、分差、盲票方向、相似度及分项判定。累计 {resources['gpu_seconds']/3600:.4f} A800 卡时，其中生成 {parts['generation']/3600:.4f}、安全数值检查 {parts['scalar']/3600:.4f}、比较 {parts['comparison']/3600:.4f}。训练 0 步，外部研究 API 0 次。",'',
        '[逐方向读数](readouts.json) · [逐对结果](edges-T3.json) · [汇总与分层](summary.json) · [独立复核](independent.json) · [累计资源账](cumulative-ledger.json) · [恢复资源账](resource-ledger.json) · [补充条款](supplement.json)']
    (RUN/'REPORT.md').write_text('\n'.join(output)+'\n')
    save(RUN/'evidence-index.json',dict(protocol=pin(),utc=utc(),runtime={p.name:sha(p) for p in SRC.glob('*.py')},
           files={f.name:sha(f) for f in RUN.iterdir() if f.suffix in ('.json','.md') and f.name not in ('progress.json','evidence-index.json')}))
    log_progress('complete',terminal=True,route=summary['route'],gpu_seconds=resources['gpu_seconds'],eta_seconds=0)
if __name__=='__main__':
    if sys.argv[1]=='reduce':reduce()
    else:report()


