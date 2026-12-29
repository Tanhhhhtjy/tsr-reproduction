import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
sys.path.insert(0,str(HERE_F))
import handoff,cache3,neighbors,tempfile
def main():
    prereq()
    prep_segment()
    assert not os.environ['CUDA_VISIBLE_DEVICES']
    from verify_work import process
    import truth
    t=truth.parse('A shipment has 7 loose tiles and two crates holding 12 tiles each. How many tiles arrive?')
    assert process(t,'2*12=24;24+7=31;  ')==process(t,'2*12=24;24+7=31')=='ok'
    for wrong in ['2*12=24;24+7=31;;','2*12=24;;24+7=31','2*12=25;24+7=31;']:
        assert process(t,wrong)!='ok'
    assert read(V3/'checks/initial.json')['maximum']<=4096
    for phase,n in [('neighbors',1152),(Q,2112)]:
        rows=cache3.inputs(phase);assert len(rows)==n
    assert read(RUN/'inputs/neighbors/manifest.json')['count']==1152
    assert not next_pair([3,'eval',1])and next_pair([2,'eval',2])==(3,'train',0)
    ok=dict(code=0,ids=[0,1],uuid=UIDS)
    snap=[dict(used=1,uuid=u,pids=[])for u in UIDS]
    upstream=dict(job=[2,'eval',2],master=MASTER,pair=3)
    line=dict(success_line=ok,same=True,ok_present=True,job=upstream['job'],foreign=False)
    x=dict(readable=True,selected=False)
    assert trigger({3:True},line,snap,x,upstream)
    assert not any([trigger({3:False},line,snap,x,upstream),trigger({3:True,4:False},line,snap,x,upstream),
      trigger({3:True},line,[{**p,'pids':[234]}for p in snap],x,upstream),
      trigger({3:True},line,snap,dict(readable=True,selected=True),upstream),
      trigger({3:True},dict(line,foreign=True),snap,x,upstream),
      trigger({3:True},dict(line,success_line=dict(ok,code=1)),snap,x,upstream),
      trigger({3:True},line,[dict(p,used=100*2**20)for p in snap],x,upstream)])
    assert handoff.D==D and handoff.HERE==HERE_F and D2==F.parent/'d2'
    tag='cpu-'+str(time.time_ns())
    for i in (0,1):
        p=handoff.start_child(i,UIDS[i],tag,'cpu',True)
        p.stdin.write(b'1')
        assert p.wait(timeout=120)==0
        assert read(D/'signals'/(tag+'-'+str(i)+'-cpu-exit.json'))['cuda_initialized']is False
    print('CPU_OK',tag)
    save(V3/'checks/guard.json',dict(tag=tag,pipes=True,retained_d2=pin(),active=live(),cuda=False,ready=True))
if __name__=='__main__':main()
