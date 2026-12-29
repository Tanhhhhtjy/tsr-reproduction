"""Freeze environment and data facts, never initialize CUDA."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import layout,jobs,native,coordinates,truth,templates
def stage():
    clear_devices()
    p=D.parent/'d2'
    ensure(hashfile(p/'checks/assets.json')==read(p/'protocol.json')['inputs']['checks/assets.json'])
    asset=read(p/'checks/assets.json')
    for name,(h,n,m)in asset['files'].items():
        t=(MODEL/name).stat()
        assert (t.st_size,t.st_mtime_ns)==(n,m)
        if n<20000000:assert hashfile(MODEL/name)==h
    write(D/'checks/assets.json',asset)
    for r in ['work/0','work/1','devices','signals','training/steps','records','analysis','seals','logs','checks','private','inputs','raw']:
        (D/r).mkdir(exist_ok=True,parents=True)
    for st in STAGES:
        for r in ['raw','inputs']:(D/r/st).mkdir(exist_ok=True,parents=True)
    put(PRIV/'denied-canary','no model worker may read private inputs\n',True)
    assert layout.LIMITS==dict(Q=384,C=64,B_obj=128,B_open=224)
    prev=read(FIT/'v3r/src/prompts.json');now=layout.PROMPTS
    assert {k for k in prev if prev[k]!=now[k]}=={'Q'}
    assert {k for k,v in read(D.parent/'d3/src/prompts.json').items() if now[k]!=v}=={'Q'}
    assert now['Q'].split('Case 2.')[1]==prev['Q'].split('Case 2.')[1].replace('requests for a list, advice','requests for a list, multi-item classification, advice')
    assert now['Q']==SPEC.read_text().split(chr(96)*3+'text\n')[1].split('\n'+chr(96)*3)[0]
    assert hashfile(HERE/'native.py')==hashfile(p/'src/native.py')
    assert all(v not in now['Q']for v in ('sheets','halfstock','xor','majority','checksum','join'))
    ui=jobs.interface()
    group=jobs.question_rows(ui)
    proof=jobs.dump(Q,group)
    held,micro=jobs.corpus()[::2]
    for z in [held,micro]:
        assert len(z)==96
        assert not {r['family']for r in z.values()}&{'sheets','halfstock','xor','majority','checksum','join'}
        assert not {v for r in z.values()for v in r['claims']}&set('Blue Gray Gold Rose Mint Lime Teal Jade'.split())
    q=jobs.load_inputs(Q)
    assert len(q)==256
    counts=[]
    for k,r in {**held,**micro}.items():
        assert truth.parse(r['question'])['value']==r['gold']
        assert not any(y in ui.decode(q[jobs.qid(k)]['ids'])for y in r['candidates'])
        t=templates.program_template(ui,k,r)
        counts.extend(len(o['ids'])+128 for o in t['orders'])
    assert len(counts)==384 and max(counts)<=4096
    write(D/'checks/first.json',dict(**proof,program_C_and_B_checked=384,max_obj=max(counts),prompt_hashes={k:th(v)for k,v in now.items()},zero_overlap=True))
    print(compact(proof))
if __name__=='__main__':stage()
