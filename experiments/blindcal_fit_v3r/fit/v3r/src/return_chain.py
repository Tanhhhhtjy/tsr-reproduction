"""Check the handoff twice, via live owner ancestry at return then only via archived hashes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
import guard
def snapshot(pid):
    p=Path('/proc')/str(pid)
    s=(p/'stat').read_text().rsplit(')',1)[1].split()
    a=(p/'cmdline').read_bytes()
    scripts=[t.decode()for t in a.split(b'\0') if t.endswith(b'.py')and t.startswith(str(WP).encode())]
    return dict(pid=pid,ppid=int(s[1]),ticks=int(s[19]),scripts=scripts,hash=sha(a))
def capture():
    dp=D/'devices';rec=read(dp/'post.json')
    active=rec['active'] or rec['confirmed']
    assert active and active['matched']and active['wave2']['selected']
    chains={u:active['pids'][u][0] for u in UIDS}
    nodes={i:snapshot(i)for i in set().union(*chains.values())}
    write(dp/'post-ancestry.json',dict(utc=utc(),protocol=hashfile(D/'launched.json'),sample=idh(active),chains=chains,nodes=list(nodes.values())))
def verify():
    clear_devices();verify_pin()
    dp=D/'devices'
    grant=read(dp/'granted.json');post=read(dp/'post.json');trace=read(dp/'post-ancestry.json')
    obs=[json.loads(z)for z in (dp/'post.jsonl').read_bytes().splitlines()]
    item=post['active']or post['confirmed']
    hit=[g for g in obs if idh(g)==trace['sample']]
    assert hit==[item] and trace['protocol']==hashfile(D/'launched.json')
    nodes={n['pid']:n for n in trace['nodes']}
    lab=guard.next_pair(grant['binding']['job'])
    home=WP/guard.ROOTS[lab[0]]
    assert item['ancestry']['job']==list(lab)
    for u,ids in trace['chains'].items():
        assert item['pids'][u]==[ids]
        assert all(nodes[i]['ppid']==j and nodes[i]['ticks']>=nodes[j]['ticks']for i,j in zip(ids,ids[1:]))
        assert any(str(home/'source/pair.py')in nodes[j]['scripts']for j in ids)
        assert any(str(home/'wave.py')in nodes[j]['scripts']or j==grant['binding']['master'] and any(s.endswith(('master_queue_0_1.py','extend_queue.py')) for s in nodes[j]['scripts'])for j in ids)
    assert sorted(trace['chains'])==sorted(UIDS)
    assert not set(nodes)&set(grant['pids'])
    assert all(q not in nodes for q in read(dp/'return.json')['pids'])
    print(compact(dict(full_chain=True,next_job=lab,owner=item['ancestry'],available_gib=item['ram'],observed_utc=item['utc'],clock=trace['utc'])))
if __name__=='__main__':
    clear_devices()
    if '--capture'in sys.argv:capture()
    verify()
