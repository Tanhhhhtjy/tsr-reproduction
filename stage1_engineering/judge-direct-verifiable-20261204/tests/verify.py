"""Independent final static delivery verification. No model/evaluation data joins."""
import sys,os,hashlib,json
from pathlib import Path
from collections import Counter
from fractions import Fraction
H=Path(__file__).resolve().parents[1];R=H.parent.parent
def load(p):return json.loads(p.read_bytes())
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else slow(f)
def slow(f):
    h=hashlib.sha256()
    for part in iter(lambda:f.read(8<<20),b''):h.update(part)
    return h.hexdigest()
def verify():
    q=load(H/'protocol-draft.json')
    for p,h in q['inputs'].items():assert digest(R/p)==h,p
    b=load(H/'private/blocks.json')
    assert [v['step'] for v in b]==list(range(1,1278))
    h=[r for x in b for r in x['human']]
    assert len(h)==5108 and [r['position'] for r in h]==list(range(5108))
    assert {r['row'] for r in h if not r['mask']}=={2045,7637,8237}
    assert sum(Fraction(*r['weight']) for r in h if r['mask'])==Fraction(2199166201,430750)
    idx=[i for i,x in enumerate(b) if x['program']];assert idx==[(1277*(2*j+1))//1536 for j in range(768)]
    for split,ns in [('train',384),('held',192)]:
        p=load(H/'private'/(split+'-pairs.json'));dirs=load(H/'packet'/(split+'-D.json'))
        d={r['key']:r for r in dirs};assert len(d)==4*ns and len(p)==2*ns
        assert set(k for r in p for k in r['keys'])==set(d)
        groups={}
        for r in p:groups.setdefault(r['source'],[]).append(r)
        assert len(groups)==ns
        for rows in groups.values():
            a,c=rows;assert a['winner_slot']!=c['winner_slot']
            assert [d[k]['target'] for k in a['keys']]==[d[k]['target'] for k in c['keys']]
            assert d[a['keys'][0]]['question']!=d[c['keys'][0]]['question']
        if split=='train':assert set(x['program'] for x in b if x['program'])=={r['id'] for r in p}
    events=Counter(x['kl'][0] for x in b);events.update(human=1277,program=768)
    assert dict(events)==q['fit']['events']
    for k,n in events.items():assert Fraction(q['fit']['active_coefficients'][k])*n/1277==Fraction(q['fit']['masses'][k])
    gate=q['gates']['closed']
    assert gate['thresholds']=={'both_views':[168,192],'dual_front_back':[84,96],'discrete':[84,96],'natural_cot':[42,48]}
    assert gate['net_minimum_per_baseline']==22
    power=load(H/'checks/power.json')
    assert power==gate['power'] and len(power)==3
    for scenario in power.values():
        assert scenario['n_trials']==20000 and scenario['seed']==20261205 and scenario['marginal_exact']['net_min']==22
        assert scenario['MC_hits']/scenario['n_trials']==scenario['MC_conjunction']
    budget=q['budget'];assert sum(budget['components_seconds'].values())==budget['projected_seconds']<28800
    assert q['fit']['steps']==1277 and q['fit']['formal_fits_max']==1 and q['boundary']['static_model_forwards']==0
    common={'status':'CPU_STATIC_VERIFIED_AWAIT_MAIN_FREEZE','protocol_sha256':digest(H/'protocol-draft.json'),
            'asset_doc_sha256':digest(H/'ASSETS.md'),'protocol_file_bindings':len(q['inputs']),
            'program_train_sources':384,'program_held_sources':192,'human_safe':5105,'blocks':1277,'weight_masses':q['fit']['masses'],
            'budget_seconds_static_projection':budget['projected_seconds'],'static_model_forwards':0,'fit_count':0,'GPU_seconds':0,'API_calls':0,
            'unchecked_dynamic':['fresh raw program natural prefixes','two real whole-vocabulary KL zeros and gradient','GPU memory/timing/bitwise resume','all future baseline/terminal measurements']}
    out=(json.dumps(common,indent=1,sort_keys=True,ensure_ascii=False)+'\n').encode();p=H/'checks/delivery.json'
    if '--record' in sys.argv:p.write_bytes(out)
    else:assert p.read_bytes()==out
    print(json.dumps(common,ensure_ascii=False,sort_keys=True))
if __name__=='__main__':verify()
