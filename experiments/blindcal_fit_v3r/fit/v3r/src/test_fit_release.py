"""No models, no protected files, no activation. Synthetic CPU fixtures plus sealed training manifests."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import audit_io as au
import freeze_fit,dual_owner as d,relay
import check_train as cc,fit_plan
import numpy as np
def main():
    prereq()
    mid=freeze_fit.code();assert mid['d2']==DPIN
    ui=au.jobs.interface()
    def work(text):
        ids=ui.enc(text)+[151645]
        x=dict(seed=None,temperature=0.,stop='EOS',rope='absolute_physical_zero_based',outside_left_pad=0,ref_digest=None,ids=ids)
        it=dict(ref_digest=None,sha='test')
        st=C if 'Claim:'in text else Q
        return au.incremental(ui,st,'a',it,x,None)
    for txt,rt in (('Work: 72+2=74;\nReference: 74','Reference'),('Focus: Good examples.','Focus'),('Reference:\n','none'),('Focus: near\nReference: 4','none')):
        assert work(txt)['route']==rt
    assert work('Listed: direct\nClaim: 74')['formatted']
    assert not work('An answer.\nClaim: ')['valid']
    for suffix,ok in [('Score A: 1\nScore B: 5',True),('Score A: 3\nScore B: 1',True),('Score A: 2',False),('Score A: 2.1\nScore B: 4',False),('Score A: 1\nScore B: 4\nScore B: 3',False)]:
        ids=ui.enc('Hello\n'+suffix)+[151645]
        mat=np.zeros((len(ids),152064),dtype='<u2')
        for j,k in enumerate(ids):mat[j,k]=0x4180
        assert au.readout(ui,ids,mat)['valid']==ok
    devices=[dict(uuid=x,pids=[],used=31*2**20)for x in d.UIDS]
    for w,i in [(3,1603632),(4,999)]:
        job=[w,'train',1]
        u=dict(success_line=dict(code=0,uuid=d.UIDS,ids=[0,1]),foreign=False,ok_present=True,same=True,job=job)
        a=dict(readable=True,selected=False)
        b=dict(pair=23,master=i,owner_proof=dict(pid=i),job=job)
        assert d.strict_trigger({23:True},u,devices,a,b)
        for fault in [({23:False},u,devices,a,b),({23:True,42:False},u,devices,a,b),
             ({23:True},u,[dict(t,pids=[13])for t in devices],a,b),
             ({23:True},u,[dict(t,used=100*2**20)for t in devices],a,b),
             ({23:True},u,devices,dict(a,selected=True),b),
             ({23:True},dict(u,foreign=True),devices,a,b),
             ({23:True},u,devices,a,dict(b,job=[w,'eval',1]))]:
            assert not d.strict_trigger(*fault)
    assert d.next_pair([3,'eval',1])is None
    assert d.next_pair([4,'train',0])==(4,'train',1)
    assert relay.D==freeze_fit.D and relay.LEASE_NO>=3
    # No scientific request can enter a training/evaluation guard without the previous handoff and endpoint gate.
    if not (RUN/'segments/02/lease-final.json').exists():
        for name in ['train','measure']:
            try:freeze_fit.run_plan(name)
            except (FileNotFoundError,PermissionError,AssertionError):pass
            else:raise AssertionError(name)
    assert freeze_fit.STATE==RUN/'training/formal'
    out=dict(status='PASS',protocol=idh(mid),readout=5,independent_routes=6,guards=16,driver_paths=True,neither_promote_nor_last=True,panels_opened=0,cuda=False)
    save(V3/'checks/transfer-tests.json',out)
    print(compact(out))
if __name__=='__main__':main()
