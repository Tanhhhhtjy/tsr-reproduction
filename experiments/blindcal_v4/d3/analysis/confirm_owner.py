"""Read-only observation of the actual allocated pair ancestor. No CUDA operations."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from guard import *
clear_devices();verify_pin()
g=read(D/'devices/granted.json');key=g['binding']
end=read(D/'devices/1798522519491724169-exit.json')
assert end['outcome']=='STOP_D3'and end['exits']==[0,0]
f=Path(key['successor'])
assert admission(f)['selected']
a=[json.loads(l)for l in f.read_text().splitlines()]
selected_at=min(r['at']for r in a if selected(r))
assert selected_at>=end['both_exited']
where=D/'devices/confirm-extra.jsonl'
dest=D/'devices/confirmed-owner.json'
assert not dest.exists()
dev=nv()
seen=[]
while time.time()-end['both_exited']<1500:
    v=dev();now=time.time()
    assert all(set(z['pids']).isdisjoint(end['pids'])for z in v)
    yes,chains=bound_owner(v,g)
    parents=set(k for share in chains.values()for p in share for k in p)
    owners=[p for p in parents if command(p)[-3:]==[str(Path(key['root'])/'source/pair.py'),key['next'][0],str(key['next'][1])]]
    seen_pair=[p for p in owners if all(any(p in chain for chain in chains[u])for u in UIDS)]
    rec=dict(ts=now,clock=local(),chains=chains,snapshot=v,gib=ram(),owned=bool(yes and seen_pair),source_pair=seen_pair)
    logline(where,rec)
    if rec['owned']and rec['gib']>=220:
        seen.append(rec)
        if len(seen)>=2:
            assert seen[-1]['source_pair']==seen[-2]['source_pair']
            result=dict(confirmations=seen,selected_at=selected_at,selected_delay=selected_at-end['both_exited'],assigned=eosfree(key['next']),ancestor=key['wave'],
              admitted=hashfile(f),snapshot=hashfile(where),observed=seen[0]['ts'],measured_delay=seen[0]['ts']-end['both_exited'],extra_card_seconds=0)
            write(dest,result)
            print(rec,flush=True)
            break
    else:seen=[]
    time.sleep(1.)
assert dest.exists()
