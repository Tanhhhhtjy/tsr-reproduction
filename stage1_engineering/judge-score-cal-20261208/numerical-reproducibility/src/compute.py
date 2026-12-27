from common import *
from rules import compare_gap,hard,binding,limits_from
from safetensors.torch import load_file
from collections import Counter
import torch
torch.set_num_threads(1)
stage=sys.argv[1];assert stage in ['cal','witness'];dest=D/'raw'/stage
seal=read(D/'selection-seal.json');assert sha(D/'protocol-draft.json')==seal['protocol']
def chosen(name):
    f=D/'checks'/name;assert sha(f)==seal['files'][name];return read(f)
rows=chosen(stage+'-inputs.json');pairs=chosen(stage+'-pairs.json');neg=set(chosen('negative-keys.json'))
expected=512 if stage=='cal' else 128;assert len(rows)==expected and len(pairs)*2==expected
if stage=='witness':
    sealed=read(D/'checks/limits-seal.json');assert sha(D/'limits.json')==sealed['hash'];limits=read(D/'limits.json')['limits_T1_T3']
out={};tests=[];errors=[]
for k,r in rows.items():
    pre=dest/k
    def fetch(path):
        rec=read(dest/f'{k}-{path}.json');t=dest/f'{k}-{path}.safetensors'
        if path=='inc' and rec['row_file'] is None:return rec,{}
        assert sha(t)==rec['row_file'];return rec,load_file(str(t))
    f,ft=fetch('full')
    assert f['adapter_init']=='2d753817472ac39427e8e861a200c7409e3edb0e64567b90957fa3585888504b'
    gold=load_file(r['ref'])['row'];assert native(gold)==r['hash']
    c=metrics(gold.float().numpy());v=metrics(ft['clean'].float().numpy());assert c==r['raw_u']
    q=f['bindings']['clean'];bind_ok=binding(r,q['binding'],q['position'])
    if not bind_ok:errors.append(['full_binding',k])
    if abs(c[2]-v[2])>.001:errors.append(['native_Z',k])
    out[k]={'cache':c,'full':v,'du':[abs(c[i]-v[i]) for i in (0,1)],'dz':abs(c[2]-v[2]),'binding_ok':bind_ok,'length':len(r['x'])+r['j']}
    if stage=='witness':
        inc,it=fetch('inc')
        bit='clean' in it and torch.equal(it['clean'],gold) and native(it['clean'])==inc['natural_row_hash']
        h=hard(r,inc['token_ids'],inc['mark'],inc['stop'],inc['natural_row_hash'],inc['layout'],inc['score_position']) and bit
        out[k].update(incremental_exact=h,tokens_checked=len(inc['token_ids']),row_equal=bit)
        if not h:errors.append(['incremental',k])
        if k in neg:
            for tag in ['late_token','wrong_rope','wrong_mask']:
                n=inc['negative'][tag];b=f['bindings'][tag]
                ik=binding(r,n['binding'],n['position']);fk=binding(r,b['binding'],b['position'])
                eq=torch.equal(it[tag],gold);vbad=metrics(ft[tag].float().numpy());ibad=metrics(it[tag].float().numpy())
                result={'key':k,'type':tag,'full_input_reject':not fk,'inc_input_reject':not ik,'inc_row_reject':not eq,'full_row_differs_from_clean':not torch.equal(ft[tag],ft['clean']),'orig_cache':c,'clean_full':v,'corrupted_incremental':ibad,'corrupted_full':vbad,'inc_max_logit_diff':float((it[tag].float()-gold.float()).abs().max()),'full_max_logit_diff':float((ft[tag].float()-ft['clean'].float()).abs().max())}
                tests.append(result)
                if ik or fk or eq:errors.append(['negative',k,tag])
records=[]
for p in pairs:
    a,b=[out[k] for k in p['keys']]
    records.append({**p,'g_cache':[a['cache'][i]-b['cache'][i] for i in (0,1)],'g_full':[a['full'][i]-b['full'][i] for i in (0,1)]})
if stage=='cal':limits=limits_from(records)
for r in records:
    r['gap_change']=[r['g_full'][i]-r['g_cache'][i] for i in (0,1)]
    r['comparisons']=[compare_gap(r['g_cache'][i],r['g_full'][i],limits[i]) for i in (0,1)]
    if stage=='witness' and any(j['protected_failure'] for j in r['comparisons']):errors.append(['protected_sign',r['id']])
def quant(a):
    return dict(zip(['min','median','p90','p95','p99','max'],map(float,np.quantile(a,[0,.5,.90,.95,.99,1],method='linear'))))
def group(items):
    values=[out[k] for r in items for k in r['keys']]
    ans={'n_pairs':len(items),'n_dirs':len(values),'direction_length':quant([v['length'] for v in values]),'max_dZ':max(v['dz'] for v in values),'temperatures':{}}
    for i,temp in enumerate([1,3]):
        comp=[r['comparisons'][i] for r in items]
        ans['temperatures'][temp]={'abs_du':quant([v['du'][i] for v in values]),'abs_dgap':quant([abs(r['gap_change'][i]) for r in items]),'signed_dgap':quant([r['gap_change'][i] for r in items]),'abs_cache_gap':quant([abs(r['g_cache'][i]) for r in items]),'inside':sum(not c['outside'] for c in comp),'outside':sum(c['outside'] for c in comp),'flips':sum(c['flip'] for c in comp),'outside_flips':sum(c['protected_failure'] for c in comp),'changes_above_cal_max':sum(abs(r['gap_change'][i])>limits[i] for r in items)}
    return ans
groups={str(dim)+'/'+str(v):group([r for r in records if r[dim]==v]) for dim in ('stream','bin','pick') for v in sorted(set(r[dim] for r in records))}
globalstats=group(records)
if stage=='witness':
    for d in ['H','P']:
        for temp in [1,3]:
            if not groups['stream/'+d]['temperatures'][temp]['outside']:errors.append(['uninformative',d,temp])
    assert len(tests)==24
write(D/'checks'/f'{stage}-directions.json',out);write(D/'checks'/f'{stage}-margins.json',records)
flips=[dict(pair=r['id'],keys=r['keys'],bin=r['bin'],t=t,g_cache=r['g_cache'][i],g_full=r['g_full'][i],dg=r['gap_change'][i],outside=r['comparisons'][i]['outside']) for r in records for i,t in enumerate([1,3]) if r['comparisons'][i]['flip']]
write(D/'checks'/f'{stage}-flips.json',flips)
stats={'utc':utc(),'stage':stage,'global':globalstats,'by_stratum':groups,'errors':errors,'limits':limits,'n_exact':sum(v.get('incremental_exact',False) for v in out.values()),'n_stop_eos_cap_tokens':sum(v.get('tokens_checked',0) for v in out.values())}
write(D/f'{stage}-results.json',stats)
if stage=='cal':
    assert not (D/'limits.json').exists() and not list((D/'raw/witness').glob('*'))
    write(D/'limits.json',{'status':'SEALED_BEFORE_WITNESS','utc':utc(),'limits_T1_T3':limits,'calibration_max_definition':'max abs signed pair-gap change over 256 pairs, each temperature separately','selection':sha(D/'selection-seal.json'),'cal_results':sha(D/'cal-results.json'),'cal_margins':sha(D/'checks/cal-margins.json'),'cal_directions':sha(D/'checks/cal-directions.json'),'protocol':sha(D/'protocol-draft.json'),'formula_code':sha(D/'src/rules.py')})
    write(D/'checks/limits-seal.json',dict(hash=sha(D/'limits.json'),utc=utc()))
else:
    write(D/'checks/negative-results.json',tests)
