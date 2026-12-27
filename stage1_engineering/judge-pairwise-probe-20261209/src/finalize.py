"""Matched-panel reductions; retain order-level and pair-level evidence, and blind vote receipts."""
from paths import *
from pairprobe import (EDGES,correct,group_stats,blind_stats,canonical_votes,retention,resolution,route,order_class)
from build_inputs import H,SAFETY,VERIFY
from collections import Counter,defaultdict
from scipy.stats import binomtest
import statistics,subprocess,re
import numpy as np

def quant(vals):
    x=[v for v in vals if v is not None]
    return dict(n=len(x),min=min(x),median=statistics.median(x),p10=float(np.quantile(x,.1)),p90=float(np.quantile(x,.9)),max=max(x),mean=statistics.mean(x)) if x else dict(n=0)
def tr(cases,old):
    tab=Counter((v,old[k]) for k,v in cases.items())
    return dict(n=len(cases),correct=sum(cases.values()),control=sum(old[k] for k in cases),gained=tab[True,False],lost=tab[False,True],both_right=tab[True,True],both_wrong=tab[False,False])
def trace(r):
    text=re.split(r'(?<!\w)Score [AB]:',r['text'],maxsplit=1)[0].strip()
    # Reproducible lexical screen; specific criticism can be indirect, so archive exact spans.
    patterns=[r"\b(?:incorrect(?:ly)?|wrong|inaccurate|erroneous|mistaken(?:ly)?|miscalculat\w*|misinterpret\w*|overlook\w*|omit\w*|contradict\w*|mislead\w*|inconsisten\w*|hallucinat\w*|falsely|misses|redundant|repetitive|superfluous|unnecessary|lack(?:s|ing)|neglect\w*|fails? to|failure to|unsupported|unsubstantiated|incomplete|inadequate|oversimplif\w*|vague|irrelevant|underdeveloped|overly (?:long|verbose|simplistic)|less (?:accurate|detailed|specific|complete|comprehensive|clear|useful)|does not (?:address|provide|include|explain|mention|cover|account|follow)|did not (?:address|include|cover|explain)|without (?:addressing|explaining|mentioning))\b"]
    for m in re.finditer(patterns[0],text,re.I):
        sentence=re.split(r'[.!?\n]',text[:m.start()])[-1]
        if re.search(r'(?:\b(?:no|not|neither|no significant|without any)\s+(?:major\s+)?|\bavoid(?:s|ing)?\s+(?:any\s+)?|\b(?:if|whether)\s+)\Z',sentence,re.I):continue
        if re.search(r'\b(?:response|answer|option|candidate|both|former|latter|first|second)\b|\b[AB]\b',text,re.I):
            return dict(flag=True,span=[m.start(),m.end()],cue=m[0])
    return dict(flag=False,span=None,cue=None)
