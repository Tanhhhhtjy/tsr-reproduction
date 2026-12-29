"""End-of-Fit evaluation. Render Q first without candidate access. Pair packets keep both orders.
This library never loads real data on import. Source seals, content selectors and final model
authorization are checked before the question-only callback, and again before the label callback.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import re,math
from itertools import combinations
import numpy as np
import jobs,layout,coordinates,native
import panel_math as gates

UPSTREAM='0b2af8af7d70d5d44f92337f00b0b979db4ebe0d3c5e6785eef1484fde100b7c'
DIVERSE='7d6dd1211009841ecf2d70ed18e0dc3ba67af01e1badf301c14b4db495caf3f4'
ADMIT='9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01'
PANEL_COUNT=dict(closed=384,public=272,anchor=4,pool=315,diverse=193,brief=108)
QK='blind-question-v2'
def key(value,*detail):
    return stable('post-Fit/live/end',value,*detail)
def sane(name):
    return type(name)is str and re.fullmatch('[a-f0-9]{64}',name) is not None
def demand_last(permit,root):
    # CPU reader is admitted only after both ranks recorded the SAME terminal digest and the lease was released.
    assert root.resolve()==RUN
    if not permit.get('evaluation_only') or permit.get('source_arms')!=['final-384']:
        raise PermissionError('no other training point allowed')
    assert permit['protocol']==hashfile(V3/'fit-admission.json') and permit['phase']=='panel-live'
    assert permit['fit_done'] and permit['lease_return']
    assert permit['independent']==hashfile(RUN/'independent-training.json')
    cross=read(RUN/'independent-training.json')
    assert cross['optimizer_steps']==384 and cross['audited_receipts']==768
    out=root/'training/formal'
    claim=check_frozen(out/'last/receipt.json',permit['weights'])
    for name in ('adapter_model.safetensors','adapter_config.json'):
        assert hashfile(out/'last'/name)==claim[name]
    assert claim['adapter_model.safetensors']==permit['adapter']
    end=check_frozen(out/'snapshots/384/receipt.json',permit['snapshot'])
    assert end['step']==384 and end['reason']=='endpoint'and end['digest']==permit['digest']==cross['last']
    for r in [0,1]:
        assert hashfile(out/f'steps/384-{r}.json')==permit['steps'][r]
        assert read(out/f'steps/384-{r}.json')['step']==384
        assert read(out/f'done-{r}.json')['last']==permit['digest']
    assert (permit['frozen_arms'],permit['safety'],permit['diverse'])==(UPSTREAM,ADMIT,DIVERSE)
    lst=read(RUN/'segments'/permit['training_segment']/'lease-final.json')
    assert lst['full_handoff_check']and lst['outcome']=='TRAINED'
    return claim['adapter_model.safetensors']

def question_batch(ui,questions):
    """Only an unaltered question string is visible. Its SHA is used only for linkage."""
    out={}
    assert len(questions)==675 and len(set(questions.values()))==675
    for qid,q in questions.items():
        assert th(q)==qid
        task=jobs.render(*ui.question(q))
        assert len(task['ids'])+256<=4096
        coordinates.check_blind(ui,task,q,0,qid)
        out[key(QK,qid)]=task
    assert len(set(v['sha'] for v in out.values()))==len(out)==675
    return out
def expand(queries,cand,edges,extra):
    """Rejoin only the signed brief 108 held as reporting rows, without loading a vote."""
    assert len(queries)==675 and len(cand)==1557 and len(edges)==1168 and len(extra)==108
    assert Counter(r['panel'] for r in edges.values())=={p:v for p,v in PANEL_COUNT.items() if p!='brief'}
    lookup={};seen=set()
    for cid,r in cand.items():
        assert set(r)=={'qid','panel','group','slot','key','text','digest'}
        assert r['qid'] in queries and th(r['text'])==r['digest']
        z=(r['panel'],r['group'],r['slot'])
        assert z not in lookup
        lookup[z]=cid
    result=dict(edges)
    for r in extra:
        assert set(r)=={'pair_id','group','slots'}and r['pair_id']not in result and 5 in r['slots']
        ids=[lookup['diverse',r['group'],j]for j in r['slots']]
        result[r['pair_id']]=dict(panel='brief',slots=r['slots'],group=r['group'],cids=ids,qid=cand[ids[0]]['qid'])
    by_panel=defaultdict(set)
    for k,r in result.items():
        assert set(r)=={'panel','slots','group','cids','qid'}
        assert len(set(r['slots']))==len(r['slots'])==len(r['cids'])==2
        group='diverse' if r['panel']=='brief' else r['panel']
        if group=='diverse':assert (5 in r['slots'])==(r['panel']=='brief')
        assert [lookup[group,r['group'],j]for j in r['slots']]==r['cids']
        assert all(cand[c]['qid']==r['qid']for c in r['cids'])
        by_panel[group,r['group']].add(tuple(sorted(r['slots'])))
        seen.update(r['cids'])
    assert len(result)==1276 and seen==set(cand)
    assert len({(r['panel'],r['group'],tuple(sorted(r['slots'])))for r in result.values()})==len(result)
    for k,g in by_panel:
        slots=sorted(v[2]for v in lookup if v[:2]==(k,g))
        assert by_panel[k,g]==set(combinations(slots,2))
    assert Counter(k for k,g in by_panel)==dict(closed=384,public=272,anchor=4,pool=15,diverse=24)
    assert {v['qid']for v in result.values()}==queries.keys()
    diverse={v['qid']for v in result.values() if v['panel']=='diverse'}
    assert len(diverse)==24 and all(len(diverse&{v['qid']for v in result.values()if v['panel']==p})==n for p,n in [('public',9),('pool',15)])
    return result
def expected(qid,edge,arm):
    return key('compare',qid,edge,arm)
def natural_body(ui,ids,at):
    """Locate the body before the exact first score marker. Never rebuild its text by encoding a new prefix."""
    string=ui.decode(eosfree(ids));at0=at[0]
    start=next(re.finditer(r'(?<!\w)Score A:',string)).start()
    check=string[:start]
    if not check.strip():return []
    # A space before inline Score can be in the very same token. As in PairCal,
    # take the longest complete token prefix fully contained in the non-marker text.
    for x in range(at0,-1,-1):
        if check.startswith(ui.decode(ids[:x])):return ids[:x]
    raise AssertionError('decode of the empty prefix failed')
def direction_index(questions,edges):
    assert set(questions)=={r['qid']for r in edges.values()}
    labels={k:r['panel'] for k,r in edges.items()}
    slots={expected(r['qid'],k,j):(k,j)for k,r in edges.items()for j in [0,1]}
    assert len(slots)==2552 and Counter(labels.values())==PANEL_COUNT
    return labels,slots
def by_order(index,outputs):
    panels,directions=index
    assert outputs.keys()==directions.keys()
    rows={k:[None,None]for k in panels}
    for k,rec in outputs.items():
        if rec['u']is None:
            assert rec['Z']is rec['digits']is None
            continue
        edge,j=directions[k]
        assert rec['digits']is not None and len(rec['u'])==len(rec['Z'])==len(rec['digits'])==2
        rows[edge][j]=dict(u=rec['u'],Z=rec['Z'])
    return gates.eval_measure(rows,panels)
def reduction(index,outputs,seal,reveal):
    # The reveal callable is the only entry to the labels and incumbent scores. No partial-panel inference.
    assert seal['outputs']==idh(outputs) and seal['index']==idh(index)
    pred,health=by_order(index,outputs)
    assert len(pred)==1276
    for i,v in health.items(): assert v['n']==gates.FLOOR[i][0]
    data=reveal()
    assert set(index[0])==set(pred)
    verdict=gates.reduce_all(pred,*data)
    return dict(health=health,verdict=verdict,edges=pred,measure_sha=seal['outputs'])
def final_report(verified,report,monitor,diagnostic):
    if not verified or not report or not monitor or not diagnostic:return 'INCOMPLETE'
    healthy=all(r['pass_read'] for r in report['health'].values())and monitor['route']!='MODEL_INSTRUMENT_FAIL'
    assert len(report['verdict']['separate'])==4
    return gates.overall(True,healthy,*report['verdict']['separate'],monitor['route']=='MONITOR_PASS')
