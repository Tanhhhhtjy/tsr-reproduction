"""Offline terminal-controller harness. All pids, clocks, process calls, devices and storage are doubles.
No grants, real outputs, raw questions, models, or incoming authorization files are created or consumed.
"""
from pathlib import Path
import sys,os,contextlib,io,tempfile,json
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
import socket_measure as app
import socket_audit as audit
import scope3
import relay
from scope3 import read, write, logline, hashfile, compact, T,V,U, UIDS, DPIN

def run_sim(mode):
    # Enforce minimum process footprint: no shell, no Python subprocess, no inference.
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent, prefix="offline-") as td, contextlib.ExitStack() as st:
        root=Path(td)
        d=root/'run/segments/06'; run=root/'run'; rec=root/'sim'; stubs=[]
        def apply(mod,**kwargs):
            for key,value in kwargs.items():st.enter_context(mock.patch.object(mod,key,value))
        for mod in (app,scope3,relay,audit):apply(mod,D=d,RUN=run,V3=root)
        apply(audit,REC=rec,F=root/'fit')
        # All fixture branches target temporary, explicitly synthetic data.
        src=rec/'socket_measure.py';src.parent.mkdir(parents=True)
        src.write_bytes(Path(app.__file__).read_bytes())
        ap=rec/'approved-window.json'
        class Clock:
            x=100000.
            def time(self):return self.x
            def time_ns(self):return int(self.x*1e9)
            def monotonic(self):return self.x
            def sleep(self,t):self.x+=t
        t=Clock()
        usage=dict(success_line=dict(code=0,ids=[0,1],uuid=UIDS),foreign=False,same=True,ok_present=True,job=[4,'eval',1])
        prev=dict(binding=dict(master=990011011,wave=990011012,job=[4,'eval',1],pair=990011013))
        end=dict(receipt=usage,status='released-pair',absent={'990011013':True})
        plan=dict(plan=dict(pin=app.BASE,model='fixture-fingerprint',adapter_receipt='fixture-hash'))
        for f,v in [('return-owner',prev),('return-pair-ended',end),('endpoint-ready',plan)]:write(rec/(f+'.json'),v)
        auth=dict(synthetic=True,approved_by_user=True,only_measure=True,explicit_release_confirmed=True,uuid=UIDS,
             measure_pin=app.BASE,max_seconds=3300,driver=hashfile(src),release_proof=hashfile(rec/'return-pair-ended.json'),
             not_before_epoch=t.time()-5,expires_epoch=t.time()+100,source_sha=app.DOC_SHA,peer_pid=app.PEER_PID,socket=app.NAME,handoff_only=True)
        write(ap,auth)
        sig=d/'signals'
        rname='fixture-weights'
        calls=[]
        after=[]
        cap={T:739,V:2,U:2680}
        def manifest(stage):
            write(run/'inputs'/stage/'manifest.json',dict(stage=stage,count=cap[stage],binding=DPIN))
        manifest(T)
        write(run/'endpoint-proof.json',dict(raw_weights_sha=rname))
        write(run/'evaluation/claims-structure.json',dict(deduplicated=cap[V]))
        class Worker:
            returncode=None; reserved=False
            def __init__(self,j,uid,tag,pin):
                self.j=j;self.pid=980013210+j;self.uid=uid;self.tag=tag;self.pin=pin
                stubs.append(self);self.record('ready',cuda_initialized=False)
            def record(self,event,**kw):
                x=dict(event=event,uid=self.uid,pid=self.pid,lease=self.tag,**kw)
                logline(d/'records'/f'worker-{self.j}.jsonl',x)
                write(sig/f'{self.tag}-{self.j}-{event}.json',x)
            def poll(self):return self.returncode
            def wait(self,timeout=None):
                assert self.returncode is not None
                return self.returncode
            def kill(self):self.returncode=-9;self.reserved=False
            def send_signal(self,sg):after.append([self.j,int(sg)])
            def pipe(self,b):
                if b==b'G':
                    self.reserved=True;self.record('reserve',allocated=t.x+.1,start=t.x+.01,allocated_bytes=28*2**30)
                elif b==b'L':
                    self.record('loaded')
                elif b==b'X':
                    self.record('return');self.returncode=0;self.reserved=False
                else:
                    ph={b'T':T,b'V':V,b'U':U}[b]
                    if ph==T:self.record('adapter',weights=rname,adapter=plan['plan']['model'],trainable=0)
                    cfg=read(sig/(ph+'.json'))
                    assert cfg['adapter']==plan['plan']['model'] and cfg['manifest']==hashfile(run/'inputs'/ph/'manifest.json')
                    n=(cap[ph]+1-self.j)//2
                    write(run/'raw'/ph/str(self.j)/'receipt.json',dict(synthetic=True,adapter=True,protocol=self.pin,lease=self.tag,adapter_digest=cfg['adapter']))
                    self.record(ph,limit=False,persisted=n)
                    t.sleep(4)
        def both(proc,b):
            calls.append(b.decode())
            for p in proc:p.pipe(b)
            return [t.time(),t.time()+.000008]
        class FakeBarrier:
            returncode=0
            def __init__(self,cmd,**kw):
                assert cmd[2].endswith('/measure_barrier.py')
                s=cmd[-1]
                write(run/'seals'/(s+'.json'),dict(rows=['synthetic']*cap[s],batches={str(j):hashfile(run/'raw'/s/str(j)/'receipt.json') for j in range(2)}))
                if s!=U:manifest(V if s==T else U)
            def poll(self):return self.returncode
        glitch=[]
        def snap():
            assert hand.connected or (calls and calls[-1]=='X')
            live=bool(stubs and stubs[0].reserved)
            if ((live and mode=='telemetry') or (not calls and mode=='pretelemetry')) and not glitch:
                glitch.append(True);raise TimeoutError('fixture')
            return [dict(uuid=m.uid,used=(28 if live else 0)*2**30,pids=([m.pid]+([777]if mode=='foreign'else[]) if live else []))for m in stubs]
        apply(app,validate=lambda:(auth,prev,end,plan),AUTH=ap,time=t,nv=lambda:snap,receipt=lambda k:usage,ram=lambda:300)
        class SocketDouble:
            connected=False
            def connect_offer(self):
                assert len(stubs)==2 and not any(w.reserved for w in stubs)
                assert not calls and not self.connected
                self.connected=True
                return self,dict(peer=app.PEER_PID,controller=os.getpid(),reply='GO',socket_id=app.th(app.NAME),ready=t.x,go=t.x)
            def close(self):
                assert not any(w.reserved or w.returncode is None for w in stubs)
                assert self.connected
                self.connected=False
            def fileno(self):return 1 if self.connected else -1
        hand=SocketDouble()
        apply(app,check_peer_alive=lambda:None,connect_offer=hand.connect_offer,linked=lambda h:h.connected)
        apply(app.relay,start_child=Worker,paired=both)
        apply(app,subprocess=mock.Mock(Popen=FakeBarrier,DEVNULL=None,STDOUT=None))
        with contextlib.redirect_stdout(io.StringIO()):
            try:app.main()
            except RuntimeError as exc:
                assert mode=='foreign' and str(exc)=='foreign process'
                assert all(w.returncode==-9 for w in stubs)and calls==['G']
                assert not (d/'devices/return.json').exists()
                return dict(name=mode,passed=True,first_load_blocked=True)
            assert mode!='foreign'and not hand.connected
            if mode=='telemetry':assert len(after)==4 and len(glitch)==1
            assert calls==list('GLTVUX')
            r=audit.release_record()
            assert audit.release_record()==r and r['unique_counts']==cap
            assert r['terminal_release'] and r['no_foreign_measured']
            assert not (run/'evaluation/authorized-join.json').exists()
            return dict(name=mode,passed=True,controller_and_reader=True,commands=calls)
def main():
    scope3.clear_devices()
    assert app.LEASE_NO==6 and app.relay.MODE=='measure'
    with contextlib.redirect_stdout(io.StringIO()):app.selfcheck()
    z=[run_sim(k) for k in ['clean','telemetry','pretelemetry','foreign']]
    result=dict(simulated=True,real_gpu_allocations=0,scientific_calls=0,no_dataset_access=True,
         cases=z,controller=hashfile(app.__file__),accountant=hashfile(audit.__file__),harness=hashfile(__file__))
    print(compact(result))
if __name__=='__main__':main()