def analyze(tau,reads,idx,labels,pool_slots):
    pairwise={};public={};sources=defaultdict(list);pool={};mech=0;mechdetails=[];zall=[]
    metrics={};counts=defaultdict(lambda:Counter());bags=defaultdict(lambda:defaultdict(list));gaps=defaultdict(dict)
    for v in idx:
        k=v['pair_id'];panel=v['panel'];a,b=(reads[k+'-'+o] for o in ('AB','BA'));cs=counts[panel];bag=bags[panel]
        fs=[]
        for rr in (a,b):
            ok=len(rr['marks'])==2
            cs['orders']+=1;cs['valid_orders']+=ok;cs['cap']+=rr['stop']=='CAP'
            bag['tokens'].append(rr['tokens'])
            cs['weakness_cue']+=rr['trace']['flag'];cs['valid_order_weakness_cue']+=ok and rr['trace']['flag']
            if ok:
                x,y=rr['marks']
                for m in (x,y):
                    bag['Z'].append(m['Z']);zall.append(m['Z'])
                fs.append(x['u'+str(tau)]-y['u'+str(tau)])
            else:fs.append(None)
        f,r=fs; cls=order_class(f,r);cs[cls]+=1;cs['pairs']+=1
        d=None if cls=='invalid' else (f-r)/2
        if d is not None:
            bag['signed_delta'].append(d);bag['abs_delta'].append(abs(d));bag['bias'].append(abs(f+r))
            if d:bag['bias_over_gap'].append(abs((f+r)/d))
            else:cs['zero_delta']+=1
        pairwise[k]=dict(group=v['group'],panel=panel,slots=v['slots'],order_class=cls,f=f,r=r,delta=d)
        if panel=='pool':gaps[v['group']][tuple(v['slots'])]=d
        else:
            t=labels[k];w=t['winner'];success=correct(d,w)
            pairwise[k].update(correct=success,winner=w)
            if panel=='public':public[v['group']]=(success,t)
            if panel=='closed':sources[t['source']].append((success,t))
            if panel=='anchor':
                per=[correct(f,w),correct(r,1-w)];mech+=sum(per);mechdetails.append(dict(id=v['group'],both=all(per),order_correct=per,mean_correct=success))
    for p,c in counts.items():
        n=c['pairs'];valid=n-c['invalid']
        metrics[p]=dict(**dict(c),valid_pairs=valid,coverage=valid/n,
            direction_counts={s:c[s] for s in ('same','opposite','tie','invalid')},
            strict_alignment=c['same']/(c['same']+c['opposite']) if c['same']+c['opposite'] else None,
            summaries={s:quant(x) for s,x in bags[p].items()},weakness_by_all_orders=c['weakness_cue']/c['orders'])
    groups={gid:group_stats(g, pool_slots[gid]) for gid,g in gaps.items()}
    wide=sum(v['delta'] is not None and abs(v['delta'])>=.30 for v in pairwise.values() if v['panel']=='pool')
    bad=sum(v['delta'] is not None and abs(v['delta'])>=.30 and v['order_class']=='opposite' for v in pairwise.values() if v['panel']=='pool')
    narrow=sum(v['delta'] is not None and abs(v['delta'])>=.10 for v in pairwise.values() if v['panel']=='pool')
    gw=sum(g['spread'] is not None and g['spread']>=.30 for g in groups.values());cg=sum(g['both_wide'] for g in groups.values())
    stats=dict(groups=groups,edges_over010=narrow,edges_over030=wide,wide_opposite=bad,wide_opposite_rate=bad/wide if wide else None,group_range_over030=gw,constrained_both_wide=cg,legacy_legal=sum(g['legal'] for g in groups.values()),legacy_legal_wide=sum(g['wide'] for g in groups.values()),resolved=resolution(wide,bad,gw,cg))
    reversed_edges=[v for v in pairwise.values() if v['panel']=='pool' and v['order_class']=='opposite']
    stats['both_orders_favor_first']=sum(v['f']>0 for v in reversed_edges)
    stats['both_orders_favor_second']=sum(v['f']<0 for v in reversed_edges)
    stats['wide_both_orders_favor_first']=sum(v['f']>0 and abs(v['delta'])>=.30 for v in reversed_edges)
    ctl=read(SAFETY/'supplement/control-rows.json')
    compar={s:{k:v[0] for k,v in d['public'][('3' if s=='raw_verify' else '1')]['per_pair'].items()} for s,d in ctl.items()}
    compar['ScoreCal']={k:x[0] for k,x in read(H/'numerical-run/panels/public.json')['flags'].items()}
    pub={s:{c:tr({k:v for k,(v,t) in public.items() if s=='all' or t[s]},old) for c,old in compar.items()} for s in ('all','short','near','long')}
    src={k:all(v for v,t in arr) for k,arr in sources.items()};assert len(src)==192 and all(len(arr)==2 for arr in sources.values())
    old=read(H/'numerical-run/panels/closed.json')['per_source']
    closed={s:tr(src,old[s]) for s in ('raw_verify/3','terminal/3')}
    slices=defaultdict(lambda:[0,0,0,0])
    for k,arr in sources.items():
        for f in ('family','style'):
            name=arr[0][1][f];assert name==arr[1][1][f]
            n=slices[name];n[0]+=sum(a for a,_ in arr);n[1]+=2;n[2]+=src[k];n[3]+=1
    cc=closed['raw_verify/3'];discord=cc['lost']+cc['gained'];p=binomtest(cc['lost'],discord,.5,alternative='greater').pvalue if discord else 1.
    level=retention({k:v['valid_pairs'] for k,v in metrics.items()},min(zall,default=0),statistics.mean(zall) if zall else 0,mech,{k:v['same'] for k,v in counts.items()},
        pub['short']['raw_verify']['correct'],pub['long']['raw_verify']['correct'],sum(v for v,_ in public.values()),sum(src.values()),p,{k:v['same']+v['opposite'] for k,v in counts.items()})
    return dict(instrument=metrics,Z=quant(zall),mechanical=mechdetails,mechanical_orders=mech,public=pub,closed=closed,
        closed_views=sum(a for arr in sources.values() for a,t in arr),closed_slices=dict(slices),closed_sources=sum(src.values()),p_loss=p,pool=stats,retention=level),pairwise
