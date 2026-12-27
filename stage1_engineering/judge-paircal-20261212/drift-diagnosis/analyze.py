"""CPU-only secondary analysis of frozen drift receipts. No new scoring requests."""
from decode import *
import csv,html,collections
from collections import Counter,defaultdict

def side(a):return 'A' if a>0 else ('B' if a<0 else '=')
def other(a):return {'A':'B','B':'A','X':'X','?':'?','=':'='}[a]
def distribution(x):
    return dict(n=len(x),avg=float(np.mean(x)),median=float(np.median(x)),p90=float(np.quantile(x,.90))) if x else dict(n=0)
def trans(records,a,b):
    return {k:sum((x[a],x[b])==v for x in records) for k,v in {'stay_correct':(True,True),'gain':(False,True),'loss':(True,False),'stay_incorrect':(False,False)}.items()}
def auc(x,key,feature='ratio'):
    # Higher distance predicts positive flag. Ties get half credit.
    pos=[z[feature] for z in x if z[key]]; neg=[z[feature] for z in x if not z[key]]
    return sum((a>b)+.5*(a==b) for a in pos for b in neg)/len(pos)/len(neg) if pos and neg else None
def diag(x,key):
    return dict(tp=sum(z['large'] and z[key] for z in x),fp=sum(z['large'] and not z[key] for z in x),
        fn=sum(not z['large'] and z[key] for z in x),tn=sum(not z['large'] and not z[key] for z in x),
        yes=distribution([z['ratio'] for z in x if z[key]]),no=distribution([z['ratio'] for z in x if not z[key]]),auc=auc(x,key))
def group(x):
    res=dict(n=len(x),pairs=len(set(a['pair'] for a in x)),ratio=distribution([z['ratio'] for z in x]))
    for field in ('b_ok','f_ok','a_ok','s_ok0','s_ok1','b_agree','a_agree','s_agree0','s_agree1','diff0','flip','a_conflict','b_conflict',
                  'weak_fixed','digit_change','score_winner_changed','online_error','loss','gain','semantic_loss','semantic_gain','semantic_unresolved','semantic_unknown_old','equal_digit_after'):
        res[field]=sum(z[field] for z in x)
    res['transition']=trans(x,'b_ok','a_ok')
    res['fixed_transition']=trans(x,'f_ok','a_ok')
    res['text_transition']=trans([z for z in x if z['old']!='?'],'s_ok0','s_ok1')
    return res
def pairgroup(g):
    d={'n':len(g)}
    for k in ('b_agree','a_agree','s_agree0','s_agree1','b_debiased','a_debiased','f_debiased','b_both','a_both','b_both_wrong','a_both_wrong'):
        d[k]=sum(x[k] for x in g)
    d['debiased_transfer']=trans(g,'b_debiased','a_debiased')
    d['order_agreement_transfer']=trans(g,'b_agree','a_agree')
    d['max_edit_auc_predicts_disagreement']=auc(g,'disagree','max_edit')
    return d
def cinterval(rows):
    # Conditional descriptive uncertainty. Preserve each AB/BA pair in resampling and 16/16 composition.
    rng=np.random.default_rng(20261213); B=10000
    domains=sorted(set(r['kind'] for r in rows))
    pairs={dom:sorted({r['pair'] for r in rows if r['kind']==dom}) for dom in domains}
    boot={dom:rng.integers(0,len(g),(B,len(g))) for dom,g in pairs.items()}
    def table(group,k):
        return [sum(row[k] and row['large']==flag for row in group) for flag in [True,False]]
    result={}
    for k in ('a_ok','a_agree','s_ok1','flip','loss'):
        cells=np.zeros((B,4),int)
        for dom,ps in pairs.items():
            arr=[]
            for p in ps:
                g=[r for r in rows if r['pair']==p]
                arr.append(table(g,k)+[sum(x['large']==flag for x in g) for flag in (True,False)])
            cells+=np.asarray(arr)[boot[dom]].sum(axis=1)
        sel=(cells[:,2:]!=0).all(axis=1)
        ci=cells[sel,:2]/cells[sel,2:]
        diffs=ci[:,0]-ci[:,1]
        vals=[np.mean([x[k] for x in rows if x['large']==v]) for v in [True,False]]
        result[k]=dict(delta=float(vals[0]-vals[1]),ci=np.quantile(diffs,[.025,.975]).tolist(),valid=len(diffs))
    return result
