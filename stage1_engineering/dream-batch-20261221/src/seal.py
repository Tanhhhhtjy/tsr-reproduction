"""Lightweight release integrity and decision checks with no resampling."""
import os,sys,json,hashlib,re
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
assert __debug__ and sys.flags.isolated and not os.environ.get("CUDA_VISIBLE_DEVICES")
R=Path(__file__).resolve().parents[1]; P=R.parents[1]; A=P/'analysis'/R.name
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def load(key):return json.loads((R/'checks'/(key+'.json')).read_bytes())
def rounded(number,n=2):
    return str(D(str(number)).quantize(D(10)**(-n),rounding=ROUND_HALF_UP)).replace('-','−')
assert sha(A/'DECISION.md')=='7cc1706fcc7bb1ebf7ac18bf1668e9d9719529e9db52055ee518cc52f1dca9ea'
assert sha(A/'SPLIT.md')=='6349cc53070269f677e4f22059cdfd361907a000cc1e9b341dcf60d928effab6'
assert sha(R/'checks/independent.json')=='2afccf1482daead6cc094c44ddaeeb86fa8b25beee59ec9f1d27982ee422831c'
v=load('independent');b=load('binding')
assert v['passed'] and sha(R/'src/verify.py')==v['source']
for p,h in v['pins'].items():assert sha(P/p)==h,p
assert sha(R/'index.html')==(R/'logs/visual.log').read_text().split()[-1]
assert sum(x['steps']for x in v['arms'].values())==398
assert sum(x['positions']for x in v['arms'].values())==12736
assert sum(x.get('fit',{}).get('leave_one_checked',0)for x in v['arms'].values())==526
g=load('global')['arms'];l=load('local')['arms']; parts=load('parts')
assert v['arms']['Mf1']['all_five_added']==2489 and b['arms']['Mf1']['by_source']==dict(added=2499,replace_R=429,same=1008)
rpt=(R/'REPORT.md').read_text()
outputs={}
for arm in ['Mf1','M1']:
    a=g[arm]['comparison'];groups=a['summaries'];ft=a['fit'];m=l[arm]['strata']
    signs={n:2*groups[n]['more_cross_lower']>groups[n]['unequal_X']-groups[n]['loss_equal']
        for n in ['all','cross_more_earlier','cross_more_later']}
    signs.update(adjusted=ft['all']['delta_loss_per_cross']<0,within=m['excess']>0)
    outputs[arm]=dict(agreement=all(signs.values()),direction_check=signs,
        paired={k:groups[k]for k in ('all','cross_more_earlier','cross_more_later','next_composition')},
        adjusted_slope=ft['all'],local_T=m['excess'],conditional_reference_tail=m['p'],
        probabilities_are_conditional_only=True,positive_4=m['by_k']['4'])
    assert rounded(ft['all']['delta_loss_per_cross'],5)in rpt
    for sub in ['all','cross_more_earlier','cross_more_later','first','late','next_composition']if arm=='Mf1'else ['all']:
        n=groups[sub]
        assert ('|'+str(n['comparisons'])+'|'+str(n['equal_X'])+'|'+str(n['more_cross_lower'])+' / '+str(n['unequal_X'])+'|'+('+'if n['mean_change']>0 else '')+rounded(n['mean_change'],5)+'|')in rpt,sub
assert outputs['Mf1']['agreement'] and not outputs['M1']['agreement']
for k,f in l['Mf1']['strata']['by_k'].items():
    cell=[k,f['steps'],f['slots'],f['observed'],rounded(l['Mf1']['simple']['by_k'][k]['expected']),rounded(f['expected'])]
    assert ('|'+'|'.join(map(str,cell))+'|')in rpt,cell
assert '91.3%' in rpt and rounded(100*parts['global_account']['fractions']['added'],1)=='91.3'
references=0
for p in [*R.glob('*.md'),*A.glob('*.md'),R/'index.html']:
    refs=re.findall(r'href="([^"]+)"' if p.suffix=='.html' else r'\]\(([^)]+)\)',p.read_text())
    for r in refs:
        t=(p.parent/r).resolve()
        assert t.is_relative_to(P) and (t.is_file()or t in [R/'summary.json',R/'SHA256SUMS']),(p,r)
    references+=len(refs)
summary=dict(date='2026-12-21',scope='Historical aggregates. Not per-example loss or effect of changing a negative.',
   route='ASSOCIATION_IN_MF1_ONLY_NO_INTERVENTION',status_of_prior_decisions='unchanged',
   resources=dict(new_model_forwards=0,new_optimization_steps=0,api_calls=0,review_sessions=0,gpu_seconds=0),
   reference_chain='tsr-stage1-a800-rebuild-20261119T095410Z',positions=b['arms'],comparison=outputs,
   saturated_added=2489,identification='Source of rejected answer and ties of current samples overlap by selection.',
   breakdown=parts['global_account'],local_split={k:t['T']for k,t in parts['local']['strata'].items()},
   idealized_scalar_bounds=g['Mf1']['at_resolution'],verification=dict(positions=12736,steps=398,
       hashes_checked=len(v['pins']),local_links=references,artifacts={str(x.relative_to(R)):sha(x)
       for x in sorted([*R.glob('src/*'),*R.glob('checks/*.json'),R/'index.html'])}))
f=R/'summary.json'
raw=(json.dumps(summary,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
if not f.exists():f.open('xb').write(raw)
assert f.read_bytes()==raw
print('PASS',summary['route'],len(v['pins']),'inputs and scripts',references,'links',sha(f))

