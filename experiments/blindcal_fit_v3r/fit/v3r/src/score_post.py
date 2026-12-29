"""Verify raw endpoint tapes before opening any correctness labels. No cache or score-based pair selection."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import measure_barrier as steps
from measure_barrier import EV
import audit_io,cache3,jobs,layout,coordinates
import panel_episode as ep, panel_archive as arch,paired_monitor as mon
import check_panels,independent_panels
def read_direction(ui,row,a,route,claims=None):
    assert row['layout']==a['layout']and idh(row['ids'])==a['ids'] and a['full_argmax']
    result=dict(tokens=len(row['ids']),stop=row['stop'],body=None,text=None,digits=None,u=None,u1=None,Z=None,kind=route,claims=claims)
    assert row['cap']==layout.LIMITS[route] and (row['stop']=='EOS' or row['stop']=='CAP'and len(row['ids'])==row['cap'])
    if not a['valid']:return result
    assert list(ui.coordinates('B',row['ids']))==a['coord']
    body=ep.natural_body(ui,row['ids'],a['coord'])
    result.update(body=body,text=ui.decode(body),at=a['coord'],digits=[p['digit']for p in a['scores']],Z=[p['Z']for p in a['scores']],
                  u=[p['u3'] for p in a['scores']],u1=[p['u1']for p in a['scores']],independent_u=[p['u3']for p in a['scalar']])
    return result
def check_bindings(ui,permit,qs,mr):
    counts={}
    for st in (T,V,U):
        x=audit_io.replay_stage(st)
        assert x['seal']==read(RUN/'controls'/(st+'.json'))['seal']
        counts[st]=x
    qin=steps.first(ui,qs,mr)
    assert qin==cache3.inputs(T)
    nr,pr,c,e=steps.participants()
    blind=cache3.rowset(T)
    assert nr=={k:layout.note(ui,blind[ep.key(ep.QK,k)]['ids'])for k in qs}
    assert pr=={k:layout.note(ui,blind[steps.mt(k)]['ids'])for k in mr}
    seen={k:y['ids']for k,y in nr.items()}
    rec=dict(count=len(seen),digest=idh(seen),seal_file=hashfile(EV/'seals/questions.json'))
    assert (c,e)==arch.for_comparisons(permit,qs,rec,seen)
    texts,span=steps.claim_map(nr,pr,c,mr)
    assert span==read(EV/'claims-structure.json')
    ci=cache3.inputs(V)
    assert set(ci)==set(texts)
    for k,a in texts.items():coordinates.check_extract(ui,ci[k],a)
    claims=read(EV/'claims.json')
    assert claims=={k:layout.take_claim(ui,r['ids'])for k,r in cache3.rowset(V).items()}
    pairs=cache3.inputs(U)
    links=read(EV/'links.json')
    assert steps.second(ui,qs,nr,pr,c,e,mr,claims)==(pairs,links)
    assert len(pairs)==2680
    cnt=Counter()
    for code,d in links.items():
        j=d['slot'];k=d['key']
        if d['monitor']:
            q=mr[k]['question'];ab=mr[k]['candidates'];nt=pr[k]
        else:
            q=qs[e[k]['qid']];ab=[c[t]['text']for t in e[k]['cids']];nt=nr[e[k]['qid']]
        ab=ab[::1-2*j]
        assert th(q)==d['question'] and pairs[code]['kind']==d['route']
        use_ref=nt['kind']=='Reference'
        assert d['claim_ids']==([jobs.cid(s,V)for s in ab]if use_ref else [])
        assert use_ref==(pairs[code]['kind']=='B_obj')
        coordinates.check_B(ui,pairs[code],q,nt['value_ids']if use_ref else nt['ids'],*ab,[claims[x]['ids']for x in d['claim_ids']]if use_ref else None)
        cnt[d['route']]+=1
    check=dict(verified=True,q_count=len(qin),panel_questions=len(qs),monitor_questions=len(mr),c_count=len(texts),b_count=len(pairs),
        total=len(qin)+len(texts)+len(pairs),evidence=counts,panel_q=Counter(x['kind']for x in nr.values()),
        monitor_q=Counter(x['kind']for x in pr.values()),second=cnt,c=span,panel_natural_failures=Counter(x['reason']for x in nr.values()),
        all_candidate_swaps=True,cross_slot_transfers=0,first_candidate_access=0,gap_source='only natural digit logits',
        full_argmax_tokens=sum(t['tokens']for t in counts.values()),logits_bytes=sum(t['bytes']for t in counts.values()))
    write(EV/'seals/bindings.json',check)
    return e,claims,links,check
def reports(ui,edges,claims,links,counts,permit):
    idx=ep.direction_index(arch.question_only(permit),edges)
    current=cache3.rowset(U)
    readouts=read(RUN/'audit'/(U+'-directions.json'))
    outputs={};final={};initial={}
    for code in sorted(readouts):
        l=links[code]
        refs=[claims[x]['value']for x in l['claim_ids']] if l['claim_ids'] else None
        t=read_direction(ui,current[code],readouts[code],l['route'],refs)
        if l['monitor']:
            k=l['key']+'/'+mon.ORDERS[l['slot']];final[k]=t
        else:outputs[code]=t
    assert len(outputs)==len(idx[1])==2552 and len(final)==128
    before=cache3.rowset(B);base=read(RUN/'audit'/(B+'-directions.json'))
    values=read(COLD/'claims.json');mr=steps.monitor()
    for k,d in mr.items():
        for j,name in enumerate(mon.ORDERS):
            code=jobs.bid(k,'base',j)
            kind=base[code]['route']
            refs=[values[jobs.cid(text,C)]['value']for text in d['candidates'][::1-2*j]]if kind=='B_obj'else None
            initial[k+'/'+name]=read_direction(ui,before[code],base[code],kind,refs)
    assert set(initial)==set(final)
    predictions,health=ep.by_order(idx,outputs)
    write(EV/'panel-readings.json',outputs)
    write(EV/'panel-edges-unlabeled.json',predictions)
    write(EV/'monitor-readings.json',dict(before=initial,after=final))
    write(EV/'instruments.json',health)
    seal=dict(model=permit['adapter'],ledger_verified=True,index=idh(idx),outputs=idh(outputs),edges=idh(edges),predictions=idh(predictions),
              raw_count=3227+counts['c']['panel'],unique_panel_c=counts['c']['panel'],all_count=counts['total'],
              bindings=hashfile(EV/'seals/bindings.json'),monitor=hashfile(EV/'monitor-readings.json'),instrument=idh(health))
    write(EV/'seals/outputs.json',seal)
    return idx,outputs,initial,final,seal
def diagnostics(edges,data,report,claims,links,notes):
    q=report['edges'];by=defaultdict(list);label_rows={};closed,pk,aa,pool,fg,slots,sv,ds=data
    for row in closed:
        for i,(k,y)in enumerate(row['views']):
            label_rows[k]=dict(kind='closed',source=row['source'],variant=i,winner=y,pass_view=ep.gates.right(q[k]['delta'],y))
    for r in pk:label_rows[r['pid']]=dict(kind='public',source=r['source'],winner=r['winner'],pass_view=ep.gates.right(q[r['pid']]['delta'],r['winner']))
    for k,y in aa.items():label_rows[k]=dict(kind='anchor',winner=y,pass_view=ep.gates.right(q[k]['delta'],y))
    for k,e in edges.items():
        label_rows.setdefault(k,dict(kind=e['panel']))
        label_rows[k].update(qid=e['qid'],route=notes[e['qid']]['kind'],**q[k])
        by[e['panel']].append(k)
    assert len(label_rows)==1276
    closed_good=sum(x['pass_view']for x in label_rows.values()if x['kind']=='closed')
    route=Counter((x['kind']+'-'+x['route'])for x in label_rows.values())
    return label_rows,dict(closed_views_correct=closed_good,panel_routes=route,public_non_ties=sum(q[v['pid']]['delta']not in (None,0)for v in pk),
        anchor_double=sum(all((q[k][fn]is not None and q[k][fn]*(1-2*(y^i))>0)for i,fn in enumerate(['f','r']))for k,y in aa.items()),
        per_panel=ep.PANEL_COUNT)
def main():
    clear_devices()
    permit=steps.config();ui=jobs.interface()
    qs=arch.question_only(permit)
    edges,claims,links,counts=check_bindings(ui,permit,qs,steps.monitor())
    index,outputs,before,after,seal=reports(ui,edges,claims,links,counts,permit)
    # Unique label-unblinding boundary for this run. Verification on rerun uses the resulting local snapshot.
    frozen=EV/'authorized-join.json'
    if frozen.exists():
        t=read(frozen);assert t['seal']==idh(seal)
        ar=t['archive'];data=arch.rebuild(ar,edges)
    else:
        data,ar=arch.decode_after_seal(permit,seal,edges,index,outputs)
        write(frozen,dict(seal=idh(seal),archive=ar,at=utc()))
    report=ep.reduction(index,outputs,seal,lambda:data)
    m=read(HROOT/'monitor.json')
    h,p,*_=cache3.pre()
    watch=mon.monitor(m,h,p,before,after,'endpoint')
    alternate=independent_panels.check(index,outputs,data,ar,edges,report,report['health'])
    monitor=independent_panels.recheck_monitor(m,h,p,before,after,watch)
    notes=read(EV/'work.json')['notes']
    rows,detail=diagnostics(edges,data,report,claims,links,notes)
    write(EV/'judgments.json',rows)
    write(EV/'monitor.json',watch)
    write(EV/'panels.json',report['verdict'])
    route=ep.final_report(True,report,watch,detail)
    healthy=all(r['pass_read']for r in report['health'].values())
    panel=ep.gates.overall(True,healthy,*report['verdict']['separate'],True)
    assert route==mon.final_joint(panel,watch['route'],True)
    result=dict(complete=True,route=route,panel_only=panel,independent=alternate,monitor=monitor,diagnostics=detail,
       digests={n:hashfile(EV/n)for n in ('seals/bindings.json','seals/outputs.json','monitor.json','panels.json','instruments.json','judgments.json','authorized-join.json')})
    write(EV/'decision.json',result)
    print(compact(result));print(compact({k:report['verdict'][k]for k in ['closed','public','public_correct','pool','separate']}))
if __name__=='__main__':main()