def compute():
    notes={x['case']:x for x in csv.DictReader((D/'annotations.tsv').open(),delimiter='\t')}
    rows=raw()
    assert len(notes)==len(rows)==64 and {x['case'] for x in rows}==set(notes)
    first64=defaultdict(list); bindings=defaultdict(list)
    for b in schedule['schedule']:
        for e in b['terms']:
            if b['step']<=64:first64[e['key']].append(b['step'])
            bindings[e['key']].append(b['step'])
    history={}; exposed=[];kl_hits=[]
    def pinned(name):
        f=P.parent/name
        assert file(f)==read(P/'protocol.json')['pins']['engineering/'+name]
        return read(f)
    humans={f"{t['position']:04d}":t for b in pinned('judge-score-cal-20261208/safety-revision-2/schedule-mask.json') for t in b['human'] if t['safety_allowed']}
    programs={z['id']:z for z in pinned('judge-verify-cal-20261207/data/train-pairs.json')}
    sources={z['id']:z for s in pinned('judge-verify-cal-20261207/data/train-sources.json') for z in s['rows']}
    for i in range(1,65):
        z=read(S/'drift/rows'/('%04d.json'%i))
        history[i]=[t['key'] for t in z['terms']]
    limits=read(S/'witness/result.json')['detail']['limits']['T3']
    for r in rows:
        k=r['key']; ref=r['target']; note=notes[r['case']]; r.update(note)
        pair_id,order=k.rsplit('/',1)
        label=(programs if r['kind']=='program' else humans)[pair_id]
        assert ref=='AB'[label['winner_slot'] ^ int(order=='BA')]
        if r['kind']=='program':
            source=sources[pair_id]
            assert str(source['value'])==str(r['gold']) and source['slot']==label['winner_slot']
            q,left,right=inputs(k)
            assert [left,right]==(source['slots'] if order=='AB' else source['slots'][::-1]) and q==source['question']
            r['family']=label['family']
            r['program_input']=dict(question=q,A=left,B=right)
        g=r['order']; orig=r['before'];live=r['online']; base=orig['u'];new=live['u'];fx=r['fixed']
        for nm,vals in [('b',base),('f',fx),('a',new)]:
            r[nm+'_gap']=vals[0]-vals[1]; r[nm+'_pick']=side(r[nm+'_gap'])
            r[nm+'_ok']=r[nm+'_pick']==ref
        r['weak_fixed']=abs(r['f_gap'])<=limits[0]
        r['diff0']=r['b_pick']!=r['a_pick']
        r['flip']=r['f_gap']*r['a_gap']<0
        r['digit_change']=orig['score'][0]!=live['score'][0]
        r['fixed_argmax']=[s['top']-15 for s in fixed[k]]
        r['score_winner_changed']=r['b_pick']!=r['f_pick']
        r['equal_digit_after']=live['score'][0]==live['score'][1]
        r['online_error']=not r['a_ok']
        r['loss']=r['b_ok'] and not r['a_ok'];r['gain']=not r['b_ok'] and r['a_ok']
        r['s_ok0']=r['old']==ref;r['s_ok1']=r['live']==ref
        r['b_conflict']=r['old']!=r['b_pick']
        r['a_conflict']=r['live']!=r['a_pick']
        r['semantic_loss']=r['s_ok0'] and not r['s_ok1']
        r['semantic_gain']=r['old']!='?' and not r['s_ok0'] and r['s_ok1']
        r['semantic_unresolved']=r['live'] in ['?','X']
        r['semantic_unknown_old']=r['old']=='?'
        r['scheduled_BT_steps']=bindings[k.split('/')[0]]
        r['seen_in_first64']=first64[k.split('/')[0]]
        for step in r['seen_in_first64']:assert k in history[step]
        if r['seen_in_first64']:exposed.append(r['case'])
        if k in schedule['anchors']['open_kl']+schedule['anchors']['program_kl']:kl_hits.append(r['case'])
        for stage in [loc[k]['bank'],'drift_online']:
            obj=read(R/'raw'/stage/sha(k.encode())/'receipt.json')['packed']['data']
            coords=obj['coords']['at']; assert len(coords)==2
            sub=r['before'] if stage!='drift_online' else r['online']
            sub['prefix_sha']=[sha(np.asarray(obj['ids'][:i],dtype='<i4').tobytes()) for i in coords]
            sub['positions']=coords
        r['same_prefix']=[q==y for q,y in zip(orig['prefix_sha'],live['prefix_sha'])]
    pairs=[]
    for ab,ba in zip(rows[::2],rows[1::2],strict=True):
        assert ab['pair']==ba['pair'] and ab['order']=='AB' and ba['order']=='BA' and ab['target']==other(ba['target'])
        pair=dict(pair=ab['pair'],kind=ab['kind'],large=ab['large'] or ba['large'],max_edit=max(a['ratio'] for a in [ab,ba]))
        for key in ('b','f','a'):
            x,y=ab[key+'_gap'],ba[key+'_gap']
            pair[key+'_agree']=x*y<0
            pair[key+'_both']=ab[key+'_ok'] and ba[key+'_ok']
            pair[key+'_both_wrong']=not ab[key+'_ok'] and not ba[key+'_ok']
            pair[key+'_delta']=(x-y)/2
            pair[key+'_debiased']=side(x-y)==ab['target']
        pair['disagree']=not pair['a_agree']
        for j,name in enumerate(['old','live']):
            pair['s_agree'+str(j)]=ab[name] in ('A','B') and ab[name]==other(ba[name])
        pairs.append(pair)
        for a in (ab,ba):
            for nm in ('b_agree','a_agree','s_agree0','s_agree1'):a[nm]=pair[nm]
    stats={}
    for domain in ('program','human','all'):
        x=[z for z in rows if domain in (z['kind'],'all')];ps=[p for p in pairs if domain in (p['kind'],'all')]
        stats[domain]=dict(directions={s:group([r for r in x if s=='all' or r['large']==(s=='high')]) for s in ['high','low','all']},
            pairs={s:pairgroup([p for p in ps if s=='all' or p['large']==(s=='high')]) for s in ['high','low','all']},
            separation={k:diag(x,k) for k in ['loss','gain','semantic_loss','semantic_gain','online_error','flip']},ci=cinterval(x))
    assert sum(a['flip'] for a in rows)==9
    assert sum(x['large'] for x in rows if x['kind']=='program')==8
    assert sum(x['large'] for x in rows if x['kind']=='human')==9
    costs=read(P/'checks/cost.json')['card_hours']; old=stop['resources']['stages_seconds']
    gpu={k:v/3600 for k,v in old.items()}
    eval_total=list(map(sum,zip(costs['evaluation'],costs['fixed_prefix_forward'])))
    # Checkpoint-discarded pilot cost from measured warmup, incl. model loads and online witness.
    drift_h=gpu['drift']+gpu['drift_online']
    increment={'unchanged_protocol_stop':[0,0],'threshold_only_reanalyse':[0,0],
        'fresh64_same_design':[drift_h,drift_h],
        'fresh64_and_weight_checks':[drift_h+gpu['grad']+gpu['cold']+gpu['anchors']]*2}
    remaining=[a+b for a,b in zip(costs['fit'],eval_total)]
    budget=dict(previous_card_hours=stop['resources']['card_hours'],by_stage=gpu,reusable_cache_card_hours=gpu['first']+gpu['rest'],cost_source='checks/cost.json, resource-ledger.json',
        one_fit=costs['fit'],evaluation=costs['evaluation'],fixed=costs['fixed_prefix_forward'],fit_eval_and_fixed=remaining,drift64=drift_h,
        nominal_increment=increment,with_fresh_fit_eval={k:[s+i for s,i in zip(remaining,v)] for k,v in increment.items() if k!='unchanged_protocol_stop'})
    controls=[dict(case=a['case'],digit_change=a['digit_change'],fixed_to_live=[b-c for b,c in zip(a['online']['u'],a['fixed'])],
                   same_prefix=a['same_prefix'],flip=a['flip']) for a in rows if a['d']==0]
    src_ids={programs[p]['source'] for p in schedule['drift']['program']}
    overlap=dict(sources=len(src_ids),bt_first64=len(src_ids & {programs[k]['source'] for k in first64 if k in programs and first64[k]}),
                 program_kl=len(src_ids & {programs[k.split('/')[0]]['source'] for k in schedule['anchors']['program_kl']}))
    d=dict(pin=pin,manual='annotations.tsv, one retrospective reading of the comparison bodies, not an independent blind review',witness_sha=file(V/'drift.json'),
           program_witness_source_overlap=overlap,
           identical_bodies=controls,validated_label_bindings=len(rows),
           fixed_sha=file(S/'drift/original-prefix.json'),text_notes_sha=file(D/'annotations.tsv'),seed=20261213,
           resampling='10000, per domain 16 pairs with replacement, AB/BA kept together; sensitivity only, no formal gate or multiplicity claims',
           rows=rows,pairs=pairs,stats=stats,early_BT_orders=exposed,KL_overlap=kl_hits,old_calibrated_bands=limits,budget=budget)
    save('results.json',d)
    return d
if __name__=='__main__':
    data=compute()
    for dom,block in data['stats'].items():
        for level,d in block['directions'].items():
            print(dom,level,[d[k] for k in 'n b_ok f_ok a_ok b_agree a_agree s_ok0 s_ok1 s_agree0 s_agree1 gain loss flip'.split()])
        for level,d in block['pairs'].items():
            print('pair',dom,level,[d[k] for k in 'n b_agree a_agree b_debiased f_debiased a_debiased b_both a_both b_both_wrong a_both_wrong'.split()])
        print('ci',{k:[round(z*100,1) for z in [r['delta'],*r['ci']]] for k,r in block['ci'].items()})
    print(data['budget']['with_fresh_fit_eval'],data['early_BT_orders'],data['KL_overlap'])
