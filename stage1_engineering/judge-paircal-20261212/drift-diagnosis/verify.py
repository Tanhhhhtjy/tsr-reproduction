"""Check derived counts using sealed numbers and the alternative one-vector edit calculation."""
from decode import *
import csv
v=read(D/'results.json'); cache=read(D/'cache-audit.json')
assert v['pin']==pin==cache['pin'] and not any(v['KL_overlap'])
assert file(D/'annotations.tsv')==v['text_notes_sha'] and len(v['rows'])==64 and len(v['pairs'])==32
assert len(list(csv.DictReader((D/'directions.tsv').open(),delimiter='\t')))==64
assert cache['layout_receipt_and_row_tensors_passed']==11850 and sum(cache['teachers'].values())==168
def lev(a,b):
    x=list(range(len(a)+1))
    for j,z in enumerate(b):
        d=x[0]; x[0]=j+1
        for i,y in enumerate(a):
            old=x[i+1]; x[i+1]=min(x[i]+1,old+1,d+(y!=z)); d=old
    return x[-1]
def count(flag):return sum(int(flag(z)) for z in v['rows'])
def tape(f):return read(P/f)['packed']['data']
checked=0
for z in v['rows']:
    k=z['key'];m=drift[k]
    t0,t1=(tape(z[field]['receipt']) for field in ('before','online'))
    x,y=(a['ids'][:a['coords']['body']] for a in [t0,t1])
    assert lev(x,y)==z['d']==edits[k]['distance'] and (z['d']*2>max(len(x),len(y)))==z['large']
    assert m['edit']==z['ratio']
    for fld,H in [('before','before'),('online','after')]:
        q=z[fld]; assert sha(q['text'].encode())==m[H]['body']
        assert np.allclose(q['u'],m[H]['u'],rtol=0,atol=1e-12)
    assert m['winner']^int(m['order']=='BA')=='AB'.index(z['target'])
    assert z['flip']==((m['fixed'][0]['u3']-m['fixed'][1]['u3'])*(m['after']['u'][0]-m['after']['u'][1])<0)
    checked+=1
assert count(lambda z:z['large'])==17 and count(lambda z:z['large'] and z['kind']=='program')==8
assert count(lambda z:z['flip'])==9 and count(lambda z:z['flip'] and z['large'])==5
assert count(lambda z:z['loss'])==2 and count(lambda z:z['gain'])==4
assert count(lambda z:z['semantic_loss'])==2
assert count(lambda z:z['b_ok'])==48 and count(lambda z:z['a_ok'])==50
assert v['program_witness_source_overlap']=={'sources':16,'bt_first64':0,'program_kl':0}
assert v['early_BT_orders']==['H02/AB','H02/BA']
assert sum(r['a_debiased'] for r in v['pairs'])==sum(r['b_debiased'] for r in v['pairs'])==27
assert sum(r['a_agree'] for r in v['pairs'])==24 and sum(r['b_agree'] for r in v['pairs'])==20
assert len(v['identical_bodies'])==7
assert len(set(z['pair'] for z in v['rows'] if z['large']))==16
triples=[z for z in v['rows'] if z['weak_fixed'] and z['flip']]
assert len(triples)==3 and all(z['before']['score']==[5,4] and z['online']['score']==[4,3] for z in triples)
pages=(D/'COMPARISONS.md').read_text()
assert {q['case'] for q in v['rows'] if q['large'] or q['flip']}==set(re.findall(r'^### (\S+?)　',pages,re.M))
links=[]
for page in ['REPORT.md','ALL64.md','COMPARISONS.md']:
    for target in re.findall(r'\]\(([^)]+)\)',(D/page).read_text()):
        f=D/target.split('#')[0]
        if f.name!='verification.json':assert f.is_file(),f
        links.append(target)
source_files=['protocol.json','summary.json','resource-ledger.json','run/verification/drift.json','run/verification/final-stop.json','run/stages/drift/original-prefix.json','checks/cost.json','src/preflight.py','src/runtime.py','run/bin/optimize.py','run/bin/infer.py','run/stages/eligibility/result.json','run/stages/drift/result.json','../judge-score-cal-20261208/PLAN.md','../judge-score-cal-20261208/protocol.json','../judge-score-cal-20261208/src/drift.py','../../analysis/judge-paircal-20261212/ACCEPTANCE.md']
artifacts=['decode.py','annotations.tsv','analyze.py','cache_audit.py','appendix.py','verify.py','check.sh','results.json','cache-audit.json','directions.tsv','ALL64.md','COMPARISONS.md','REPORT.md']
summary=dict(ok=True,read_only_inputs=True,route=read(P/'summary.json')['status'],cpu_only=True,model_calls=0,api_calls=0,training_steps=0,
             n_tapes=2*checked,score_rows=4*checked,original_prefix_values=128,fixed_rows_reconstructed_from_logits=False,edit_distances_checked=checked,
             independent_manual_review=False,link_count=len(links),compared_side_by_side=21,
             input_pins={k:file(P/k) for k in source_files},artifact_hashes={k:file(D/k) for k in artifacts})
save('verification.json',summary)
print('OK',summary['route'],len(links),'links, CPU-only, no new forward passes.')

