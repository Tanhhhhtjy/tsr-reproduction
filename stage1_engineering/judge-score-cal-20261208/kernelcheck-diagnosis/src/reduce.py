"""Independent double-precision score extraction and matched-pair accounting."""
from data import D,R,load,write,sha
from safetensors.torch import load_file
import torch,numpy as np,csv
from collections import defaultdict
torch.set_num_threads(1)
coords=load(D/'checks/coordinates.json')
pairs=load(D/'checks/pairs.json')
def array(t):
    return t.to(torch.float64).numpy()
def projected(x):
    d=x[15:21];w=np.exp(d-d.max());v=np.exp((d-d.max())/3)
    return {'u1':float(w.dot(np.arange(6))/w.sum()),'u3':float(v.dot(np.arange(6))/v.sum()),'z':float(np.exp(d-x.max()).sum()/np.exp(x-x.max()).sum())}
def compare(a,b):
    p=projected(a);q=projected(b);delta=b-a;d=delta[15:21]
    du={v:abs(p[v]-q[v]) for v in p}
    return {**du,'same':bool(np.array_equal(a,b)),'six_max':float(np.abs(d).max()),'six_span':float(np.ptp(d)),'full_max':float(np.abs(delta).max()),'old_tolerance_ok':du['u1']<=.02 and du['u3']<=.02 and du['z']<=.001}
def distribution(vals):
    return dict(zip(['min','p25','p50','p75','p95','max'],map(float,np.quantile(vals,[0,.25,.5,.75,.95,1],method='linear'))))
record={};rowtable=[];files={}
def readrow(f):
    files[str(f)]=sha(f);return {k:array(v) for k,v in load_file(str(f)).items()}
comparisons=defaultdict(list); signs=[]; tempered_z={}; torch_sign_scores={}
for a in coords:
    k=a['key']
    cache=readrow(a['receipt_path'])['row']
    full=readrow(D/'raw/bf16'/('d0-'+k+'.safetensors'))['d0']
    d0=compare(cache,full);old=a['old_diff']
    def z3(x):
        s=np.exp((x-x.max())/3);return float(s[15:21].sum()/s.sum())
    tempered_z[k]=abs(z3(full)-z3(cache))
    torch_sign_scores[k]={}
    for tag,arr in [('cache',cache),('d0',full)]:
        torch_sign_scores[k][tag]={f'u{t}':float((torch.from_numpy(arr[15:21])/t).softmax(0)@torch.arange(6,dtype=torch.float64)) for t in [1,3]}
    assert np.allclose([[d0['u1'],d0['z']],[d0['u3'],d0['z']]],old,rtol=0,atol=1e-13) and d0['old_tolerance_ok']==a['pass_old']
    projections={'cache':projected(cache),'d0':projected(full)}
    comp={'d0_vs_cache':d0}
    if not a['pass_old']:
        b=readrow(D/'raw/bf16'/(k+'.safetensors'));f=readrow(D/'raw/fp32'/(k+'.safetensors'))
        for name,v in [('b_inc',b['incremental']),('b_full',b['full']),('b_compact',b['compact_original_rope']),('f_full',f['full']),('f_inc',f['incremental'])]:
            comp[name+'_vs_cache']=compare(cache,v);projections[name]=projected(v)
        for name,v,w in [('b_full_vs_d0',full,b['full']),('b_compact_vs_b_full',b['full'],b['compact_original_rope']),('f_full_vs_f_inc',f['incremental'],f['full']),('b_full_vs_f_full',f['full'],b['full'])]:
            comp[name]=compare(v,w)
        for m,v in comp.items():
            comparisons[m].append(v)
            rowtable.append({'key':k,'comparison':m,**v})
    record[k]={'coordinates':a,'metrics':projections,'comparisons':comp}
for pair in pairs:
    a,b=pair
    for name in ['u1','u3']:
        old=record[a]['metrics']['cache'][name]-record[b]['metrics']['cache'][name]
        new=record[a]['metrics']['d0'][name]-record[b]['metrics']['d0'][name]
        torch_sign=[float(np.sign(torch_sign_scores[a][tag][name]-torch_sign_scores[b][tag][name])) for tag in ['cache','d0']]
        assert torch_sign==[np.sign(old),np.sign(new)]
        signs.append(dict(keys=pair,T=name,cache_slot0_minus_slot1=old,live_slot0_minus_slot1=new,sign_mismatch=bool(np.sign(old)!=np.sign(new))))
stats={}
for group in ['all','failed','other']:
    subset=[record[a['key']]['comparisons']['d0_vs_cache'] for a in coords if group=='all' or (not a['pass_old'])==(group=='failed')]
    stats[group]={'n':len(subset),**{v:distribution([r[v] for r in subset]) for v in ['u1','u3','z']}}
for group in stats:
    stats[group]['supplemental_abs_delta_Z_entire_vocab_at_T3']=distribution([tempered_z[a['key']] for a in coords if group=='all' or (not a['pass_old'])==(group=='failed')])
agg={name:{'n':len(vals),'bit_equal':sum(v['same'] for v in vals),'within':sum(v['old_tolerance_ok'] for v in vals),**{v:distribution([r[v] for r in vals]) for v in ['u1','u3','z','full_max','six_max','six_span']}} for name,vals in comparisons.items()}
archive=load(R/'training/kernelcheck/teacher-force64.json')
assert all('sign_mismatch' not in a for a in archive)
details={}
for mode in ['bf16','fp32']:
    meta=load(D/'raw'/mode/'verification.json')
    details[mode]={'n':len(meta['rows']),'tokens':sum(r['tokens_compared'] for r in meta['rows'].values()),'argmax_mismatches':sum(len(r['greedy_argmax_mismatches_fixed_prefix']) for r in meta['rows'].values()),'directions_with_argmax_mismatches':sum(bool(r['greedy_argmax_mismatches_fixed_prefix']) for r in meta['rows'].values())}
with (D/'checks/path-comparisons.csv').open('w') as fp:
    w=csv.DictWriter(fp,fieldnames=rowtable[0]);w.writeheader();w.writerows(rowtable)
write(D/'checks/row-hashes.json',files)
write(D/'checks/per-direction.json',record)
write(D/'checks/pair-signs.json',signs)
write(D/'results.json',{'original_route':'STOP_D0_ZERO_FIT','fit_steps':0,'n':len(coords),'n_pairs':len(pairs),'distributions':stats,'all64_mismatch_by_T':{t:sum(r['sign_mismatch'] for r in signs if r['T']==t) for t in ['u1','u3']},'all64_ties_by_T_path':{t:{n:sum(r[n]==0 for r in signs if r['T']==t) for n in ['cache_slot0_minus_slot1','live_slot0_minus_slot1']} for t in ['u1','u3']},'exceedances':{t:sum(v['comparisons']['d0_vs_cache'][t]>limit for v in record.values()) for t,limit in [('u1',.02),('u3',.02),('z',.001)]},'path_summary_18':agg,'incremental_argmax_audit':details,'history':load(D/'checks/previous-run.json'),'history_same_row':load(D/'checks/previous-same-row.json'),'GPU_card_seconds':sum(r['card_seconds'] for r in load(D/'resource-ledger.json'))})
