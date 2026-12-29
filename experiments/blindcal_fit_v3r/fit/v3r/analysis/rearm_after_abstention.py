"""One-time administrative recovery of an ungranted CPU watcher. No GPU allocation and no changes to the trigger."""
from pathlib import Path
import sys,os,shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from scope3 import *
def live(pid):
    p=Path('/proc',str(pid))
    return p.exists()and (p/'stat').read_text().rsplit(')',1)[1].split()[0]!='Z'
def main():
    clear_devices()
    assert LEASE_NO==3 and verify_cache()
    assert hashfile(V3/'fit-admission.json')=='882f72096527995ab21c74dde98db7665dddca10dd326175cde6093e45428dd0'
    f=(RUN/'sequence-logs/exclusive').open('a')
    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    assert read(RUN/'sequence.json')['status']=='INSPECT'
    assert not live(read(D/'launched.json')['pid'])
    s=read(D/'progress.json');assert s['status']=='BLOCKED'and s['stage']=='CPU_WARMUP'and s['start']is None
    assert 'abstain: upstream receipt invalid'in s['error']
    assert not (D/'devices/granted.json').exists()and not (D/'devices/return.json').exists()
    assert not (D/'signals/permit.json').exists() and not (RUN/'training/formal').exists()
    assert not (RUN/'evaluation/access.json').exists()
    for i in (0,1):
        rows=[json.loads(l)for l in (D/'records'/f'worker-{i}.jsonl').read_bytes().splitlines()if json.loads(l)['lease']==s['lease']]
        assert len(rows)==1 and rows[0]['event']=='ready'and not rows[0]['cuda_initialized'] and not live(rows[0]['pid'])
    p=locate((3,'eval',0))
    r=receipt((3,'eval',0))
    assert r['success_line']['code']==0 and r['foreign']and r['same'] and not ok_line(r)
    assert admission(successor((3,'eval',0)))['selected'] and next_pair((3,'eval',1))is None
    assert not any(json.loads(l)['event']=='activate'for l in (D/'logs/events.jsonl').read_bytes().splitlines())
    q=RUN/'no-grant'/('03-'+s['lease'])
    q.parent.mkdir(exist_ok=True);assert not q.exists()
    hashes={str(a.relative_to(D)):hashfile(a)for a in D.rglob('*')if a.is_file()}
    D.rename(q)
    assert all(hashfile(q/k)==h for k,h in hashes.items())
    record=dict(utc=utc(),source=r,reason='trial 0 foreign, clean second attempt; conservative guard excluded the whole receipt. No admission, CUDA access or updates.',
        frozen=hashfile(V3/'fit-admission.json'),gpu_hours=0,unchanged=hashes,prior_sequence=read(RUN/'sequence.json'),
        next_eligible='Wave 4 internal only, owner via /proc live supervisor proof. Never across Wave 3 terminal eval 1.')
    write(q/'proof.json',record)
    (D/'devices').mkdir(parents=True,exist_ok=True)
    name='devices/failed-upstream-observation.json'
    shutil.copyfile(q/name,D/name)
    assert hashfile(D/name)==hashes[name]
    write(D/'devices/earlier-no-grant.json',dict(name=q.name,receipt=hashfile(q/'proof.json'),gpu_hours=0))
    print(compact(dict(archive=str(q),proof=hashfile(q/'proof.json'),previous_start=s['start'],cuda=False)))
if __name__=='__main__':main()
