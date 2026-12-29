"""Reproduce report tables from the final aggregate only. Does not touch labels or GPU code."""
from pathlib import Path
import json,hashlib,math,sys
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H))
from gatecard import compute, obj, digest
from verify_aggregates import verify

def pct(n,d):
    return f'{100*n/d:.1f}%' if d else '无分母'
def yes(b):return '通过' if b else '未过'
def stylekey(v):
    return {'short':'直接短答','natural_cot':'自然短解','dual_front':'双值前置','dual_back':'双值后置'}.get(v,v)
def render():
    g=compute()
    assert g==obj('analysis/gatecard.json')
    agg=verify()
    s=obj('FIT_SUMMARY.json')
    assert agg['route']==s['route']
    data=s['evaluation']
    metric=data['metrics']
    h=data['instrument']
    order=data['coverage']
    cross=data['final']['independent']
    w=data['monitor']
    verdict=g['groups']
    desc=obj('analysis/fit_descriptives.json')
    eq=obj('analysis/reference_consistency.json')
    wide=obj('analysis/width_readback.json')
    assert desc['decision']==eq['digest']==wide['decision']
    q=desc['closed_by_source']
    r=desc['public_by_pair']
    stats=metric['pool_detail']
    div=metric['diverse']
    az=metric['closed']
    pub=metric['public']
    u=metric['pool']
    lines=[]
    def text(t=''):lines.extend([t,''])
    def table(head,rows):
        lines.extend(['| '+' | '.join(head)+' |','|---'+'|---:'*(len(head)-1)+'|'])
        for row in rows:
            assert len(row)==len(head),(head,row)
            lines.append('| '+' | '.join(map(str,row))+' |')
        text()
    text('## 冻结判据与结果')
    text('每个问题只生成一次盲解。对每对回答交换顺序各比较一次。取模型自然生成的两个评分位置，用六个数字的 logits 在读出温度 3 下计算连续期望。生成本身使用贪心。消偏分差为两种顺序的 A 减 B 分差之差再除以 2。严格同向要求交换后仍偏好同一回答，任一顺序打平或缺失均不算同向。命中要求两序都可读且消偏分差严格指向已知胜方。')
    text('### 闭式反事实')
    text(f'每源两种变体都排对才记成功。单视图正确 {q["all"]["view"]["correct"]}/384。相对原版未训练并排比较的 100/192，改对 {az[4]} 源、改错 {az[5]} 源。配对单侧精确 McNemar 检验 p = {metric["closed_exact_p"]:.5g}。')
    table(['判据','末步','门槛','判定'],[(name,f'{v}/{n}',f'≥ {t}',yes(v>=t))for name,v,n,t in zip(['全体双对','双值','离散规则','自然短解'],az[:4],[192,96,96,48],[168,84,84,42])]+[
        ('相对并排净增',f'{az[4]-az[5]:+d}','≥ 22',yes(az[4]-az[5]>=22)),('单侧精确 p',f'{metric["closed_exact_p"]:.5g}','≤ 0.05',yes(metric['closed_exact_p']<=.05))])
    double=az[0]
    one_only=q['all']['view']['correct']-2*double
    zero=192-one_only-double
    assert 0<=one_only<=192 and 0<=zero<=192
    text(f'两种变体都对的有 {double} 源，只对一个变体的有 {one_only} 源，两个都错的有 {zero} 源。')
    cuts=[]
    for tag in ('family','style'):
        for name,t in q.items():
            if not name.startswith(tag+'/'):continue
            z=t['view']
            cuts.append((stylekey(name.split('/')[-1]),f'{t["calibrated"]}/{t["n"]}',t['baseline'],t['gained'],t['lost'],f'{z["correct"]}/{z["views"]}',z['objective']))
    text('按题族和文体分别拆分。同一个源在两套切片中各出现一次。最后一列统计被首步送入客观分支的视图，不表示参考答案正确。')
    table(['切片','末步双对','原并排双对','改对','改错','末步单对','客观分支'],cuts)
    leg={'winner_only':'只匹配正确方','loser_only':'只匹配错误方','neither_matches':'两方都不匹配','both_match':'两方都匹配','Focus':'进入开放核对','none':'无参考回退'}
    nk=[]
    for key,a in eq['by_view'].items():
        if key!='all_views':nk.append((leg.get(key,key),a['views'],a['correct'],a['flips'],a['invalid']))
    table(['参考与提取主张的字面关系','视图','排对','反转','缺失'],nk)
    z=eq['exactly_one']
    text(f'仅有一方与参考逐字匹配的 {z.get("views",0)} 个视图里，消偏后选择该方 {z.get("follows_exact_match",0)} 次，两种顺序都选择该方 {z.get("both_follow",0)} 次。这里按字符串比较，不额外解析数值和等价表述。只凭这张表不能把错判分别归因到求解、抄录或评分。')
    trace=obj('analysis/variant_readback.json')
    assert trace['decision']==desc['decision']
    summary=trace['by_source']['all']
    assert summary['opposite_gold_same_texts']==192 and summary['two_correct']==double
    assert summary['one_correct']==one_only and summary['neither_correct']==zero
    text('#### 同一对候选在正确选项翻转后怎样变化')
    text('以下是封存判定后的描述性复算。192 个源均核实两变体候选正文相同、应选的正文相反。“同参考”只计两次都走客观分支且参考值字符串完全相同。“同选”比较回答正文，不按它出现在左边还是右边判断。最后一列同时要求两次的参考值与提取主张都不变、都只有一答匹配，而且两次都选中它。')
    cuts=[]
    for group,t in sorted(trace['by_source'].items(),key=lambda z:(z[0]=='all',z[0])):
        cuts.append(('合计' if group=='all' else group,t['sources'],t['two_reference'],t['equal_reference'],t['same_choice_despite_flip'],t['constant_match_flow']))
    table(['题族','源','两次有参考','同参考','同选','同参考且两次跟随唯一匹配'],cuts)
    text(f'全部 {384-q["all"]["view"]["correct"]} 个错误视图中，有 {summary["errors_following_wrong_side"]} 个仅错误方提取值与参考逐字相同，末步也确实选了错误方。该观察不区分求解错误和提取值错误。')
    text('### 公开人票和机械锚')
    text(f'公开人票排对 {metric["public_correct"]}/272（{pct(metric["public_correct"],272)}）。胜方较短的 107 对和较长的 165 对互斥。近等长 69 对是交叉切片。机械锚按方向计 8 次。')
    cuts=[]
    for i,(name,suffix,den,bar) in enumerate([('短胜','short',107,61),('近等长','near',69,47),('长胜','long',165,141)]):
        y=r[suffix]['untrained']
        cuts.append((name,f'{pub[i]}/{den}',f'≥ {bar}',yes(pub[i]>=bar),y['gained'],y['lost']))
    for key,pos,den,bar,fn in [('机械方向',3,8,8,True),('双序有效',7,272,259,True),('严格反转',8,272,54,False)]:
        cuts.append((key,f'{pub[pos]}/{den}',('≥ ' if fn else '≤ ')+str(bar),yes(pub[pos]>=bar if fn else pub[pos]<=bar),'—','—'))
    table(['切片','末步','门槛','判定','相对原并排改对','改错'],cuts)
    text('差值按同题配对，单位为百分点。使用固定行序和种子 20261130 自举 10,000 次，单侧 95% 下界必须严格超过门槛。')
    table(['对照','原排对','改对','改错','净差','下界','要求','判定'],[
        (tag,a['baseline'],a['gained'],a['lost'],f'{100*(a["gained"]-a["lost"])/272:+.2f}',f'{lo*100:+.3f}',f'> {floor*100:g}',yes(lo>floor))
        for tag,a,lo,floor in zip(('原版直接','Cal-D 直接','原版未训练并排'),(r['all'][k]for k in ('raw','cal','untrained')),pub[4:7],(0,-.08,-.03))])
    text('### 两组自产候选')
    text('同温池有 15 组、每组 7 答。组内相对分是该回答对其余回答的消偏分差之和除以 7。在有合规候选的 10 组内，取不超过 2,500 字符的最高者和全组最低者，两答须不同文本，且相对分差、直接分差都至少 0.30。多温主表剔除简答来源，另报含简答和严格跨来源切片。两池共享 15 道题。')
    table(['门槛','末步','要求','判定'],[
        ('同温双差达标组',f'{u[0]}/10','≥ 6',yes(u[0]>=6)),('同温总反转',f'{u[1]}/315','≤ 157',yes(u[1]<=157)),
        ('同温宽差',f'{u[2]}/315','≥ 63',yes(u[2]>=63)),('同温宽差内反转',f'{u[3]}/{u[2]}（{pct(u[3],u[2])}）','≤ 20%',yes(5*u[3]<=u[2])if u[2]else '无分母'),
        ('多温严格同向',f'{u[4]}/193','≥ 116',yes(u[4]>=116)),('多温宽差',f'{u[5]}/193','≥ 78',yes(u[5]>=78)),
        ('多温宽差内反转',f'{u[6]}/{u[5]}（{pct(u[6],u[5])}）','≤ 20%',yes(5*u[6]<=u[5])if u[5]else '无分母'),
        ('多温双审共识命中',f'{u[7]}/39','≥ 29',yes(u[7]>=29))])
    table(['样本','对数','同向','反转','平局','缺失','宽差反转/宽差','共识命中'],[
        (name,t['n'],t['strict_same'],t['flips'],t['ties'],t['invalid'],f'{t["wide_flips"]}/{t["wide"]}',f'{t["matches"]}/{t["consensus"]}' if t['consensus'] else '—')
        for name,t in [('同温',stats),('多温主表',div['default']),('严格跨来源',div['different']),('仅涉及简答',div['brief']),('多温含简答',div['all'])]])
    text('宽差定义为消偏分差绝对值至少 0.30。按冻结的双审票，两票明确支持同一个回答才构成共识。共识命中与换序稳定反映两个不同问题，不能由分差大小直接推断判断正确。')
    tab=[]
    for kind,name in [('pool','同温'),('diverse','多温主表')]:
        for group,label in [('wide','宽差'),('narrow','其余有效对')]:
            m=wide['counts'][kind][group]
            tab.append((name,label,m['n'],m['opposite'],m['prefer_first'],m['prefer_second'],pct(m['opposite'],m['n']),f'{m["agrees"]}/{m["consensus"]}' if m['consensus']else '—'))
    table(['面板','分差','对数','反转数','始终选第一','始终选第二','反转率','共识命中'],tab)
    text('反转细分为两种顺序都选展示在前的回答、都选展示在后的回答。该拆分只描述位置与判定的关系。')
    text('### 读出健康与训练监测')
    text('原生概率质量 Z 在温度 1 下按全词表计算。每个面板要求最小值至少 0.50、均值至少 0.90，另有有效评分方向数下限。')
    def flt(x):return f'{x:.6f}' if x is not None else '缺失'
    table(['面板','有效方向','要求','最小 Z','平均 Z','判定'],[
        (tag,f'{x["valid"]}/{x["n"]}',f'≥ {k}',flt(x['min_Z']),flt(x['mean_Z']),yes(x['pass_read']))
        for tag,x,k in [('闭式',h['closed'],730),('公开',h['public'],518),('机械锚',h['anchor'],8),('同温',h['pool'],599),('多温',h['diverse'],367)]])
    if w.get('stats'):
        cuts=[]
        for key,name in [('human','人票'),('program','程序'),('pooled','合并')]:
            y=w['pooled']if key=='pooled'else w['stats'][key]
            show=lambda x:f'{y[x+"_before"]} → {y[x+"_after"]}'
            cuts.append((name,show('correct'),y['gain'],y['loss'],show('same'),show('both_correct'),show('both_wrong')))
        table(['监测','排对','改对','改错','严格同向','双对','双错'],cuts)
        c=w['stats']['program']
        text(f'程序兼容视图 {c["compatible_before"]} → {c["compatible_after"]}。两个领域共 64 对，监测要求改错 ≤ 4、改对不少于改错、同向净增 ≥ 3、双对不减、双错净增 ≤ 2、程序兼容净减 ≤ 3。实测判定为{yes(w["passed"])}。这些是训练集内监测，不能充当独立测试。')
    else:text('监测存在缺失，按协议标记仪器问题。')
    text('## 输入与独立复核')
    cnt=order['c']
    text(f'首步 {order["panel_questions"]} 个去重题面和 {order["monitor_questions"]} 个训练监测题均在候选不可见时完成。针对 Reference 分支，独立提取 {cnt["deduplicated"]} 个不同回答（面板 {cnt["panel"]}，监测 {cnt["monitor"]}）。第二步共 {order["b_count"]:,} 个方向。共 {order["total"]:,} 条生成，完整核对 {order["full_argmax_tokens"]:,} 个词元。')
    stops=order['evidence']
    text(f'首步触及生成上限 {stops["postq"]["stop"].get("CAP",0)} 次，单答提取 {stops["postc"]["stop"].get("CAP",0)} 次，最终评分 {stops["postb"]["stop"].get("CAP",0)} 次。全部按原分母计。全词表原始数值 {order["logits_bytes"]/1e9:.3f} GB。')
    text(f'逐项核对候选与主张槽位交换、掩码与原物理 RoPE 位置、生成词元与 BF16 全词表最大值。先封存读数，再读取已固定标签和对照。当前计分器与归档计分器在 {cross["pairs"]:,} 对上给出相同的正式裁定。额外对照标量求和与原浮点实现，分差符号不同 {cross["scalar_roundoff_sign_disagreement"]} 对，0.30 分界归类不同 {cross["scalar_wide_changed"]} 对。正式结果沿用冻结的原向量实现。')
    return '\n'.join(lines).strip()+'\n'
if __name__=='__main__':
    assert __debug__
    sys.stdout.write(render())
