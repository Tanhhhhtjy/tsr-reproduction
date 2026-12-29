"""Post-return check. All times are socket-controlled wall times, not estimates from FLOPs."""
from pathlib import Path
import datetime,math,json,hashlib
root=Path(__file__).resolve().parent
run=root.parent/'run'
d=run/'segments/06'
def read(p):return json.loads(p.read_bytes())
def lines(p):return [json.loads(x)for x in p.read_bytes().splitlines()]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def seconds(z):return datetime.datetime.fromisoformat(z).timestamp()
def cst(x):return datetime.datetime.fromtimestamp(x,datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec='milliseconds')
def audit():
    home=d/'devices';logs=d/'logs';ctrl=d/'records'
    grant=read(home/'granted.json');release=read(home/'return.json')
    assert release['outcome']=='MEASURE_COMPLETE' and release['lease']==grant['lease']
    cfg=read(root.parent/'recovery/approved-window.json')
    assert cfg['driver']==sha(root.parent/'recovery/socket_measure.py')
    assert release['exits']==[0,0] and cfg['max_seconds']==3300
    stages=('postq','postc','postb')
    events=lines(logs/'events.jsonl')
    chronology=[(x['event'],x['stage'],seconds(x['utc']))for x in events if 'stage'in x]
    expected=[(action,stage)for stage in stages for action in ('start_stage','end_shards','barrier_ok')]
    assert [(a,b)for a,b,t in chronology]==expected
    stamps=[t for a,b,t in chronology]
    assert all(x<y for x,y in zip(stamps, stamps[1:]))
    ready=grant['handshake']['ready'];go=grant['handshake']['go'];closed=release['socket_closed']
    assert go==grant['wall'] and go<min(grant['activation'])<=max(grant['activation'])<min(stamps)
    assert max(stamps)<min(release['requested'])<=max(release['requested'])<release['both_exited']<=closed
    assert 0<closed-go<=3300 and closed-go==release['elapsed']
    w=[lines(ctrl/f'worker-{i}.jsonl')for i in (0,1)]
    for a in w:
        assert seconds(a[0]['utc'])<ready and not a[0]['cuda_initialized']
        assert a[1]['start']>=go and a[1]['allocated']<=seconds(a[2]['utc'])
        assert a[3]['trainable']==0 and a[3]['weights']==cfg['adapter']
        assert a[-1]['no_saved_adapter']
    lanes=[lines(ctrl/f'rows-{i}.jsonl') for i in (0,1)]
    result={}
    seen=set()
    for i,phase in enumerate(stages):
        start,finish,barrier=stamps[3*i:3*i+3]
        tape=run/'seals'/f'{phase}.json'
        assert sha(tape)==read(run/'controls'/f'{phase}.json')['seal']
        tape=read(tape)
        totals=[];alloc=[];reserved=[];tokens=0
        for rank,lane in enumerate(lanes):
            group=[v for v in lane if v['stage']==phase]
            for v in group:
                assert v['lease']==grant['lease'] and v['k']not in seen and v['row']==tape['rows'][v['k']]['row']
                assert tape['batches'][v['batch']]==v['receipt']
                seen.add(v['k'])
                tokens+=len(v['row']['ids'])
            tot=[read(run/'raw'/phase/k/'receipt.json')for k in sorted(set(z['batch']for z in group))]
            assert all(t['rank']==rank and start<=seconds(t['start'])<=seconds(t['end'])<=finish for t in tot)
            alloc.extend(t['max_allocated']for t in tot)
            reserved.extend(t['max_reserved']for t in tot)
            assert len(group)==w[rank][4+i]['persisted']
            totals.append(dict(shards=len(tot),directions=len(group),compute_s=math.fsum(t['seconds']for t in tot)))
        assert sum(t['shards']for t in totals)==len(tape['batches'])
        assert sum(t['directions']for t in totals)==len(tape['rows'])
        result[phase]=dict(start=cst(start),finished_writes=cst(finish),sealed=cst(barrier),elapsed_s=finish-start,
                           barrier_s=barrier-finish,directions=len(tape['rows']),tokens=tokens,n_batches=len(tape['batches']),
                           lanes=totals,token_s=tokens/(finish-start),max_allocated_gib=max(alloc)/2**30,max_reserved_gib=max(reserved)/2**30)
    assert len(seen)==sum(v['directions']for v in result.values())
    covered=read(run/'evaluation/seals/bindings.json')
    assert covered['total']==len(seen)and sum(v['tokens']for v in result.values())==covered['full_argmax_tokens']
    return dict(ready=cst(ready),go=cst(go),activated=[cst(t)for t in grant['activation']],
        time_to_protected_s=[z[1]['allocated']-go for z in w],clock_release=cst(release['both_exited']),clock_socket_close=cst(closed),
        elapsed_s=closed-go,gpu_hours=(closed-go)/1800,unused_s=3300-(closed-go),details=result,
        readings=len(seen),never_updated=True,ready_before_handshake=True,auth=sha(root.parent/'recovery/approved-window.json'),
        release=sha(home/'return.json'),trace=sha(logs/'events.jsonl'))
if __name__=='__main__':
    assert __debug__
    a=audit()
    dest=root/'socket_timing.json'
    h=(json.dumps(a,indent=2,sort_keys=True)+'\n').encode()
    if not dest.exists():dest.write_bytes(h)
    else:assert dest.read_bytes()==h
    print(json.dumps(a))