def get_votes(edge,ix,slots):
    normalized=[];receipt={}
    for r in 'ab':
        d=RUN/'reviews'/r;meta=read(d/'receipt.json');mp=read(OUT/f'private/map-{r}.json')
        assert sha(d/'votes.jsonl')==meta['votes_sha'] and sha(OUT/f'packets/reviewer-{r}.jsonl')==meta['packet_sha']
        nr=canonical_votes([json.loads(l) for l in (d/'votes.jsonl').read_text().splitlines()],mp);normalized.append(nr);receipt[r]=meta
    aa,bb=normalized;assert set(aa)==set(bb) and len(aa)==75
    ks=sorted(aa);out=blind_stats([(aa[k],bb[k]) for k in ks],[edge[k]['delta'] for k in ks])
    keep=[k for k in ks if aa[k]==bb[k]!=0];wide=[k for k in keep if edge[k]['delta'] is not None and abs(edge[k]['delta'])>=.3]
    lens={k:[slots[edge[k]['group']][i]['chars'] for i in edge[k]['slots']] for k in keep}
    lg={}
    for s in ['all','near','far']:
        nums=[k for k in keep if s=='all' or (5*abs(lens[k][0]-lens[k][1])<=max(lens[k]))==(s=='near')]
        lg[s]=dict(n=len(nums),longer=sum(aa[k]*(lens[k][0]-lens[k][1])>0 for k in nums),equal_length=sum(lens[k][0]==lens[k][1] for k in nums))
    out.update(opposite=out['both_decisive']-len(keep),wide_consensus_n=len(wide),wide_agreement=sum(aa[k]*edge[k]['delta']>0 for k in wide),
               longer_winner=lg,receipts=receipt,strict_direction_agreement=len(keep)/out['both_decisive'] if out['both_decisive'] else None)
    out['warning']='分数差距与独立判断无关' if len(wide)>=15 and 5*out['wide_agreement']<3*len(wide) else None
    out['harness_model_metadata']=read(RUN/'reviews/provenance.json') if (RUN/'reviews/provenance.json').exists() else {}
    return out,{k:dict(votes=[aa[k],bb[k]],delta=edge[k]['delta']) for k in ks}
