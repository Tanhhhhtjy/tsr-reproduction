from paths import RUN,read,sha,save,pin,OUT,SRC
import supervisor
from independent import sim,check_group,reparse
from design import similarities, prior
from measurement import analyze,lines
from unittest.mock import MagicMock,patch
import signal
with patch.object(supervisor,'monitor_event'):
    p=MagicMock();p.poll.return_value=None;p.pid=33
    rec={'lease':'fixture'}
    t=p,None,None,0,rec,None
    assert not supervisor.check_owned({},'GPU-test',t)
    p.send_signal.assert_called_with(signal.SIGSTOP)
    assert not supervisor.check_owned({'GPU-test':(None,{33})},'GPU-test',t)
    p.send_signal.assert_called_with(signal.SIGCONT)
    assert supervisor.check_owned({'GPU-test':(None,{33,40})},'GPU-test',t)=={40}
for a,b in [('hello!','hello world'),('',''),('123','xyz'),('é  A','e\u0301 A')]:
    assert list(similarities(a,b))==sim(a,b)
for x in ['Score A: 5\nScore B: 4','Score A: 4.0\nScore B: 4','Score B: 5 Score A: 3','Score A: 3\nScore B: 3.']:
    t=prior.encode(x)+[151645]; assert list(prior.read_marks(t) or ())==reparse(prior.tokenizer(),t)
edges=lines(OUT/'inputs/pairs.jsonl')
texts={j['key']:'fixture '+str(j['slot']) for j in lines(OUT/'inputs/generation.jsonl')}
v={e['pair_id']:[1,1] for e in edges if e['blind']}
rs={(e['pair_id'],order):s for e in edges for order,s in [('AB',(5,1)),('BA',(3,4))]}
x=analyze(texts,edges,rs,v,[1,1]);check_group(x['edges'],x['panels']['all'],[1,1])
assert x['panels']['all']['wide']==360
save(RUN/'runtime-fixtures.json',dict(protocol=pin(),mock_lease_pause_resume_foreign=True,analytical_readback_agreement=True,independent_markers=4,all_edges_synthetic=360,hashes={p.name:sha(p) for p in SRC.glob('*.py')}))
print('CPU fixtures passed')
