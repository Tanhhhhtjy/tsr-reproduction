"""Synthetic pack with the exact historical panel schema. Never reads existing items."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import panel_archive as a
from check_episode import files,negative
import panel_math as g
import copy
def build():
    qs,c,el,ex,v,t,(closed,pub,anc,groups,feas,slots,votes,div)=files()
    edges=a.expand(qs,c,el,ex)
    labels={};old={};controls={n:{'public':{'1':{'per_pair':{}}}}for n in ['raw_D','Cal_D']}
    for r in closed:
        for i,(k,w) in enumerate(r['views']):
            labels[k]=dict(source=r['source'],winner=w,style='dual_back'if r['dual']else 'natural_cot'if r['natural']else 'short',
                family='xor'if r['discrete']else 'sheets',variant=i)
            old[k]=dict(delta=(1-2*w)*(1 if r['base']or i==1 else -1))
    for r in pub:
        labels[r['pid']]={k:r[k]for k in ('source','near','long','short','winner')}
        old[r['pid']]=dict(correct=r['untrained'])
        for s,tag in [('raw_D','raw'),('Cal_D','cal')]:
            controls[s]['public']['1']['per_pair'][r['source']]=[r[tag]]
    for k,j in anc.items():
        labels[k]=dict(source='anchor-'+k,winner=j);old[k]={}
    for k in [k for k,x in edges.items()if x['panel']=='pool']:
        labels[k]={};old[k]={}
    for k,r in div.items():r.update(group=edges[k]['group'],slots=edges[k]['slots'])
    values=dict(labels=labels,base=old,controls=controls,agreed=votes,cohorts=dict(feasible_pool_ids=feas),
          lengths=dict(pool=[dict(id=x,slots=slots[x])for x in slots]+[dict(id='suppressed',slots=[])]),diverse=div)
    return qs,values,edges,(closed,pub,anc,groups,feas,slots,votes,div)
def test():
    hidden_cpu()
    qs,labels,edges,ref=build()
    bad=[]
    negative(lambda:a.indexes_for({}),bad)
    negative(lambda:a.question_only(dict(evaluation_only=True,source_arms=['discard-48'])),bad)
    negative(lambda:a.for_comparisons({},qs,{},{}),bad)
    negative(lambda:a.decode_after_seal({},None,edges,({},{}),{}),bad)
    rc=list(a.rebuild(labels,edges))
    rc[0].sort(key=lambda x:int(x['source'][1:]))
    assert tuple(rc)==ref
    flipped=copy.deepcopy(labels)
    flipped['labels']['C0-1']['variant']=0
    negative(lambda:a.rebuild(flipped,edges),bad)
    flow=copy.deepcopy(labels);flow['diverse']['V2']['brief']=True
    negative(lambda:a.rebuild(flow,edges),bad)
    lengths=copy.deepcopy(labels);lengths['cohorts']['feasible_pool_ids'].pop()
    negative(lambda:a.rebuild(lengths,edges),bad)
    notes={k:[]for k in qs}
    assert a.sane_notes(qs,dict(count=675,digest=idh(notes)),notes)
    notes[next(iter(notes))]=[22]*129
    assert not a.sane_notes(qs,dict(count=675,digest=idh(notes)),notes)
    report=dict(real_panel_reads=0,synthetic_inputs=True,complete_separation=True,negative_controls=len(bad),
       closed=len(rc[0]),public=len(rc[1]),mechanical=len(rc[2]),pool=len(rc[3]),diverse=len(rc[-1]),feasible=len(rc[4]),
       code={n:hashfile(HERE_F/n)for n in ['panel_archive.py','check_archive.py','check_episode.py','panel_episode.py']})
    write(CHECK/'archive.json',report);print(compact(report))
if __name__=='__main__':test()
