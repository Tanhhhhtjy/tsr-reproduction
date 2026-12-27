"""Finite, worst-case bounds from step counts; no unobservable sign assignment is assumed."""
import sys,collections,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
prev=load('earlier');locks=load('prior-order-evidence')
dat=json.loads(take(C/'prior-order.json',locks['rows']))
group=json.loads(take(C/'earlier-rows.json',prev['raw_rows']))
def index(arm):
    by={v['i']:v for v in dat[arm]}
    assert len(by)==len(dat[arm])==prev['arms'][arm]['sources']['n_pairs']
    return by
f=index('Mf0');late=index('M1')
def rank0(arm):return {u['i']for u in dat[arm]if u['rank']==0}
def bounds(arm,ids):
    count=collections.Counter(x['step']for x in dat[arm]if x['i']in ids)
    assert ids<=rank0(arm) and sum(count.values())==len(ids)
    ks={x['step']:x['k'] for x in group[arm]}
    return dict(n=len(ids),lower=sum(max(0,k+count[t]-4) for t,k in ks.items()),upper=sum(min(k,count[t])for t,k in ks.items()),
             all_four_rows=sum(count[t]for t,k in ks.items()if k==4),all_zero_rows=sum(count[t]for t,k in ks.items()if k==0),
             steps=len(count))
def compare(idx):
    bef=bounds('Mf0',idx);aft=bounds('M1',idx)
    return dict(n=len(idx),early=bef,late=aft,ids=sorted(idx),net=[aft['lower']-bef['upper'],aft['upper']-bef['lower']])
def tail():
    archives['transfer']='45f015a9c587ae67f4c5b2d9c1784e1c1b2cc5551d6c83d8e26f25861cff7408'
    current={r['i']:r for r in load('schedule')if not r['step']}
    assert len(current)==29
    old_set=old('pair-shift','inputs/mapping.json')
    side=old('history-read','inputs/mapping.json')
    other=old('transfer','inputs/mapping.json')
    ds={'H_R':{x['q'] for x in old_set.values()},'H_B_unused':{x['prompt']for x in side.values()},'transfer':{x['question']for x in other.values()}}
    raw=origin('data/iter1/D1/train.json').splitlines()
    remaining={i:sha(json.loads(raw[t['j']])['prompt'].encode())for i,t in current.items()}
    assert set(old_set).isdisjoint(set(map(str,current)))
    return dict(total=len(remaining),prompts=len(set(remaining.values())),programs={k:dict(unique_questions=len(x),match=len(x&set(remaining.values())))for k,x in ds.items()})
def main():
    x=set(f)&set(late);assert all(f[i]['q']==late[i]['q']for i in x)
    R={i for i in x if f[i]['R']==late[i]['R']};same={i for i in R if f[i]['H']==late[i]['H']}
    unch={i for i in R if late[i]['source']=='Mi'}
    tie={i for i in R if late[i]['source']=='Mf'and f[i]['score']==late[i]['score']}
    promoted={i for i in R if late[i]['source']=='Mf'and f[i]['score']<late[i]['score']}
    assert R==unch|tie|promoted
    focus=rank0('Mf0')&rank0('M1')
    v=R&focus
    fresh={i for i in v if f[i]['fresh']and late[i]['fresh']}
    tailpart={i for i in v if f[i]['step']>131//3 and late[i]['step']>144//3}
    shared={'paired':v,'current':unch&v,'same':same&v,'future_tie':tie&v,'future_higher':promoted&v,'fresh':fresh,'later':tailpart,
            'both_later_fresh':tailpart&fresh}
    marg={'M1':dict(common=x,common_R=R,same_text=same,current=unch,tie=tie,up=promoted,
        own_input_seen_by_Mf0={i for i in x if f[i]['step']},own_input_dropped_from_Mf0={i for i in x if not f[i]['step']},
        own_input_absent_from_Mf0=set(late)-x),
        'Mf0':dict(common=x,common_R=R,same_text=same,current=unch,tie=tie,up=promoted,not_admitted_M1=set(f)-x)}
    reports={}
    for a,b in [('M1',late),('Mf0',f)]:
        m=marg[a]
        for tag in ['Mi','Mf']:m['own_source_'+tag]={i for i,t in b.items()if t['source']==tag}
        m['fresh_prompt']={i for i,t in b.items()if t['fresh']}
        m['all']=rank0(a)
        reports[a]={name:bounds(a,ids&rank0(a))for name,ids in m.items()}
    out={k:compare(z)for k,z in shared.items()}
    summary=dict(intersection=dict(common_index=len(x),same_R=len(R),same_text=len(same),current=len(unch),future_tie=len(tie),
        future_higher=len(promoted),both_rank_zero=len(focus),same_R_rank_zero=len(v)),paired=out,marginal=reports,other_tail=tail(),
        footnotes=['source label Mi means M0 in iter0','strictly positive means greater relative movement from the fixed reference; not quality','logical ranges, not uncertainty intervals'],pins=files,script=scripts('shared.py'))
    make('shared',summary)
    print(summary['intersection'],summary['other_tail'])
    for k,r in out.items():print(k,r['n'],*[ (r[tag]['lower'],r[tag]['upper'])for tag in ('early','late')],r['net'])
    for k,x in reports.items():print(k,{t:(a['n'],a['lower'],a['upper'])for t,a in x.items()})
main()
