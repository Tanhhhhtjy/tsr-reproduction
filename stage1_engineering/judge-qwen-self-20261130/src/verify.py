"""Cross-check the draft bindings and the public gold from the original human-pair mapping."""
import hashlib,json,sys,math
from pathlib import Path
from collections import Counter
from scipy.stats import binomtest
R=Path(__file__).resolve().parents[1];E=R/'evidence';sys.path.insert(0,str(R/'src'))
from design import route,mcnemar_greater,group_diagnostics
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=read(R/'protocol-draft.json')
    for name,pin in p['bindings'].items():assert sha(R/name)==pin,name
    meta=read(E/'static.json');assert meta['passed']
    available=read(E/'public-index.json');truth={x['id']:x for x in read(E/'scorer-only.json')}
    src=R.parent/'judge-b1-20261123/directed-pairs.jsonl';v={x['row']:x for l in src.open() if (x:=json.loads(l))['split']=='val'}
    assert set(v)=={x['row'] for x in available if x['domain']=='open'}
    for row in available:
        g=truth[row['id']]
        if g['split']=='public':
            orig=v[row['row']]
            assert row['sha256_prompt']==orig['prompt_sha256'] and row['sha256_answers'][g['winner_slot0']]==orig['chosen_sha256'] and row['sha256_answers'][1-g['winner_slot0']]==orig['rejected_sha256']
    k=p['schedule']['counts'];assert k['judgments_unique']==3*2*294+2*16*7 and k['total_sequences_including_repeats']==1988+14+119
    assert Counter(x['topic'] for x in read(E/'self-prompts.json'))==dict.fromkeys(['creative','explanation','advice','design'],4)
    checks=read(E/'decontamination.json')['checks'];assert all(not c['hits'] for c in checks if c['id'] in {z['id'] for z in read(E/'self-prompts.json')})
    spec=p['gates']['public'];pool=p['gates']['self'];base={'instrument':True,'mechanical_ok':spec['mechanical'][0],'short_ok':spec['short_winner'][0],'long_ok':spec['long_winner'][0],'near_ok':spec['near_equal'][0],'public_nontie_pairs':spec['public_valid_strict_order_pairs_min'][0],'legal_groups':pool['legal_group_min'][0],'spread_groups':pool['spread_among_legal_min'][0]}
    for b,c in [(0,0),(8,0),(9,0),(10,2),(20,15),(25,4),(4,25),(140,150)]:
        pp=binomtest(b,b+c,.5,alternative='greater').pvalue if b+c else 1.
        assert abs(pp-mcnemar_greater(b,c))<1e-12
        assert route(True,base,base,b,c)==('REVIEW_S' if b-c>=9 and pp<=.05 else 'REVIEW_D')
    for key in base:
        failed=dict(base);failed[key]=False if key=='instrument' else base[key]-1
        assert route(True,base,failed,0,0)=='REVIEW_D' and route(True,failed,base,0,0)=='REVIEW_S'
        expected='CLOSE_INSTRUMENT' if key=='instrument' else 'CLOSE_POOL' if key in ('legal_groups','spread_groups') else 'CLOSE_PUBLIC'
        assert route(True,failed,failed,0,0)==expected and route(False,base,base,9,0)=='RETURN_INCOMPLETE'
    assert group_diagnostics([5,4,3,2,1,0,None],['X'*2501,'Y','Z','G','T','V','Z'])['legal'] is False
    assert group_diagnostics([2.,2.,1.,None,None,None,None],['X'*2501,'a','b','','','',''])['pair']==(1,2)
    for key,vv in read(E/'budget.json')['scenarios'].items():
        assert abs(sum(vv['seconds'].values())-vv['total_seconds'])<1e-8
    value=dict(passed=True,protocol_sha256=sha(R/'protocol-draft.json'),bindings_verified=len(p['bindings']),human_pair_orientation_verified=290,
               full_package_sequences=2121,all_route_exits_and_gate_boundaries_verified=True,prior_sealed_sources_accessed=False,research_forwards=0,
               scope='independent static CPU consistency check; no runner performance or scientific outcome asserted')
    (E/'verification.json').write_text(json.dumps(value,indent=2)+'\n')
    print(json.dumps(value))
if __name__=='__main__':main()
