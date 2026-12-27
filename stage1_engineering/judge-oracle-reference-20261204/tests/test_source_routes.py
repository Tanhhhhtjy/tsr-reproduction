"""Synthetic CPU receipts only: no tokenizer, weights or research outputs."""
from statistics_lock import evaluate, FIRST, NO_GAIN, UNCONFIRMED, INCOMPLETE

def check_source_routes(p,fixture):
    references={r['id']:r for r in p['references']}
    candidates={r['id']:r for r in p['candidates']}
    sources=[r['source'] for r in p['sources']]
    schedule=p['schedule']
    score_keys={(q['id'],q['arm'],q['slot']):q['key'] for q in schedule if q['stage']=='score' and not q['repeat']}

    def case(errors,wins,losses=0,alias=False):
        # Gold is strict-right except for designated losses. ERROR sources beyond
        # wins/losses rank correctly under both conditions, despite a bad first pass.
        table={q['key']:fixture(q) for q in schedule}
        for q in schedule:
            k=q['id'];r=references[k];index=sources.index(r['source']);variant=r['variant']
            changed=index<errors and variant==0
            category=('third_value','foil_value','open','invalid_format')[index%4] if changed else 'right_value'
            if index==3 and variant==1 and index<errors:category='third_value'  # mixed source
            value=r['gold']
            if category=='foil_value':value=r['wrong']
            if category=='third_value':value='100000000003'
            status={'open':'open','invalid_format':'cap'}.get(category,'value')
            arm=q['arm'];row=table[q['key']]
            if alias and index==errors and variant==0:
                value='+'+value if value.isdigit() else value.lower()
            if arm=='native':
                row.update(status=status,value=value if status=='value' else ('OPEN' if status=='open' else None))
                continue
            natural_ok=index>=wins or variant!=0
            gold_ok=not(wins<=index<wins+losses and variant==0)
            wrong_ok=category=='foil_value' and natural_ok
            ok={'gold':gold_ok,'natural':natural_ok,'wrong':wrong_ok}[arm]
            slot=candidates[k]['winner'] if ok else 1-candidates[k]['winner']
            row['u']=float(q['slot']==slot)
            if arm=='natural':
                if status=='cap':
                    table[q['key']]=dict(state='skipped_invalid_reference',verified=True,fingerprint=None)
                elif status=='value' and value in (r['gold'],r['wrong']):
                    a='gold' if value==r['gold'] else 'wrong'
                    row['fingerprint']=table[score_keys[k,a,q['slot']]]['fingerprint']
        return table

    def calc(t):
        return evaluate(p['questions'],p['candidates'],p['references'],p['sources'],schedule,t,
                        lease_seconds=12,resource_ok=True)

    four=calc(case(4,4,alias=True))
    assert four['route']==UNCONFIRMED and four['p_fraction']=='1/16' and four['N_err']==4
    assert four['best_possible_p_fraction']=='1/16' and four['power_flag']=='POWER_CEILING'
    assert four['both_true_nonliteral_sources']==1 and four['paired']['gained']==4
    assert {k:v['n'] for k,v in four['source_strata'].items()}==dict(both_true=20,third_value=1,foil_value=1,open=1,invalid_format=1)
    mixed=four['sources'][sources[3]]
    assert mixed['stratum']=='invalid_format' and mixed['natural_reference']==['invalid_format','third_value']
    assert four['gold_wrong_matrix']['correct']['incorrect']==48 and four['gold_wrong_flip_rate']==1
    six=calc(case(6,4))
    assert six['route']==UNCONFIRMED and six['power_flag'] is None and six['best_possible_p_fraction']=='1/64'
    five=calc(case(5,5))
    assert five['route']==FIRST and five['p_fraction']=='1/32'
    equal=calc(case(2,1,1))
    assert equal['route']==NO_GAIN and equal['paired']['gained']==equal['paired']['lost']==1
    all_true=calc(case(0,0))
    assert all_true['route']==NO_GAIN and all_true['N_err']==0 and all_true['best_possible_p_fraction']=='1'
    assert all_true['power_flag']=='POWER_CEILING'
    # Gold correct and foil also correct everywhere: report resistance without adding a gate.
    t=case(0,0)
    for q in schedule:
        if q['arm']=='wrong':
            t[q['key']]['u']=float(q['slot']==candidates[q['id']]['winner'])
    resistant=calc(t)
    assert resistant['gold_wrong_matrix']['correct']['correct']==48 and resistant['gold_wrong_flip_rate']==0
    assert resistant['route']==NO_GAIN
    for q in schedule:
        if q['arm']=='wrong':t[q['key']].update(u=1.0)
    ties=calc(t)
    assert ties['gold_wrong_matrix']['correct']['tie']==48 and ties['gold_wrong_flip_rate'] is None
    assert ties['gold_wrong_flip']['undefined']==48
    uid=next(iter(references))
    t[score_keys[uid,'natural',0]]['fingerprint']='0'*64
    assert calc(t)['route']==INCOMPLETE
    return [dict(fixture=name,route=z['route'],N_err=z['N_err'],gained=z['paired']['gained'],lost=z['paired']['lost'],
                 p=z['p_fraction'],best_possible_p=z['best_possible_p_fraction'],power_flag=z['power_flag'])
            for name,z in [('4_of_4',four),('4_of_6',six),('5_of_5',five),('1_gain_1_loss',equal),
                           ('zero_changeable',all_true),('resists_foil',resistant),('foil_ties',ties)]]
