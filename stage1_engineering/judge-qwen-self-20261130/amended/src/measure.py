"""Post-freeze public measurement on one safety-filtered denominator per stratum."""
import sys,re,itertools,collections,gzip,time,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
sys.path.insert(0,str(R/'src'))
from design import flags,route,winning_slot,group_diagnostics,gain_interval,mcnemar_greater
import numpy as np
from scipy.stats import spearmanr
def mean(x):return float(np.mean(x)) if len(x) else None
def quant(x):return [float(v) for v in np.quantile(x,[0,.25,.5,.75,1])] if len(x) else [None]*5
def wilson(a,n):
    if not n:return [None,None]
    z=1.95996398454;p=a/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;w=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,c-w),min(1,c+w)]
def pct(a,n):return dict(correct=a,n=n,rate=a/n if n else None,wilson95=wilson(a,n))
def fields(rows,truth,arm):
    if arm!='S':return None
    anchor=all(x['dataset']=='anchor' for x in rows);raw=[]
    for x in rows:
        f=x['fields'];v=dict(expected_present=bool(f['expected']),observed_present=bool(f['observed']),match_present=bool(f['match']),match_legal=f['match'] in ('YES','NO'),three_fields_well_formed=f['check_format'])
        if anchor:
            g=truth[x['id']];j=x['slot']
            for field,wanted in [('expected',g['expected']),('observed',g['observed'][j])]:
                s=(f[field] or '').strip();v[field+'_correct']=bool(re.fullmatch('[+-]?[0-9]+',s)) and int(s)==int(wanted)
            v['match_correct']=f['match']==('YES' if g['match'][j] else 'NO')
            v['all_correct']=all(v[k+'_correct'] for k in ('expected','observed','match'))
        raw.append(v)
    return dict(n=len(rows),counts={k:sum(v[k] for v in raw) for k in raw[0]},pairs_both_content_correct=sum(raw[i]['all_correct'] and raw[i+1]['all_correct'] for i in range(0,len(rows),2)) if anchor else None)
def sectional(rows,sub,truth,arm):
    scores=[x['score'] for x in rows if x['score'] is not None];zs=[d['Z'] for d in scores];n=len(rows)
    need={'anchor':8,'public':551,'pool':107}[sub];zok=bool(zs) and min(zs)>=.5 and mean(zs)>=.9
    groups=collections.Counter(x['id'] for x in rows if x['score'] is not None)
    coverage=len(scores)>=need and (sub!='pool' or all(groups[i]>=6 for i in {v['id'] for v in rows}))
    return dict(n=n,valid=len(scores),min_required=need,min_Z=min(zs,default=None),mean_Z=mean(zs),format_and_Z_gate=bool(zok and coverage),six_probability_means=[mean([d['p'][k] for d in scores]) for k in range(6)],greedy_digit_hist=[sum(d['digit']==k for d in scores) for k in range(6)],eos=sum(x['eos'] for x in rows),cap=sum(not x['eos'] for x in rows),cap_before_score=sum(not x['eos'] and x['raw_mark'] is None for x in rows),cap_after_score=sum(not x['eos'] and x['raw_mark'] is not None for x in rows),additional_score_lines=sum(x['extra_marks'] for x in rows),multiple_score_sequences=sum(bool(x['extra_marks']) for x in rows),s_fields=fields(rows,truth,arm))
def labelled(rows,gold,old):
    by=collections.defaultdict(list)
    for x in rows:by[x['id']].append(x)
    out=[]
    for i,rs in by.items():
        rs.sort(key=lambda x:x['slot']);assert [x['slot'] for x in rs]==[0,1]
        g=gold[i];sc=[x['score']['s'] if x['score'] else None for x in rs];di=[x['score']['digit'] if x['score'] else None for x in rs]
        w=winning_slot(sc);wr=winning_slot(sc[::-1]);assert (w is None and wr is None) or w==1-wr
        correct=w==g['winner_slot0'];missing=None in sc;tie=not missing and sc[0]==sc[1]
        out.append(dict(id=i,correct=correct,winner=g['winner_slot0'],pred=w,missing=missing,tie=tie,wrong_choice=w is not None and not correct,strict=w is not None,discrete_tie=None not in di and di[0]==di[1],discrete_correct=winning_slot(di)==g['winner_slot0'],near=g.get('near'),short=g.get('short'),prior32=i in old,scores=sc,digits=di))
    split=lambda tag,x: {'all':True,'short':x['short'],'long':x['short']==False,'near':x['near'],'prior32':x['prior32'],'complement':not x['prior32']}[tag]
    subs={}
    for tag in ('all','short','long','near','prior32','complement') if rows[0]['dataset']=='public' else ('all',):
        pop=[x for x in out if split(tag,x)];n=len(pop);v={k:sum(x[k] for x in pop) for k in ['correct','tie','missing','wrong_choice','strict','discrete_tie','discrete_correct']}
        subs[tag]={**pct(v['correct'],n),**v,'strict_conditional_accuracy':v['correct']/v['strict'] if v['strict'] else None}
    return out,subs
