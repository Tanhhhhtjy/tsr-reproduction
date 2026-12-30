"""Cross-bind the two CPU clocks, grant, double vacancy and return. No driver API calls."""
from pathlib import Path
import sys,datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
import transport as l
from base import *
from guard import vacant
def lines(p):return [json.loads(line)for line in p.read_bytes().splitlines() if line.strip()]
def check(i):
    clear_devices()
    path=D if i==1 else FIT/'v5/run/segments'/f'{i:02d}'
    receipt=read(path/'lease-final.json')
    assert receipt['segment']==i and receipt['full_handoff_check']
    proof=receipt['return_proof']; a=path/'devices'
    assigned=read(a/'granted.json')
    init=assigned['binding'];granted=assigned['go']
    assert assigned['authorization']['approval']==l.SIGN and hashfile(l.AMEND)==l.SIGN
    assert init['service_hash']==l.SERVER and init['transport']==hashfile(l.A/'transport.py')
    key=D/'grants'/f"{i:02d}-{receipt['mode']}-{init['peer']}.json"
    assert sha(key.read_bytes())==init['receipt']==assigned['authorization']['receipt']
    assert [read(key)[k] for k in init if k!='receipt']==[v for k,v in init.items()if k!='receipt']
    assert init['peer']==1605609 and init['birth']==675779559
    assert init['start']<=assigned['ready']<=granted<init['end']
    assert len(assigned['before'])==2 and all(map(vacant,assigned['before']))
    rows=lines(a/'double-release.jsonl')
    good=[x for x in rows if x['vacant']and x['second']<=proof['closed']]
    assert len(good)==1
    pair=good[0]
    assert vacant(pair['x'])and vacant(pair['y'])
    assert granted<receipt['both_exited']<=pair['first']<=pair['second']<=proof['closed']<=granted+2100
    claims=proof['last']['owners']
    assert set(claims)==set(UIDS)
    # The runtime may identify the nearest Wave 8 parent. Require the signed ancestor on each chain too.
    root_proofs={}
    for uid,ancestors in claims.items():
        chains=proof['last']['chains'][uid]
        assert ancestors and len(ancestors)==len(chains)
        root_proofs[uid]=[]
        for pid,line in zip(ancestors,chains,strict=True):
            assert pid in line
            root,=set(line)&{int(v)for v in init['owners']}
            assert root==1496511 and init['owners'][str(root)]==675661062
            root_proofs[uid].append(root)
    assert 0<=proof['upstream_at']-proof['closed']<=300
    ledger=lines(l.DONOR/'bridge.jsonl')
    granted_by=[x for x in ledger if x['event']=='granted'and x['lease']==i]
    closed_by=[x for x in ledger if x['event']=='returned'and x['lease']==i]
    assert len(granted_by)==1 and len(closed_by)==1
    u,v=granted_by[0],closed_by[0]
    assert v['reason']=='peer_closed'and v['elapsed']<=2100
    assert abs(v['elapsed']-(proof['closed']-granted))<1
    assert abs(datetime.datetime.fromisoformat(u['at']).timestamp()-granted)<1
    doc=dict(segment=i,mode=receipt['mode'],protocol=receipt['protocol'],lease=receipt['lease'],authority=l.SIGN,
          approval_receipt=init['receipt'],bridge=l.SERVER,server_receipts=[idh(u),idh(v)],transport=init['transport'],
          releases_proof=hashfile(a/'double-release.jsonl'),connected_at=assigned['ready'],go=granted,worker_exit=receipt['both_exited'],
          dual_clearance=[pair['first'],pair['second']],closed=proof['closed'],acknowledged_by_donor=proof['upstream_at'],
          seconds_server=v['elapsed'],reason=v['reason'],boundary=u['boundary'],owners=claims,signed_ancestors=root_proofs,exit=receipt['exits'],available=proof['memory_at_handoff'])
    write(l.A/f'lease-check-{i:02d}.json',doc);return doc
if __name__=='__main__':print(compact(check(int(sys.argv[1]))))
