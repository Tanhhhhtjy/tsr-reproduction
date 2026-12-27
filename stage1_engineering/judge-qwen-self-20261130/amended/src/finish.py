import sys,time,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def final():
    stat=read(F/'verification/amended-static.json');raw=read(F/'verification/raw-verification.json');ind=read(F/'verification/independent-route.json')
    metrics=read(F/'metrics/all-arms.json');paired=read(F/'metrics/public-paired.json')
    resolution=read(F/'route.json');res=resolution['route'];ledger=read(F/'resource-ledger.json')
    assert raw['verified'] and ind['verified'] and res==ind['route'] and ledger['conservative_total_seconds']<=5400
    assert all(l['rc']==0 or l['end'] for l in ledger['leases']) and all(l['end'] for l in ledger['leases'])
    j=sum(v['all_judges'] for v in raw['models'].values());nraw=j+sum(7*v['generation_batches'] for v in raw['models'].values())
    assert nraw==stat['expected_sequences']
    put(F/'summary.json',dict(status='COMPLETE',protocol=PIN,safety_amendment=AM,route=res,original_public_rows=290,retained_public_rows=stat['retained'],exclusions=stat['excluded'],screen_flagged=stat['flagged'],total_sequences=nraw,unique_judges=j-14,judge_technical_repeats=14,generation_unique=112,generation_technical_repeats=7,arms=metrics,paired=paired,decision=resolution,resource=dict(seconds=ledger['conservative_total_seconds'],hours=ledger['conservative_total_seconds']/3600,hard_limit_hours=1.5,api_calls=0,api_usd=0,training_steps=0),independently_verified=True,quality_labels_self=0,followup_launched=False))
    out=['# Qwen 自评探针安全修订版','',f'**冻结路由为 `{res}`。** '+P['routing'][res]+'。','',
         f'公开集原有 290 对，逐项裁定 {stat["flagged"]} 个标记，排除 {stat["excluded"]} 对。本次 B0 和 Qwen 共用其余 {stat["retained"]} 对。机械、读出覆盖、长短分层和 D/S 选择均使用原绝对门槛。近等长与长短分层重叠。','',
         '| 接口 | 有效公开方向 | 机械正确 | 公开正确 | 短胜正确 | 近等长正确 | 长胜正确 | 严格区分 |','|---|---:|---:|---:|---:|---:|---:|---:|']
    def ratio(x):return str(x['correct'])+'/'+str(x['n'])
    for n,v in metrics.items():
        p=v['public'];c=v['readability']['public'];out.append('| '+' | '.join([n,str(c['valid'])+'/'+str(c['n']),ratio(v['mechanical']),*[ratio(p[k]) for k in ('all','short','near','long')],str(p['all']['strict'])+'/'+str(p['all']['n'])])+' |')
    out+=['','| Qwen 接口 | 自产有效方向 | 最低组覆盖 | 自产合法组 | 合法且跨度 ≥0.10 | 仪器门 | 公开门 | 池门 |','|---|---:|---:|---:|---:|---|---|---|']
    for n in ['Qwen-D','Qwen-S']:
        x=metrics[n];c=x['readability']['pool'];y=x['pool'];f=x['gate_flags'];gs=read(F/'metrics'/(n+'-pool.json'))['groups']
        out.append('| '+' | '.join([n,str(c['valid'])+'/112',str(min(z['observed'] for z in gs))+'/7',str(y['legal'])+'/16',str(y['spread_group'])+'/16',*['通过' if f[k] else '未过' for k in ('instrument','public','pool')]])+' |')
    g=paired['Qwen-S_minus_Qwen-D']['all'];delta=g['gain'];ci=g['paired_bootstrap95']
    out+=['','；'.join(name+' 未通过'+ '、'.join(label for label,key,minimum in [('机械','mechanical_ok',4),('短胜','short_ok',65),('近等长','near_ok',49),('长胜','long_ok',146),('严格区分','public_nontie_pairs',232)] if metrics[name]['gate_inputs'][key]<minimum) for name in ('Qwen-D','Qwen-S') if not metrics[name]['gate_flags']['public'])+'。',
          f'自产池中，D 有 {metrics["Qwen-D"]["pool"]["exits"].get("all_max_overcap",0)} 组、S 有 {metrics["Qwen-S"]["pool"]["exits"].get("all_max_overcap",0)} 组的最高分候选全部超过 2,500 字符。两臂形成合法偏好对所需的门槛均为 12/16 组，且至少 8/16 组的合法分差须达到 0.10。']
    out+=['',f'S 对 D 在同一公开题上的净正确数为 {g["net"]:+d}，配对准确率差 {delta:+.2%}，按题 bootstrap 95% 区间 [{ci[0]:+.2%}, {ci[1]:+.2%}]。S 替代 D 的比较仅在双臂全过时参与选择。','',
          '自产 16 题每题 7 个开放答案，完整保留空答、超长、同分和截断。该池没有直接人票，仅测量选对产率与分数跨度。','',
          f'完整包共 {nraw} 条序列。独立 CPU 从原生 token、全词表张量和原票复算，重复读数一致。累计 {ledger["conservative_total_seconds"]/3600:.4f} A800 卡时，外部 API 0 次，费用 $0。','',
          '[安全裁定](audit/frozen-dispositions.json) · [独立清单核对](verification/amended-static.json) · [原始回执](raw/) · [完整指标与配对区间](summary.json) · [逐题及逐槽证据](metrics/) · [张量复算](verification/raw-verification.json) · [独立路由](verification/independent-route.json) · [资源账本](resource-ledger.json)']
    (F/'REPORT.md').write_text('\n'.join(out)+'\n')
    put(F/'progress.json',dict(stage='completed',route=res,verified_sequences=nraw,api_usd=0,device_seconds=ledger['conservative_total_seconds'],time=time.time()))
    put(F/'live-resource.json',dict(epoch=time.time(),seconds_debited_through_now=ledger['conservative_total_seconds'],hard_remaining_s=5400-ledger['conservative_total_seconds'],active_uuid=None,stage='released_verified',training=0,external_api=0))
    files={}
    for sub in ('audit','src','inputs','raw','verification','metrics','leases','logs'):
        for p in sorted((F/sub).rglob('*')):
            if p.is_file() and p.suffix not in ('.lock','.tmp'):files[str(p.relative_to(F))]=sha(p)
    for name in ('route.json','resource-ledger.json','summary.json','REPORT.md','progress.json','live-resource.json'):files[name]=sha(F/name)
    put(F/'evidence-index.json',dict(protocol=PIN,amendment=AM,sha256=files))
if __name__=='__main__':final()
