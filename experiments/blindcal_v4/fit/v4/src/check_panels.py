"""Synthetic-only replication. Signed source functions are compiled by AST without top-level imports or calls."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import ast,types,math,random,itertools
import panel_math as g
import native, numpy as np
from scipy.stats import binom
PAIR=E/'judge-pairwise-probe-20261209/src/pairprobe.py'
SIGN={
    PAIR:'a2d76fd6b45901789618f2a19a03822dee5214f0ddf87fed4d02a07b5567a989',
    PC/'src/panels.py':'8cfd62ccf7aa3f9e68edc0aecf50af61f25f3126158f91e482d2a77b996e4e1f',
    PC/'drift-gate-2/src/dgstats.py':'3feb1c6d894294b138e3592f9ee414fbf25fae48ee2d11b705ee7c8d8fab2b5e',
    PC/'src/qualitative.py':'0708d3f1f032a43d9c7a7cdba56e9dd41577cba993f1d16592c2cd653da09d79'}
def library(p,names,env):
    assert hashfile(p)==SIGN[p]
    syms=set(names.split())
    f=[s for s in ast.parse(p.read_bytes()).body if isinstance(s,ast.FunctionDef)and s.name in syms]
    assert {s.name for s in f}==syms
    exec(compile(ast.Module(body=f,type_ignores=[]),str(p),'exec'),env)
    return types.SimpleNamespace(**{s.name:env[s.name]for s in f})
def bundle():
    # No real IDs or texts. Every denominator and threshold comes from the pre-existing contract.
    closed=[];public=[];groups={};slots={};feasible=[];diverse={};votes={};panel={};vals={};anchors={}
    win=dict(u=[4.,1.],Z=[.99,.996]);lose=dict(u=[1.,4.],Z=[.99,.996])
    def add(k,t,y=0):
        panel[k]=t
        vals[k]=[win,lose][::1-2*y]
    for i in range(192):
        pair=[(f'C{i}-{k}',(i+k)%2)for k in [0,1]]
        for key,y in pair:add(key,'closed',y)
        closed.append(dict(source='s'+str(i),views=pair,base=i<100,dual=i%4<2,natural=i%4==3,discrete=i<96))
    for i in range(272):
        k=f'P{i}';add(k,'public',i%2)
        public.append(dict(source='pair-'+str(i),pid=k,winner=i%2,short=i<107,long=i>=107,near=i%4==0 or i==1,raw=i<195,cal=i<213,untrained=i<208))
    for i in range(4):
        k=f'A{i}';add(k,'anchor',i%2);anchors[k]=i%2
    for i in range(15):
        h=f'G{i}';groups[h]={};slots[h]=[dict(strip_sha=str(j),chars=(2500 if i<10 else 2501),nonblank=True)for j in range(7)]
        if i<10:feasible.append(h)
        for a,b in g.EDGES:
            k=f'H{i}.{a}.{b}'
            groups[h][a,b]=k;add(k,'pool')
            if len(votes)<43:votes[k]=dict(votes=[1,1])
    for i in range(301):
        k=f'V{i}';add(k,'diverse'if i<193 else 'brief')
        diverse[k]=dict(brief=i>=193,same_source=169<=i<193,votes=[1,1]if i<39 else None)
    assert len(vals)==1276
    return vals,panel,(closed,public,anchors,groups,feasible,slots,votes,diverse)
def official():
    pp=library(PAIR,'group_stats gap correct order_class',dict(math=math,EDGES=g.EDGES))
    n=dict(pp=pp,binom=binom,Counter=Counter,random=random,hard=ensure,np=np,math=math)
    p=library(PC/'src/panels.py','lower closed_gate public_gate pool_gate read_gate sign pair outcome score consensus cross',n)
    return p,pp,n
def same(e,v):
    if isinstance(e,dict)and isinstance(v,dict):
        assert set(e)==set(v),(list(e),list(v))
        for k in e:same(e[k],v[k])
    elif type(e)==type(v)==list:
        assert len(e)==len(v)
        for a,b in zip(e,v):same(a,b)
    elif isinstance(e,float):assert abs(e-v)<=5e-15,(e,v)
    else:assert e==v,(e,v)
def compare_bundle(p,ns):
    vals,panel,data=bundle()
    closed,pub,anchor,groups,feas,slots,votes,div=data
    labels={k:dict(source='anchor-'+k,winner=y)for k,y in anchor.items()}
    labels.update({k:dict(source=k)for k in vals if k not in labels and k not in div})
    # Mock the incumbent reader with in-memory maps only. Never initialize the upstream filesystem globals.
    frames={'/synthetic/private/labels.json':labels,
        '/synthetic/formal/blind-join.json':votes,'/synthetic/cohorts.json':{'feasible_pool_ids':feas},
        '/synthetic/judge-verify-then-score-20261206/public/truth.json':{'pool':[dict(id=x,slots=slots[x])for x in slots]}}
    ns.update({k:Path('/synthetic')for k in ['E','Q','SUP']})
    ns.update(dict(read=lambda x:frames[str(x)],closed_set=lambda:closed,public_set=lambda:pub,diverse=lambda:div,
        rows=lambda x:[dict(panel='pool',group=k,slots=pair,pair_id=key) for k,v in groups.items()for pair,key in v.items()]))
    output={}
    for case in ['full','gaps']:
        if case=='gaps':
            for i,(k,v)in enumerate(vals.items()):
                if i%11==1:v[0]=None
                elif i%7==0:v[0],v[1]=v[1],v[0]
                elif i%5==0:v[0]=dict(u=[3.,3.],Z=[.79,.98])
                elif i%13==8:v[0]=dict(u=[2.,4.],Z=[.7,.8])
        e,reads=g.eval_measure(vals,panel)
        prev={k:p.pair(*(x['u']if x else None for x in rows))for k,rows in vals.items()}
        same(prev,e)
        last=p.score(prev)
        now=g.reduce_all(e,*data)
        same(last,{k:now[k]for k in last if k!='content_only_route'}|{'content_only_route':p.outcome(*now['gates'])})
        assert (all(now['separate'])and all(c['pass_read']for c in reads.values()))==(case=='full')
        output[case]=dict(hash=idh(now),directions=2*len(e),passes_by_panel=now['separate'])
    return output
def test():
    hidden_cpu()
    p,pp,n=official()
    before=Counter()
    for panel,(n_cases,k) in g.FLOOR.items():
        for good in (k,k-1,n_cases):
            for z in ([.9]*(2*good),[.899]* (2*good),[.5]+[1.]*(2*good-1),[.49999]+[1.]*(2*good-1)):
                assert g.instrument(panel,n_cases,good,z)==p.read_gate(panel,n_cases,good,z)
                before['read']+=1
    for v in itertools.product((167,168,169),(83,84),(83,84),(41,42),(0,8,16)):
        vx=(*v[:-1],v[0]-100+v[-1],v[-1])
        assert g.cpass(*vx)==p.closed_gate(*vx)
        before['closed']+=1
    for v in itertools.product((60,61),(46,47),(140,141),(7,8),(0,.000001),(-.08,-.079999),(-.03,-.029999),(258,259),(54,55)):
        assert g.ppass(*v)==p.public_gate(*v)
        before['public']+=1
    for v in itertools.product((5,6),(157,158),(62,63,65),(12,13,14),(115,116),(77,78,80),(15,16,17),(28,29)):
        assert (g.spass(*v[:4]) and g.dpass(*v[4:]))==p.pool_gate(*v)
        before['pools']+=1
    rng=random.Random(7088)
    for _ in range(1024):
        m={k:rng.choice([-.3,.3,.01,-1.,0.,2.])for k in g.EDGES}
        tags=[dict(chars=rng.choice([30,2500,2501]),strip_sha=str(rng.randrange(5)),nonblank=rng.random()>.2)for _ in range(7)]
        tags[-1]['nonblank']=True
        same(pp.group_stats(m,tags),g.group_stats(m,tags));before['ranks']+=1
    q=library(PC/'drift-gate-2/src/dgstats.py','check_conditions pooled',dict(DOMAINS=('program','human'),must=ensure))
    for v in itertools.product((4,5),(3,4,5),(2,3),(-1,0),(2,3),(-3,-4)):
        fields=['gain','loss']+[m+'_'+j for m in ('same','correct','both_correct','both_wrong') for j in ('before','after','delta')]
        stats={d:dict.fromkeys(fields,0)for d in ['program','human']}
        stats['program'].update(zip(('loss','gain','same_delta','both_correct_delta','both_wrong_delta','compatible_delta'),v))
        assert all(q.check_conditions('endpoint',{},{},stats).values())==g.post(*v)
        before['monitor']+=1
    assert g.overall(True,True,False,True,True,True,True)=='STOP_SCIENTIFIC'
    assert g.overall(False,True,True,True,True,True,True)=='INCOMPLETE'
    assert g.overall(True,False,True,True,True,True,True)=='MODEL_INSTRUMENT_FAIL'
    assert g.overall(True,True,True,True,True,True,True)=='REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'
    e=compare_bundle(p,n)
    result=dict(synthetic_only=True,actual_panel_reads=0,source_hashes={str(k.relative_to(E)):v for k,v in SIGN.items()},
         rule_hash=hashfile(HERE_F/'panel_math.py'),verification=hashfile(Path(__file__)),
         synthetic_aggregate=e,by_test=before,tests=sum(before.values()),route_tests=4)
    write(V3/'checks/panels.json',result)
    print(compact(before),e['full']['passes_by_panel'])
if __name__=='__main__':test()
