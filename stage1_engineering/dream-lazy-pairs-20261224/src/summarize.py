"""Reconcile signed data, independent proofs, exact files and adversarial failures. No model."""
import os,sys,json,hashlib
from pathlib import Path
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
A=R.parents[1]/'analysis'/R.name
os.umask(0o077)
def read(name):return json.loads((R/name).read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tab(n):return read(f'checks/{n}.json')
x=read('results.json')
w,c,b,f,d,n,ind=map(tab,['workload','certificate','batch','fixtures','duplicate','necessity','independent-necessity'])
h=sha(R/'results.json')
assert w['replay']==b['source']==c['bindings']['results.json']==h
assert sha(R/'checks/necessity.json')==ind['pin'] and sha(R/'src/check_necessity.py')==ind['script']
for m,k in ((x,'files'),(b,'scripts')):
    for name,v in m[k].items():assert sha(R/'src'/name)==v
for name,z in zip(['necessity','certify','fixtures','load_audit','duplicate'],[n['code'],c['bindings']['certify.py'],f['script'],w['program'],d['script']]):
    assert sha(R/f'src/{name}.py')==z
for name,z in zip(['DECISION','CERTIFICATE','FAULTS','STABILITY','BOUND'],[x['pins'][str((A/'DECISION.md').relative_to(R.parents[1]))],c['bindings']['CERTIFICATE.md'],c['bindings']['FAULTS.md'],d['spec'],n['spec']]):
    assert sha(A/f'{name}.md')==z
assert f['passed'] and n['verified'] and c['passed'] and b['verified'] and ind['verified']
assert ind['exact_flag_differences']==0
assert f['comparisons']==51872
assert len(b['cases'])==4 and {t['method']for t in b['cases']}=={'lazy','two'}
for series in b['cases']:
    assert [z['limit']for z in series['attempts']]==[127,512,5000]
    for z in series['attempts']:
        assert z['ratings']==sum(z['waves'])==x['stages'][series['iteration']]['arms'][series['method']]['requested']
        assert z['ratings']+z['missing_unrequested']==35000
allq=w['observed_all_ratings']['count']; future=w['observed_future']['count']
assert (allq,future)==(175000,70000)
table=[]
for index,(rx,ry,cert)in enumerate(zip(x['stages'],n['rounds'],c['iterations'])):
    assert rx['rows']==ry['n']==cert['rows']==5000 and rx['original']==ry['d2_sha']
    assert ry['lower'] and ind['rounds'][index]['d1']==ry['d1_retained']
    assert ind['rounds'][index]['d2']==rx['selection']['included']
    assert all(y['sha']==rx['original'] for y in rx['arms'].values())
    assert rx['proof']==sha(R/f'checks/iter{index}.json')
    assert cert['verification']==sha(R/f'checks/minimum-{index}.json')
    assert ry['evidence']==sha(R/f'checks/necessary-{index}.json')
    assert rx['arms']['lazy']['requested']==cert['asked']
    table.append(dict(iteration=index,d1=ry['d1_retained'],d2=rx['selection']['included'],
        sha256_d1=ry['d1_sha'],sha256_d2=rx['original'],d2_bytes=rx['original_bytes'],future=35000,
        requested={a:arm['requested']for a,arm in rx['arms'].items()},
        saved=rx['arms']['lazy']['skipped'],slot_minimum_given_current_and_past=cert['lower'],
        example_counterfactuals=dict(missed_rows_at_first_five=cert['first_five_fault']['miss'],
         spurious_rows_dropping_all_ineligible=cert['skip_blocked_fault']['extra'])))
def across(key):return sum(v[key]for v in table)
asked=across('future')-across('saved')
assert asked==sum(q['requested']['lazy']for q in table)==x['arms']['lazy']['future_ratings']
assert asked+allq-future==ind['sufficient'] and n['summary']['known_necessary']==ind['necessary']
assert sum(q['looked_at_masks']for q in c['iterations'])==1280000
assert across('slot_minimum_given_current_and_past')==28996
assert across('d2')==8531 and across('d1')==8187
for i,t in enumerate(d['stages']):
    dp=w['per_iteration'][i]['duplicates']['future_different_calls']
    assert (t['groups_with_future'],t['groups_disagree'])==(dp['n'],dp['distinct_score'])
    assert t['one_change_origin'].get('changes_from_skipped',0)==0
def dup(k):return sum(j[k]for j in d['stages'])
def bad(k):return sum(j['incorrect_cross_source_cache'].get(k,0)for j in d['stages'])
totals=dict(rows=10000,d1=across('d1'),d2=across('d2'),all_d2_bytes=sum(t['d2_bytes'] for t in table),d2_byte_mismatch=0,
    future_before=future,future_required_by_lazy=asked,saved=across('saved'),saved_fraction_of_future=across('saved')/future,
    saved_fraction_of_all_ratings=across('saved')/allq,full_chain_queries_before=allq,full_chain_queries_after=ind['sufficient'])
risk=dict(identical_across_calls_with_future=dup('groups_with_future'),rating_disagreements=dup('groups_disagree'),
          rows_that_can_change_via_single_seen_alternative=dup('file_rows_can_change'),wrong_cache_hits=bad('hits'),wrong_cache_rating_differences=bad('diff'),
          wrong_cache_text_changed=bad('rows_changed_text'),wrong_cache_added=bad('rows_added'),wrong_cache_dropped=bad('rows_dropped'),
          miss_first_five=sum(v['example_counterfactuals']['missed_rows_at_first_five']for v in table),
          add_drop_all_ineligible=sum(v['example_counterfactuals']['spurious_rows_dropping_all_ineligible']for v in table))
q=w['body_retokenized']
assert (risk['miss_first_five'],risk['add_drop_all_ineligible'])==(404,154)
out=dict(status='OFFLINE_EXACT_ONLY',scope='Original per-slot ratings, texts and fixed priority. No measured end-to-end speed or quality change.',
    stages=table, totals=totals,policies=x['arms'],slot_floor_given_current_past=across('slot_minimum_given_current_and_past'),
    excess_to_slot_floor=asked-across('slot_minimum_given_current_and_past'),
    rows_equal_slot_floor=sum(y['over_by']['0']for y in c['iterations']),
    universal_exact_file_query_bounds=n['summary'],independent_perturbations=ind['nonidentity_substitutions'],
    risk=risk,text_only_token_proxy=q,resource=x['resource'],
    pins={str(p.relative_to(R)):sha(p) for p in [R/'results.json',*sorted((R/'checks').glob('*.json')),*sorted((R/'src').glob('*.py'))]})
p=R/'summary.json';z=(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
if p.exists():assert p.read_bytes()==z
else:
    assert not (R/'SHA256SUMS').exists()
    with p.open('xb') as fh:fh.write(z)
print('PASS',sha(p),totals,risk)
