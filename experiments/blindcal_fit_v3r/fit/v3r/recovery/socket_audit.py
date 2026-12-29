"""Only validate and score a separately authorized, fully released endpoint measurement.
The CPU scorer gates the label join on all raw data and their seals. No model methods here.
"""
from pathlib import Path
import sys
LIB=Path(__file__).resolve().parents[1]/'src'
REC=Path(__file__).resolve().parent
sys.path[:0]=[str(LIB),str(REC)]
from scope3 import *
import evidence, socket_measure
from evidence_fit import cst
import math


def release_record():
    assert LEASE_NO==6 and not os.environ.get('CUDA_VISIBLE_DEVICES')
    dev=D/'devices'
    launch=read(D/'launched.json')
    assert launch['phase']=='measure' and launch['plan']==read(REC/'endpoint-ready.json')['plan']
    auth=check_frozen(REC/'approved-window.json',launch['approval_sha'])
    assert hashfile(REC/'socket_measure.py')==launch['fix']==auth['driver']
    assert auth['release_proof']==hashfile(REC/'return-pair-ended.json')
    ending=read(REC/'return-pair-ended.json')
    owner=read(REC/'return-owner.json')
    g=read(dev/'granted.json');end=read(dev/'return.json')
    assert len(g['samples'])>=2 and g['explicit']==launch['approval_sha']
    assert auth['not_before_epoch']<=g['wall']<auth['expires_epoch']
    handshake=g['handshake']
    assert auth['source_sha']==socket_measure.DOC_SHA==hashfile(socket_measure.AUTH_DOC)
    assert auth['max_seconds']==3300 and auth['socket']==socket_measure.NAME and auth['handoff_only']
    assert handshake['controller']==launch['pid']==end['controller']
    assert handshake['go']==g['wall'] and handshake['ready']<=handshake['go']<socket_measure.SOCKET_END
    assert handshake['reply']=='GO' and 0<=handshake['go']-handshake['ready']<=46
    assert handshake['peer']==auth['peer_pid']==socket_measure.PEER_PID and handshake['socket_id']==th(auth['socket'])
    assert g['launch_deadline']==g['wall']+3300 and end['handoff_after_release']
    assert all(handshake['go']<=x['time']<=min(g['activation']) for x in g['samples'])
    assert end['both_exited']<=end['socket_close']<=end['socket_closed']
    assert len(end['empty_snapshots'])>=2 and all(vacant(row['gpu']) and row['ram']>=220 and
        end['both_exited']<=row['time']<=end['socket_close'] for row in end['empty_snapshots'])
    for sample in g['samples']:
        assert socket_measure.gate(auth,owner,ending,sample['controller_gone'],{int(k):v for k,v in sample['gone'].items()},
                 sample['usage'],sample['gpu'],sample['owner'])
    assert end['exits']==[0,0] and end['outcome']=='MEASURE_COMPLETE' and end['uuids']==UIDS
    assert end['elapsed']==end['socket_closed']-g['wall'] and 0<end['elapsed']<=3300 and end['ram_gib']>=220
    after=read(dev/'post-release.json')
    assert all(k['ram']>=220 and all(not set(row['pids']) & set(end['pids'])for row in k['devices'])for k in after)
    assert after[-1]['time']-end['both_exited']>=28
    entries=[obj for obj in after if all(x['pids'] and x['used']>=24*1024**3 for x in obj['devices'])]
    watch=[obj for obj in entries if all(any(socket_measure.WATCH_PID in chain for chain in obj['observer'][u])for u in UIDS)]
    def delay(a):return a[0]['time']-end['socket_closed'] if a else None
    obs=[json.loads(t) for t in (dev/'monitor.jsonl').read_bytes().splitlines()]
    assert obs and all(all(not (set(s['pids'])-{pid}) for s,pid in zip(it['gpu'],end['pids'])) for it in obs)
    recs=[]
    for rank in [0,1]:
        records=[json.loads(t)for t in (D/'records'/('worker-'+str(rank)+'.jsonl')).read_bytes().splitlines()]
        assert [r['event']for r in records]==['ready','reserve','loaded','adapter',T,V,U,'return']
        assert all(r['pid']==end['pids'][rank] and r['uid']==UIDS[rank] and r['lease']==end['lease']for r in records)
        assert records[3]['trainable']==0 and records[3]['adapter']==launch['plan']['model']
        assert records[3]['weights']==read(RUN/'endpoint-proof.json')['raw_weights_sha']
        assert records[1]['allocated_bytes']>=28*2**30
        assert all(not s['limit'] for s in records[4:7])
        recs.append(records)
    counts={}
    for idx,stage in enumerate((T,V,U),4):
        signed=read(RUN/'controls'/(stage+'.json'))
        tape=check_frozen(RUN/'seals'/(stage+'.json'),signed['seal'])
        counts[stage]=len(tape['rows'])
        assert counts[stage]==sum(x[idx]['persisted']for x in recs)
        for name,hs in tape['batches'].items():
            r=check_frozen(RUN/'raw'/stage/name/'receipt.json',hs)
            assert r['adapter'] and r['adapter_digest']==launch['plan']['model']
            assert r['protocol']==launch['protocol'] and r['lease']==end['lease']
    assert counts[T]==739 and counts[U]==2680 and counts[V]==read(RUN/'evaluation/claims-structure.json')['deduplicated']
    entry=[w[1]['start']-g['wall']for w in recs]
    held=[w[1]['allocated']-g['wall']for w in recs]
    z=dict(segment=6,upstream=owner['binding']['job'],successor=None,
        start=cst(g['wall']),end=cst(end['socket_closed']),uid=UIDS,authenticated_handoff=True,handshake=handshake,
        observe_hold_s=delay(entries),observe_watchdog_s=delay(watch),authorized_limit_s=3300,
        handback_time=cst(end['socket_closed']),returned_before_disconnect=True,hold_afterwards=bool(entries),
        watchdog_lineage_verified=bool(watch),release_drain_s=end['socket_closed']-end['both_exited'],
        status=end['outcome'],terminal_release=True,release_type='normal',available_gib=end['ram_gib'],
        release_confirmation_s=after[-1]['time']-end['both_exited'],wall_s=end['elapsed'],
        return_skew_us=abs(end['requested'][0]-end['requested'][1])*1e6,charged_upper=False,gpu_hours=end['elapsed']/1800,
        entry_s=entry,allocated_s=held,pid=g['binding']['pair'],observations=len(g['pids']),unique_counts=counts,
        approval_sha=launch['approval_sha'],devices={p:hashfile(dev/p)for p in ('granted.json','monitor.jsonl','return.json','post-release.json')},
        all_compute_owners_gone=True,no_foreign_measured=True)
    file=D/'lease-final.json';write(file,z)
    z.update(sha=hashfile(file),receipt=str(file.relative_to(F.parent)))
    return z


