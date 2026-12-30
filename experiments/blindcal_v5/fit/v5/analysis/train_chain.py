"""Independent CPU receipts-only continuity check. No weights are deserialized."""
import datetime,os,sys,json,math,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from summary import A,J,R,D,PF,PD,sha,get,atom,iso
F=R/'training/formal';S=R/'segments'
def inspect(terminal):
    assert not os.environ.get('CUDA_VISIBLE_DEVICES')
    assert sha(J/'protocol.json')==PF and sha(D/'protocol.json')==PD
    th=sha(R/'training/trainer.json')
    assert th==get(J/'fit-admission.json')['trainer']
    agents={int(p.parent.parent.name):get(p)for p in sorted(S.glob('[0-9][0-9]/signals/permit.json'))}
    assert agents and terminal
    ns=list(agents);fresh=agents[ns[0]]['fresh']
    offsets=[a['offset'] for a in agents.values()]
    assert offsets[0]==0 and offsets==sorted(set(offsets)) and max(offsets)<384
    assert len({x['lease'] for x in agents.values()})==len(agents)
    for n,x in agents.items():
        assert x['protocol']==PF and x['d5']==PD and x['steps']==384 and x['segment']==n
        assert x['accepted'] and x['fit']and x['backend']=='adamw_fused'
        assert x['trainer']==th and x['fresh']==fresh
    proof={}
    for rank in [0,1]:
        pre=agents[ns[0]]
        r=get(F/f'ready-{rank}.json')
        assert r['fresh']==fresh and r['trainer']==th and r['optimizer']=='AdamW fused=True'and not r['offload']
        assert r['lease']==pre['lease'] and r['n_params']==12582912 and r['memory']=='CUDA' and r['threads']==1
        start=get(F/f'start-{rank}.json')
        assert start['initial']==fresh and start['seed']==20261130 and start['lease']==pre['lease']
        for n,k in zip(ns,ns[1:]):
            pre,again=agents[n],agents[k]
            i=again['offset'];sd=F/'snapshots'/str(i);res=get(sd/'receipt.json')
            assert sha(sd/'state.pt')==res['sha'] and res['step']==i and res['reason']=='lease'
            prior=get(S/f"{n:02d}/signals/{pre['lease']}-{rank}-train.json")
            assert prior['step']==i and prior['stamp']==res['digest']
            ref=R/'training/runtime'/again['lease']/f'resume-{rank}.json'
            loaded=get(ref)
            assert loaded['loaded'] and loaded['optimizer']=='cuda' and loaded['prior']==res
            assert loaded['trainer']==th and loaded['initial']==fresh
            proof[str(i)+'/'+str(rank)]=sha(ref)
    totals={};end=384
    if terminal:
        assert set((F/'steps').glob('*.json'))=={F/'steps'/f'{n:03d}-{rank}.json'for n in range(1,385)for rank in (0,1)}
    for seg,offset,hi in zip(ns,offsets,offsets[1:]+[end],strict=True):
        lo=offset+1
        a=agents[seg];spent=[];alloc=0;reserved=0
        for i in range(lo,hi+1):
            lane=[get(F/'steps'/f'{i:03d}-{rank}.json')for rank in (0,1)]
            assert lane[0]['signature']==lane[1]['signature'] and lane[0]['stats']==lane[1]['stats']
            for rank,t in enumerate(lane):
                assert t['step']==i and t['segment']==seg and t['rank']==rank and t['lease']==a['lease']
                assert t['uuid']==a['uuid'][rank] and t['stats']['all_states_cuda']
                assert 0<t['seconds']<2100
                alloc=max(alloc,t['peak_allocated']);reserved=max(reserved,t['peak_reserved'])
            spent.append(max(t['seconds']for t in lane))
        totals[str(seg)]=dict(lo=lo,hi=hi,n=len(spent),median_seconds=statistics.median(spent),
                               wall_proxy_step_sum=math.fsum(spent),peak_allocated=alloc,peak_reserved=reserved)
    record=dict(trainer=th,initial=fresh,resume=proof,offsets=offsets,
                single_timeline=True,steps=end,n_receipts=2*end,hardware='CUDA AdamW fused=True',legs=totals)
    if terminal:
        access=get(R/'evaluation/access.json')
        assert access['fit_done'] and access['lease_return'] and access['source_arms']==['final-384']
        snap=get(F/'snapshots/384/receipt.json')
        assert snap['step']==384 and snap['reason']=='endpoint' and snap['trainer']==th
        assert sha(F/'snapshots/384/state.pt')==snap['sha']
        assert snap['digest']==access['digest']!=fresh
        for k in (0,1):
            y=get(S/f"{ns[-1]:02d}/signals/{agents[ns[-1]]['lease']}-{k}-train.json")
            assert y['stamp']==snap['digest'] and y['step']==384
            assert get(F/f'done-{k}.json')['last']==y['stamp']
        assert sha(F/'last/adapter_model.safetensors')==access['adapter']
        assert sha(R/'independent-training.json')==access['independent']
        record.update(endpoint=access['adapter'],state384=snap['sha'],digest=access['digest'],permission=sha(R/'evaluation/access.json'))
    return record
if __name__=='__main__':
    assert sys.argv[1:]==[]
    terminal=not sys.argv[1:]
    key=inspect(terminal)
    if terminal:atom(A/'train-chain.json',key)
    print(json.dumps(dict(steps=key['steps'],verified_resume=True,adapter=key.get('endpoint'),terminal=terminal)))