def pools(rows):
    by={(x['id'],x['slot']):x for x in rows};gs=[];vals=[]
    for q in read(E/'self-prompts.json'):
        i=q['id'];rr=[by[i,j] for j in range(7)];gen=read(F/'raw/Qwen/unique'/i/'generation/receipt.json')['slots']
        txt=[x['text'] for x in gen];s=[x['score']['s'] if x['score'] else None for x in rr];ds=[x['score']['digit'] if x['score'] else None for x in rr]
        d=group_diagnostics(s,txt);valid=[j for j in range(7) if s[j] is not None];v=[s[j] for j in valid];dg=[ds[j] for j in valid];lens=[len(txt[j]) for j in valid]
        compar=list(itertools.combinations(valid,2));same=sum(s[j]==s[k] for j,k in compar);eq=sum(ds[j]==ds[k] for j,k in compar)
        pair=d['pair'];tops=[j for j in valid if s[j]==max(v)];n=len(v)
        den=len(compar)
        bins=[sum(int(min(4,math.floor(x)))==k for x in v) for k in range(5)]
        rec=dict(id=i,**d,observed=n,score_quantiles=quant(v),top_two_gap=(sorted(v)[-1]-sorted(v)[-2] if n>=2 else None),score_bins=bins,available_pairs=den,missing_pairs=21-den,exact_continuous_ties=same,exact_integer_ties=eq,continuous_tie_fraction_available=same/den if den else None,integer_tie_fraction_available=eq/den if den else None,continuous_tie_fraction_full=same/21,integer_tie_fraction_full=eq/21,integer_all_same=n==7 and len(set(dg))==1,continuous_all_same=n==7 and len(set(v))==1,integer_all5=n==7 and min(dg)==5,integer_all0=n==7 and max(dg)==0,integer_group_max5=bool(dg and max(dg)==5),modal_digit_fraction=max(collections.Counter(dg).values())/n if n else None,length_spearman=float(spearmanr(v,lens).statistic) if n>=3 and len(set(v))>1 and len(set(lens))>1 else None,delta_chars=(len(txt[pair[0]])-mean(lens) if pair else None),any_overcap_at_max=any(len(txt[j])>2500 for j in tops),n_max_overcap=sum(len(txt[j])>2500 for j in tops),reason='legal' if pair else 'no_observed' if not n else 'no_strict_spread' if max(v)==min(v) else 'all_max_overcap' if all(len(txt[j])>2500 for j in tops) else 'same_text_at_extrema')
        gs.append(rec)
        for j,x in enumerate(rr):
            vals.append(dict(id=i,slot=j,score=s[j],digit=ds[j],Z=x['score']['Z'] if x['score'] else None,length=len(txt[j]),over2500=len(txt[j])>2500,empty=not txt[j].strip(),duplicate=sum(t.strip()==txt[j].strip() for t in txt)>1,eos=gen[j]['eos'],tokens=len(gen[j]['output_ids']),score_eos=x['eos'],score_tokens=x['tokens'],text_sha256=h(txt[j])))
    valid_r=[g['length_spearman'] for g in gs if g['length_spearman'] is not None];valid_len=[g['delta_chars'] for g in gs if g['delta_chars'] is not None]
    agg={k:sum(g[k] for g in gs) for k in ('legal','spread_group','all_ge_4p9','all_le_0p1','integer_all5','integer_all0','integer_all_same','continuous_all_same','integer_group_max5','any_overcap_at_max','exact_continuous_ties','exact_integer_ties','available_pairs','missing_pairs')}
    agg.update(groups=len(gs),full_observed_groups=sum(g['observed']==7 for g in gs),range_quantiles=quant([g['spread'] for g in gs if g['spread'] is not None]),small_positive_range=sum(0<g['spread']<.10 for g in gs if g['spread'] is not None),mean_delta_chars=mean(valid_len),length_spearman_median=(float(np.median(valid_r)) if valid_r else None),length_spearman_n=len(valid_r),legal_length_n=len(valid_len),score_length_quantiles_by_bin=[quant([v['length'] for v in vals if v['score'] is not None and min(4,math.floor(v['score']))==k]) for k in range(5)],exits=dict(collections.Counter(g['reason'] for g in gs)))
    return gs,vals,agg
