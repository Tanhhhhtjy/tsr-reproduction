"""Conditional bindings to the original four retained panels. No side effects at import.
Only CPU, after an independently signed terminal fitting receipt. Only the label joiner
may open the controls, legacy blind votes, and truth after the prediction seal.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from panel_episode import ADMIT,DIVERSE,UPSTREAM,PANEL_COUNT,demand_last,expand,by_order
from check_panels import library,PAIR,SIGN
import panel_math
import math
BLIND=E/'judge-blind-checklist-20261227'
DIV=E/'judge-diverse-pool-20261212'
PAIRDIR=PAIR.parents[1]
U=DIV/'resumed'
SUP=SC/'supplement'
PP=PC/'src/panels.py'
def indexes_for(permit):
    hidden_cpu()
    # Fail here without an actual Fit, before stat'ing ANY evaluation source.
    demand_last(permit,RUN)
    proof=check_frozen(BLIND/'protocol.json',UPSTREAM)
    rows=proof['frozen_inputs']
    pins=check_frozen(BLIND/'stage0/pins.json',rows['stage0/pins.json'])
    meta=lambda p:str(p.relative_to(ROOT))
    assert pins[meta(SC/'closed-generator-audit/protocol-supplement.json')]==ADMIT
    assert pins[meta(U/'supplement.json')]==DIVERSE
    for p in (SC/'closed-generator-audit/protocol-supplement.json',U/'supplement.json'):
        assert hashfile(p)==pins[meta(p)]
    weights=check_frozen(PC/'protocol.json',pins[meta(PC/'protocol.json')])
    combined=dict(weights['pins'])
    for p,q in pins.items():
        if p in combined:assert combined[p]==q
        combined[p]=q
    return rows,combined
def open_one(path,pins):
    assert path.resolve()==path
    ref=pins[str(path.relative_to(ROOT))]
    raw=path.read_bytes()
    assert sha(raw)==ref
    return json.loads(raw) if path.suffix=='.json'else [json.loads(line)for line in raw.splitlines()]
def question_only(permit):
    files,_=indexes_for(permit)
    qs=check_frozen(BLIND/'private/questions.json',files['private/questions.json'])
    assert len(qs)==675 and all(th(s)==k for k,s in qs.items())
    return qs
def for_comparisons(permit,questions,note_receipt,notes):
    assert sane_notes(questions,note_receipt,notes)
    assert hashfile(RUN/'evaluation/seals/questions.json')==note_receipt['seal_file']
    sealed=read(RUN/'evaluation/seals/questions.json')
    assert sealed['adapter']==permit['adapter']and sealed['note_hash']==idh(notes)
    files,pins=indexes_for(permit)
    c,e=[check_frozen(BLIND/'private'/(t+'.json'),files['private/'+t+'.json'])for t in ['candidate','edges']]
    assert questions==question_only(permit)
    subset=open_one(U/'supplement.json',pins)
    live={x['key']:x['digest']for x in c.values()if x['panel']=='diverse'}
    assert len(live)==132 and live==subset['retained_candidate_text_sha256']
    assert live.keys().isdisjoint(subset['removed_keys'])
    # Select structural pair IDs only. Never read votes or old logits to decide eligibility.
    extras=[]
    for x in open_one(DIV/'inputs/pairs.jsonl',pins):
        pid=x['pair_id']
        if pid in subset['removed_pairs']:continue
        if 5 in x['slots']:extras.append({k:x[k]for k in ('pair_id','group','slots')})
        else:assert (e[pid]['panel'],e[pid]['slots'],e[pid]['group'])==('diverse',x['slots'],x['group'])
    full=expand(questions,c,e,extras)
    return c,full
def sane_notes(questions,note_receipt,notes):
    if len(questions)!=675 or set(questions)!=set(notes):return False
    return note_receipt['count']==675 and note_receipt['digest']==idh(notes) and all(
        type(t)is list and len(t)<=128 and all(type(j)is int and 0<=j<152064 and j not in END for j in t)
        for t in notes.values())
def rebuild(archive,edges):
    """Pure label reconstruction. Only exact string comparisons, signed historical labels, no new votes."""
    labels=archive['labels']
    previous=archive['base']
    refs=archive['controls']
    short=archive['diverse']
    assert len(labels)==975 and set(previous)==set(labels)
    assert set(edges)==set(labels)|set(short) and len(short)==301
    assert set(short).isdisjoint(labels)
    z=defaultdict(list);pk=[];anchors={};pool=defaultdict(dict)
    for k,x in edges.items():
        tag=x['panel']
        if tag in ('brief','diverse'):
            assert tuple(short[k]['slots'])==tuple(x['slots']) and short[k]['group']==x['group']
            assert short[k]['brief']==(tag=='brief')
            continue
        r=labels[k]
        if tag=='public':
            src=r['source']
            pk.append(dict(**r,pid=k,untrained=previous[k]['correct'],
                raw=refs['raw_D']['public']['1']['per_pair'][src][0],
                cal=refs['Cal_D']['public']['1']['per_pair'][src][0]))
        elif tag=='closed':z[r['source']].append((k,r))
        elif tag=='anchor':
            assert r['source'].startswith('anchor-')
            anchors[k]=r['winner']
        else:
            assert tag=='pool';pool[x['group']][tuple(x['slots'])]=k
    pk.sort(key=lambda x:int(x['source'].split('-')[-1]))
    closed=[]
    for key,rows in sorted(z.items()):
        rows.sort(key=lambda x:x[1]['variant'])
        assert [r['variant']for k,r in rows]==[0,1]
        assert len({(r['style'],r['family'])for k,r in rows})==1
        r=rows[0][1];vs=[(k,w['winner'])for k,w in rows]
        closed.append(dict(source=key,views=vs,dual=r['style'].startswith('dual_'),
            natural=r['style']=='natural_cot',discrete=r['family']in ('xor','majority','checksum'),
            base=all(panel_math.right(previous[k]['delta'],winner)for k,winner in vs)))
    slots={z['id']:z['slots']for z in archive['lengths']['pool']if z['id']in pool}
    assert len(pool)==len(slots)==15 and len(anchors)==4 and len(closed)==192 and len(pk)==272
    gs=archive['cohorts']['feasible_pool_ids']
    assert set(gs)=={g for g,v in slots.items()if any(r['nonblank'] and r['chars']<=2500 for r in v)}
    return closed,pk,anchors,pool,gs,slots,archive['agreed'],short
def decode_after_seal(permit,seal,edges,index,readings):
    # Only accepted after *all* score maps and logit digests have been verified and sealed.
    assert len(readings)==len(index[1])==2552 and len(edges)==1276
    assert set(readings)==set(index[1]) and set(edges)==set(index[0])
    assert set(index[0].values())==set(PANEL_COUNT)
    assert seal['index']==idh(index) and seal['outputs']==idh(readings) and seal['edges']==idh(edges)
    assert seal['raw_count']==3227+seal['unique_panel_c'] and seal['ledger_verified'] and seal['model']==permit['adapter']
    assert read(RUN/'evaluation/seals/outputs.json')==seal
    by_order(index,readings)
    _,pins=indexes_for(permit)
    load=lambda p:open_one(p,pins)
    data=dict(labels=load(PAIRDIR/'private/labels.json'),base=load(PAIRDIR/'formal/pairs-T3.json'),
              controls=load(SUP/'control-rows.json'),agreed=load(PAIRDIR/'formal/blind-join.json'),
              lengths=load(E/'judge-verify-then-score-20261206/public/truth.json'),cohorts=load(SUP/'cohorts.json'),
              diverse={r['pair_id']:r for r in load(U/'edges-T3.json')})
    return rebuild(data,edges),data
