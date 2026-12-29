"""A blind question pass, a reference-only isolated claim pass, then both candidate orders.
The upstream candidate table can be read only after note bytes are sealed. No outcome join here.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import panel_episode as epi,panel_archive as archive,cache3,jobs,coordinates
EV=RUN/'evaluation'
def config():
    hidden_cpu()
    x=read(EV/'access.json')
    epi.demand_last(x,RUN)
    return x
def monitor():
    h,p,dlg,m,base=cache3.pre()
    assert set(m)=={'human','program'} and all(len(s)==len(set(s))==32 for s in m.values())
    return {k:base[k]for ds in m.values()for k in ds}
def mt(k):
    return jobs.qid(k,T)
def mq(k,j):return jobs.bid(k,'monitor',j,U)
def first(ui,qs,mr):
    a=epi.question_batch(ui,qs)
    for k,x in mr.items():
        q=x['question']
        u=jobs.render(*ui.question(q));coordinates.check_blind(ui,u,q,0,k)
        a[mt(k)]=u
    assert len(a)==739 and len(set(x['sha']for x in a.values()))==739
    assert not any(x['slots']for x in a.values())
    return a
def prepare():
    permit=config()
    assert not (RUN/'seals'/(T+'.json')).exists()
    q=archive.question_only(permit)
    ui=jobs.interface()
    a=first(ui,q,monitor())
    m=cache3.make_batches(T,a)
    write(EV/'seals/first-input.json',dict(count=m['count'],questions=idh(q),candidate_access=False,sha=hashfile(RUN/'inputs'/T/'manifest.json')))
    print('first',m['count'],len(m['order']))
def participants():
    # This registry is available after the Q barrier. No votes or old scores in the join.
    ar=read(EV/'registry.json')
    assert ar['sha']==hashfile(EV/'work.json')
    t=read(EV/'work.json')
    return (t[x]for x in ('notes','monitor_notes','candidates','pairs'))
def claim_map(notes,aux,cand,mr):
    which={};main=set();added=set()
    for y in cand.values():
        if notes[y['qid']]['kind']=='Reference':
            k=jobs.cid(y['text'],V)
            assert which.setdefault(k,y['text'])==y['text']
            main.add(k)
    for k,t in mr.items():
        if aux[k]['kind']=='Reference':
            for text in t['candidates']:
                kk=jobs.cid(text,V)
                assert which.setdefault(kk,text)==text
                added.add(kk)
    return which,dict(panel=len(main),monitor=len(added),shared=len(main&added),deduplicated=len(which))
def ensure_short(ui,question):
    # Hash binding and slot boundaries are tested in jobs.paired for both orders.
    assert question and not any(c in question for c in ['<|im_end|>','<|im_start|>'])
def second(ui,qs,notes,aux,cand,edges,mr,claims):
    rows={};metadata={};calls=set()
    def build(key,q,z,aa,monitor_case=False):
        ref=z['kind']=='Reference'
        vals=None
        if ref:
            ka=[jobs.cid(t,V)for t in aa]
            calls.update(ka);vals=[claims[t]['ids']for t in ka]
        r=jobs.paired(ui,key,'monitor' if monitor_case else 'evaluation',U,q,aa,z,vals)
        for j,(cid,entry)in enumerate(r):
            call=mq(key,j) if monitor_case else epi.expected(th(q),key,j)
            assert call not in rows and (not monitor_case or call==cid)
            assert len(entry['ids'])+layout.LIMITS[entry['kind']]<=4096
            rows[call]=entry
            metadata[call]=dict(slot=j,claim_ids=ka[::1-2*j]if ref else [],route=entry['kind'],question=th(q),monitor=monitor_case,key=key)
    for k,row in sorted(edges.items()):
        qi=row['qid'];a=[cand[c]['text']for c in row['cids']]
        build(k,qs[qi],notes[qi],a)
    for k,d in sorted(mr.items()):
        build(k,d['question'],aux[k],d['candidates'],True)
    assert len(rows)==2680 and calls==set(claims)
    return rows,metadata
def process(stage):
    assert stage in (T,V,U)
    permit=config()
    assert cache3.seal(stage)
    if stage==U:
        assert len(cache3.rowset(U))==2680
        print('all compared, no label join')
        return
    q=archive.question_only(permit);ui=jobs.interface()
    mr=monitor()
    if stage==T:
        raw=cache3.rowset(T)
        assert len(raw)==739 and hashfile(RUN/'inputs'/T/'manifest.json')==read(EV/'seals/first-input.json')['sha']
        notes={k:layout.note(ui,raw[epi.key(epi.QK,k)]['ids'])for k in q}
        aux={k:layout.note(ui,raw[mt(k)]['ids'])for k in mr}
        tape={k:t['ids']for k,t in notes.items()}
        keyseal=EV/'seals/questions.json'
        write(keyseal,dict(adapter=permit['adapter'],n=675,monitor=64,note_hash=idh(tape),full_note_hash=idh(notes),
            input=hashfile(RUN/'inputs'/T/'manifest.json'),raw=hashfile(RUN/'seals'/(T+'.json'))))
        receipt=dict(count=675,seal_file=hashfile(keyseal),digest=idh(tape))
        c,e=archive.for_comparisons(permit,q,receipt,tape)
        write(EV/'work.json',dict(notes=notes,monitor_notes=aux,candidates=c,pairs=e))
        write(EV/'registry.json',dict(sha=hashfile(EV/'work.json'),n=len(e),candidates=len(c),permit=idh(permit)))
        texts,counts=claim_map(notes,aux,c,mr)
        rows={}
        for k,t in texts.items():
            a=jobs.render(*ui.extract(t))
            coordinates.check_extract(ui,a,t)
            rows[k]=a
        m=cache3.make_batches(V,rows)
        write(EV/'claims-structure.json',counts)
        print('unique candidate-only material',len(rows),len(m['order']))
    if stage==V:
        notes,aux,c,e=participants()
        raw=cache3.rowset(V)
        spans={k:layout.take_claim(ui,r['ids'])for k,r in raw.items()}
        write(EV/'claims.json',spans)
        a,links=second(ui,q,notes,aux,c,e,mr,spans)
        m=cache3.make_batches(U,a)
        write(EV/'links.json',links)
        print('second input seal',len(a),len(m['order']))
if __name__=='__main__':
    if sys.argv[1]=='--prepare':prepare()
    else:process(sys.argv[1])