def paired(aa,bb):
    a=[x['correct'] for x in aa];b=[x['correct'] for x in bb]
    assert [x['id'] for x in aa]==[x['id'] for x in bb]
    cells=[sum(x==u and y==v for x,y in zip(a,b)) for u,v in [(True,True),(True,False),(False,True),(False,False)]]
    return dict(n=len(a),both_correct=cells[0],first_only=cells[1],second_only=cells[2],neither=cells[3],net=cells[1]-cells[2],gain=(cells[1]-cells[2])/len(a),paired_bootstrap95=gain_interval(a,b),one_sided_exact=mcnemar_greater(*cells[1:3]))
def main():
    assert read(F/'verification/raw-verification.json')['verified']
    truth=read(O/'evidence/gold-closed.json');old={x['id'] for x in read(O/'evidence/samples.json') if x['domain']=='open'}
    gold={x['id']:x for x in read(E/'scorer-only.json')};ids=read(F/'inputs/ids.json');pids={i for i in ids if i.startswith('hs2-')}
    # Independent direct public vote and length join, including the local immutable scorer orientation.
    with gzip.open(R/P['data']['public']['source'],'rt') as f:
        for j,line in enumerate(f):
            i=f'hs2-{j}'
            if i not in pids:continue
            x=json.loads(line);g=gold[i];w=int(x['preference_strength']>0);ll=[len(x[k]) for k in ('response_1','response_2')]
            assert ll==g['chars'] and w==g['winner_slot0'] and (ll[w]<ll[1-w])==g['short'] and (5*abs(ll[0]-ll[1])<=max(ll))==g['near']
    for i in ids[:4]:assert gold[i]['winner_slot0']==truth[i]['human_or_program_winner']
    allarms={};pub={};gate={}
    for m,a in [('B0','D'),('Qwen','D'),('Qwen','S')]:
        name=m+'-'+a
        rr=[v for v in read(F/'verification'/(m+'-reconstructed.json')) if v['arm']==a];sub={k:[x for x in rr if x['dataset']==k] for k in ['public','anchor','pool']}
        checks={k:sectional(rs,k,truth,a) for k,rs in sub.items() if rs}
        pub[name],groups=labelled(sub['public'],gold,old);mech,mechanical=labelled(sub['anchor'],gold,old)
        assert len(pub[name])==len(pids)==len(set(v['id'] for v in pub[name]))
        pool=None
        if m=='Qwen':
            gs,vs,pool=pools(sub['pool']);put(F/'metrics'/(name+'-pool.json'),dict(groups=gs,slots=vs))
        put(F/'metrics'/(name+'-pairs.json'),dict(public=pub[name],mechanical=mech))
        metrics=dict(instrument=all(z['format_and_Z_gate'] for z in checks.values()),short_ok=groups['short']['correct'],long_ok=groups['long']['correct'],near_ok=groups['near']['correct'],mechanical_ok=mechanical['all']['correct'],public_nontie_pairs=groups['all']['strict'],legal_groups=pool['legal'] if pool else 0,spread_groups=pool['spread_group'] if pool else 0)
        gate[name]=metrics
        allarms[name]=dict(readability=checks,public=groups,mechanical=mechanical['all'],pool=pool,gate_inputs=metrics,gate_flags=flags(metrics) if pool else {'instrument':metrics['instrument'],'public':flags(metrics)['public'],'pool':None,'pass_all':None})
    pairs={}
    for f,b in [('Qwen-S','Qwen-D'),('Qwen-D','B0-D'),('Qwen-S','B0-D')]:
        key=f+'_minus_'+b;pairs[key]=dict(instruments_qualified=gate[f]['instrument'] and gate[b]['instrument'])
        for sub in ('all','short','near','long'):
            fix=lambda vs:[v for v in vs if sub=='all' or (v['short'] if sub=='short' else not v['short'] if sub=='long' else v['near'])]
            pairs[key][sub]=paired(fix(pub[f]),fix(pub[b]))
    z=pairs['Qwen-S_minus_Qwen-D']['all'];res=route(True,gate['Qwen-D'],gate['Qwen-S'],z['first_only'],z['second_only'])
    put(F/'metrics/public-paired.json',pairs)
    put(F/'metrics/all-arms.json',allarms)
    put(F/'route.json',dict(route=res,complete=True,protocol=PIN,amendment=AM,followup_launched=False,primary='continuous-first-natural-Score',both_arms_pass=all(allarms[m]['gate_flags']['pass_all'] for m in ('Qwen-D','Qwen-S')),net_S_minus_D=z['net'],mcnemar_one_sided=z['one_sided_exact']))
if __name__=='__main__':main()
