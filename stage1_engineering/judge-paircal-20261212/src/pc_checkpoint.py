"""Atomic, integrity- and lineage-checked save/restore. CPU fixtures supply a substitute device RNG."""
import os
import random
import shutil
import tempfile
# Adapted locally from ScoreCal/src/checkpoint.py for three independent event counters.
from pathlib import Path
import torch,json,numpy as np,hashlib
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_bytes())
def counters(t):
    even=t//2
    return dict(open_kl=even-even//3,program_kl=even//3,dialogue=t-even)
def commit(root,completed,adapter,optimizer,rng,lineage,cursors):
    if not 0<=completed<=1277:raise ValueError('unrecognized step')
    required={'protocol','initial_adapter','schedule','greedy_replay','active_masks','kl_anchors'}
    if set(lineage)!=required or cursors!=counters(completed):raise ValueError('incomplete checkpoint bindings')
    root=Path(root);root.mkdir(exist_ok=True,parents=True);dest=root/f'{completed:04d}'
    tmp=Path(tempfile.mkdtemp(dir=root));state=np.random.get_state()
    try:
        torch.save({k:t.detach().cpu() for k,t in adapter.items()},tmp/'adapter.pt')
        torch.save(dict(optimizer=optimizer.state_dict(),cpu_rng=torch.get_rng_state(),device_rng=rng.get_state(),
                        python=random.getstate(),numpy=(state[0],state[1].tolist(),*state[2:])),tmp/'state.pt')
        payload=dict(version=2,completed=completed,next_step=completed+1,lineage=lineage,kl_cursors=cursors,
                     files={k:sha(tmp/k) for k in ('adapter.pt','state.pt')})
        (tmp/'commit.json').write_text(json.dumps(payload,sort_keys=True)+'\n')
        for path in tmp.iterdir():
            with path.open('rb') as fp:os.fsync(fp.fileno())
        tmp.rename(dest)
        return dest,sha(dest/'commit.json')
    finally:
        if tmp.exists():shutil.rmtree(tmp)

def restore(path,commit_sha,lineage,expected_cursors,adapter,optimizer,rng):
    p=Path(path);rec=read(p/'commit.json')
    if (rec.get('version')!=2 or expected_cursors!=counters(int(p.name)) or sha(p/'commit.json')!=commit_sha or rec['lineage']!=lineage or rec['kl_cursors']!=expected_cursors or
        rec['completed']!=int(p.name) or rec['next_step']!=int(p.name)+1 or
        set(rec['files'])!={'adapter.pt','state.pt'} or any(sha(p/k)!=v for k,v in rec['files'].items())):
        raise ValueError('checkpoint integrity/lineage')
    weights=torch.load(p/'adapter.pt',map_location='cpu',weights_only=True)
    if set(weights)!=set(adapter) or any(weights[k].shape!=v.shape or weights[k].dtype!=v.dtype for k,v in adapter.items()):
        raise ValueError('adapter schema')
    state=torch.load(p/'state.pt',map_location='cpu',weights_only=True)
    with torch.no_grad():
        for k,v in adapter.items():v.copy_(weights[k])
    optimizer.load_state_dict(state['optimizer']);torch.set_rng_state(state['cpu_rng'])
    rng.set_state(state['device_rng']);random.setstate(state['python']);n=state['numpy']
    np.random.set_state((n[0],np.asarray(n[1],dtype=np.uint32),*n[2:]))
    return rec['next_step']