def build():
    proof=release_record()
    a,pre=evidence.core()
    legs=evidence.known_legs()+[proof]
    assert legs[4]['status']=='TECHNICAL_STOP_BEFORE_FIRST_FORWARD'
    # Keep the original accounting for the first five. Only the sixth has a 55 min cap.
    meter=evidence.ledger(legs[:5],pre)
    assert legs[4]['end']<proof['start'] and proof['available_gib']>=220 and proof['wall_s']<=3300
    used=math.fsum(row['gpu_hours']for row in legs)
    meter.update(fit_includes_native_supply=used,combined=pre+used,segments=legs,n_attempts=len(legs),
                 all_lt35m=all(row['wall_s']<=2100 for row in legs),within_authorized_caps=True,
                 assumed_cap_s=[2100]*5+[3300],calibration_fits=1,endpoint_measurements=1)
    v=evidence.panel_summary()
    must=read(RUN/'evaluation/decision.json')
    assert v['final']==must
    a.update(route=must['route'],panels_measured=4,evaluation=v,resources=meter,
        supplement='One single-use, handshaken allocation up to 3300 seconds for endpoint inference only. Attempt five failed before any forward. No change to model, endpoint, inputs or gates.',
        extension_binding=socket_measure.DOC_SHA,
        recovery_hashes={s:hashfile(REC/s)for s in ('approved-window.json','socket_measure.py','endpoint-ready.json','socket_audit.py','close_socket.py','segment05-cost.json','socket-rehearsal.json')})
    write(RUN/'resources.json',meter)
    write(V3/'FIT_SUMMARY.json',a)
    print(compact(dict(steps=a['steps'],measured=a['panels_measured'],gpu_h=meter['fit_includes_native_supply'],route=a['route'])))
if __name__=='__main__':
    clear_devices()
    if sys.argv[1:]==['--verify-release']:print(compact(release_record()))
    elif sys.argv[1:]==['--assemble-after-scoring']:build()
    else:raise SystemExit('Choose an explicit CPU verification mode.')
