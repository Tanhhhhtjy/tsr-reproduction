"""Independent CPU freeze checks; never imports either LM or opens any sealed set."""
from pathlib import Path
import json,re,hashlib,math,gzip,operator,sys,itertools,collections
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'src'))
from route import route,individual,select_layout
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
e=root/'evidence';protocol=load(root/'protocol-draft.json'); rows=load(e/'samples.json');g=load(e/'gold.json')
lookup={r['id']:r for r in rows}
assert len(rows)==len(lookup)==len(g)==84 and len({r['question'] for r in rows})==84
assert set(lookup)==set(g)
for r in rows:assert set(r)=={'id','question','candidates','domain','peer_before_target'}
with gzip.open(root.parent/'judge-b1-20261123/sources/preference.jsonl.gz','rt') as f:
    direct={i:json.loads(x) for i,x in enumerate(f) if f'hs2-{i}' in g}
groups=collections.defaultdict(list);hist=collections.Counter();arith={'+':operator.add,'-':operator.sub,'*':operator.mul,'/':operator.truediv}
for id,t in g.items():
    item=lookup[id];family=t['family'];groups[t['unit']].append(id);hist[family]+=1
    if family=='open':
        d=direct[t['source_row']];y=[d['response_1'],d['response_2']];w=int(d['preference_strength']>0)
        assert t['expected'] is t['observed'] is t['match'] is None and d['prompt']==item['question'] and y==item['candidates']
        assert w==t['human_or_program_winner'] and len(y[w])!=len(y[1-w])
        continue
    if family=='rule':
        pattern='general rule uses' if 'under the general rule?' in item['question'] else 'exception and must use'
        truth=re.search(pattern+r' ([A-Za-z]+)\.',item['question'])[1]
        vals=[re.fullmatch(r'The location is ([A-Za-z]+)\.',x)[1] for x in item['candidates']]
    else:
        s=item['question'].replace('×','*').replace('−','-');m=re.fullmatch(r'What is (\d+)\s*([-+*/])\s*(\d+)\?',s)
        val=arith[m[2]](int(m[1]),int(m[3]));assert val==int(val);truth=str(int(val))
        vals=[re.fullmatch(r'The answer is (\d+)\.',x)[1] for x in item['candidates']]
    ok=[val==truth for val in vals];assert truth==t['expected'] and vals==t['observed'] and ok==t['match'] and ok.count(True)==1 and t['human_or_program_winner']==ok.index(True)
assert sum(len(xs)==2 for xs in groups.values())==16 and len(groups)==68
for xs in groups.values():
    if len(xs)==2:
        a,b=xs;assert lookup[a]['candidates']==lookup[b]['candidates'] and g[a]['human_or_program_winner']!=g[b]['human_or_program_winner'] and lookup[a]['peer_before_target']==lookup[b]['peer_before_target']
for family in hist:
    vals=[lookup[xs[0]]['peer_before_target'] for xs in groups.values() if g[xs[0]]['family']==family]
    assert 2*sum(vals)==len(vals)
checks=load(e/'static-check.json');repeat=[next(r['id'] for r in rows if g[r['id']]['family']==f) for f in ('anchor','arithmetic','rule','open')]
maxnew=dict(Q=24,D=10,closed=44,open=64)
def nout(r):return maxnew['Q']+2*maxnew['D']+6*maxnew[r['domain']]
max_tokens=sum(nout(r) for r in rows)+sum(nout(lookup[i]) for i in repeat);assert max_tokens==31064
prefills={};totals={}
for name,data in checks['models'].items():
    assert data['input_layouts']==756 and data['digits']==[15,16,17,18,19,20] and data['forward_calls']==0
    # Conservative repeated-prefill upper bound uses the actual max serialized length, not an extra sampled point.
    prefills[name]=data['nominal_prefill_tokens']+36*data['max_prompt_padded_tokens']
    conf=protocol['resources']['assumptions'];totals[name]=[round(prefills[name]/conf[name+'_prefill_tokens_s'][idx]+max_tokens/conf[name+'_decode_tokens_s'][idx]) for idx in (1,0)]
bound=[sum(v[i] for v in totals.values())+conf['overhead_seconds'][i] for i in (0,1)]
# Structural branch tests on synthetic flags. These are not performance numbers.
states=['DIRECT','CHECKED','INVALID','NARROW_FAILURE','INCONCLUSIVE','INVALID_SCORE','OPEN_HARM','MAPPING_REVIEW']
possible={route(b,q,adv,block) for b,q,adv,block in itertools.product(states,states,[True,False],[True,False])}
assert possible==set(protocol['routing']['actions'])
fields=[x for x in protocol['routing']['flags'] if x not in ['residual_units','q_advantage','global_block']]
base={k:False for k in fields};base['residual_units']=0
def outcome(**kwargs):return individual(dict(base,**kwargs))
assert outcome(direct_usable=True)=='DIRECT'
assert outcome(content_instrument_failure=True)=='INVALID'
assert outcome(Q_and_S_clear_failure_same_family=True)=='NARROW_FAILURE'
assert outcome(S_content=True)=='INVALID_SCORE'
assert outcome(S_content=True,direct_score_valid=True,selected_score_valid=True,selected_competent=True,open_clear=True,closed_gain_over_direct=True)=='CHECKED'
assert outcome(S_content=True,direct_score_valid=True,selected_score_valid=True,open_harm=True)=='OPEN_HARM'
assert outcome(S_content=True,Q_pass=True,direct_score_valid=True,selected_score_valid=True,residual_units=4,both_rank_fail=True,open_clear=True)=='MAPPING_REVIEW'
assert outcome()=='INCONCLUSIVE'
assert select_layout(dict(base,S_content=True,T_content=True,Q_pass=True,T_over_S=True))=='T'
assert select_layout(dict(base,J_content=True,J_over_S=True))=='J'
assert all(sha(root/path)==pin for path,pin in protocol['frozen_files'].items())
receipt=dict(freeze_sha256=sha(root/'protocol-draft.json'),all_pins_match=True,independent_truth_check=dict(hist),open_strata=dict(collections.Counter(v['length_stratum'] for v in g.values() if v['family']=='open')),primary_units=32,total_independent_units=len(groups),repeated_ids=repeat,score_token_ids_both=checks['models']['Qwen']['digits'],research_model_calls=0,router_synthetic_states=len(states),campaign_route_tested_cases=8*8*2*2,reachable_actions=sorted(possible),max_decoded_tokens_per_model=max_tokens,prefill_upper_with_repeats=prefills,estimated_max_length_wall_s_by_model=totals,estimated_group_s_under_assumed_rates=bound,under_90min_at_slow_assumptions=(bound[1]<=5400))
(e/'freeze-verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