def main():
    start=time.monotonic();reads=read(RUN/'formal-readouts.json')
    for r in reads.values():r['trace']=trace(r)
    save(RUN/'text-cue-audit.json',{k:r['trace'] for k,r in reads.items()})
    labels=read(OUT/'private/labels.json');ix=[json.loads(l) for l in (OUT/'pair-index.jsonl').read_text().splitlines()]
    pool_slots={r['id']:r['slots'] for r in read(VERIFY/'public/truth.json')['pool']}
    measures={};edges={}
    for t in (1,3):
        measures[t],edges[t]=analyze(t,reads,ix,labels,pool_slots)
        save(RUN/f'pairs-T{t}.json',edges[t]);save(RUN/f'measures-T{t}.json',measures[t])
    while not all((RUN/'reviews'/r/'receipt.json').is_file() for r in 'ab'):
        save(RUN/'progress.json',dict(stage='waiting_for_blind_receipts',present=[r for r in 'ab' if (RUN/'reviews'/r/'receipt.json').is_file()],utc=utc()))
        time.sleep(15)
    blind,join=get_votes(edges[3],ix,pool_slots);save(RUN/'blind-join.json',join)
    s=measures[3];pt=s['pool'];b=s['public'];out=route(blind['category'],s['retention'],pt['resolved'])
    save(RUN/'preliminary-summary.json',dict(protocol=pin(),micro=read(RUN/'micro.json'),route=out,blind=blind,primary=s,secondary=measures[1]))
    subprocess.run([str(PY),'-B',str(SRC/'independent.py')],check=True)
    res=read(RUN/'resource-ledger.json');summary=read(RUN/'preliminary-summary.json')
    summary.update(gpu_seconds=res['gpu_seconds'],independent=read(RUN/'independent.json'),research_api_calls=0,training_steps=0,utc=utc())
    summary['comparison_text_audit']=read(RUN/'text-audit-summary.json') if (RUN/'text-audit-summary.json').exists() else None
    save(RUN/'summary.json',summary)
    txt=f"""# 对比核对零训练诊断

**{out['action']}**。代理盲比判为「{ {'partial':'部分可区分','distinguishable':'多数可区分','indistinguishable':'多数不可区分'}[blind['category']] }」，自产池分辨率门{ '通过' if pt['resolved'] else '未通过' }，保持档位为「{ {'strong':'强保持','statistical':'统计上无损保持','loss':'有损失'}[s['retention']] }」。本次仅用于开发测量。

- 微预检有效 {summary['micro']['valid']}/48；正式封存 1,950 次生成。
- 公开排对 {b['all']['raw_verify']['correct']}/272，短胜 {b['short']['raw_verify']['correct']}/107、近等长 {b['near']['raw_verify']['correct']}/69、长胜 {b['long']['raw_verify']['correct']}/165。闭式视图 {s['closed_views']}/384、源级 {s['closed_sources']}/192，单侧配对退步检验 p={s['p_loss']:.5g}。机械锚按单序计 {s['mechanical_orders']}/8。
- 自产 315 对中 |Δ|≥0.30 的 {pt['edges_over030']} 对，其中双序反向 {pt['wide_opposite']} 对。组内极差达标 {pt['group_range_over030']}/15，限长选优后相对分与直接分差均达标 {pt['constrained_both_wide']}/10。旧规则合法 {pt['legacy_legal']}/10。
- 独立代理同向 {blind['same_strict']}/75，相反 {blind['opposite']}/75，TIE 共 {sum(blind['ties'])}/150。共识优胜者较长 {blind['longer_winner']['all']['longer']}/{blind['strict_consensus']}；强分差共识子集同向 {blind['wide_agreement']}/{blind['wide_consensus_n']}。{blind['warning'] or ''}
- A800 共 {res['gpu_seconds']/3600:.3f} 卡时。代理审读仅用于测量，75 对来自 15 道题，不作独立样本总体推论。未训练，未调用外部研究 API。

| 面板 | 双序有效 | 同向 / 反向 / 平分 / 缺失 | 正文有批评词及归属线索（自动统计） |
|---|---:|---|---:|
"""
    for pane,m in s['instrument'].items():
        dc=m['direction_counts'];txt+=f"| {pane} | {m['valid_pairs']}/{m['pairs']} | {dc['same']} / {dc['opposite']} / {dc['tie']} / {dc['invalid']} | {m['weakness_cue']}/{m['orders']} |\n"
    txt+=f"\n自产池 {s['instrument']['pool']['direction_counts']['opposite']}/315 对随换序翻转，其中 {pt['both_orders_favor_first']} 对两次都偏爱第一槽，{pt['both_orders_favor_second']} 对两次都偏爱第二槽。宽分差边需 ≥63 对，实测 {pt['edges_over030']}；其中反向率需 ≤20%，实测 {pt['wide_opposite_rate']:.1%}。全组极差达标需要 9 组，实测 {pt['group_range_over030']}；限长选优双门需要 6 组，实测 {pt['constrained_both_wide']}。\n"
    txt+='\n正文线索是可复查的文本筛查代理量，无法保证隐含批评全被识别，亦不证明批评属实。两种温度的逐组相对得分、逐题得失、位置效应与 Z 分布见 [主温度](measures-T3.json) 与 [温度 1](measures-T1.json)。[独立复算](independent.json) · [逐请求读数](formal-readouts.json) · [资源账](resource-ledger.json)\n'
    txt+=f"\n原生六档总质量 Z 最小 {s['Z']['min']:.6g}，平均 {s['Z']['mean']:.6g}。公开 / 闭式在双序均严格的对上的同向率分别为 {s['instrument']['public']['strict_alignment']:.1%} 和 {s['instrument']['closed']['strict_alignment']:.1%}。\n"
    txt+="\n| 公开对照 | 对照排对 / 272 | 本接口改对 | 本接口改错 |\n|---|---:|---:|---:|\n"
    for arm,v in b['all'].items():txt+=f"| {arm} | {v['control']} | {v['gained']} | {v['lost']} |\n"
    txt+=f"\n两位代理严格方向一致率 {blind['strict_direction_agreement']:.1%}（{blind['same_strict']}/{blind['both_decisive']}）。模型在该严格共识子集同向 {blind['matched_consensus']}/{blind['strict_consensus']}。一致胜方较长在近等长子集为 {blind['longer_winner']['near']['longer']}/{blind['longer_winner']['near']['n']}，其余为 {blind['longer_winner']['far']['longer']}/{blind['longer_winner']['far']['n']}。原生审读模型标识与会话关闭回执见 [审者来源](reviews/provenance.json)。\n"
    txt+="\n所有 CPU 代码在 [src/](../src/)，完整词元与原生全词表 logits 在 raw/；逐次 GPU UUID、命令、时间见 [资源账](resource-ledger.json)。同 315 对按新选优法重算的单候选参照见 [归档对照](solo-controls.json)。\n"
    if summary['comparison_text_audit']:
        ta=summary['comparison_text_audit']['panels'];audit=ta['ALL'];pa=ta['pool']
        txt+=f"\n### 核对正文复读\n\n在面板 × 自动线索命中/未命中各层按固定哈希抽最多 12 份，工程侧遮去分数后复读 {audit['sample']} 份，其中 {audit['observed_positives']} 份指出了可归属的实质缺点。按各层总体量加权，估计全部输出中占 {audit['estimated_proportion']:.1%}，自产池为 {pa['estimated_proportion']:.1%}（样本 {pa['observed_positives']}/{pa['sample']}）。这是一次编码的抽样估计；仅表扬一方更好计 0，错误指出另一方也可计 1，因此不等同于事实正确率。[抽样、分层与编码](text-audit-summary.json)\n"
    (RUN/'REPORT.md').write_text(txt)
    from closeout import main as closeout
    closeout()
    save(RUN/'progress.json',dict(stage='completed',route=out,utc=utc(),gpu_seconds=res['gpu_seconds']))
if __name__=='__main__':main()
