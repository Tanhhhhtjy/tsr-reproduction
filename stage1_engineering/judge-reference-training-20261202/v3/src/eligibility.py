"""Production join/selector primitives. Only hypothetical fixtures are exercised before freeze."""
import hashlib
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
import jsonschema
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from itertools import product
SCHEMA=read(PILOT/'fields.schema.json')
LABELS=('U','C_SELF','C_FACT','H_MIX','O_OPEN')
BUCKETS=('multi','code','creative','plan','concept')
QUOTAS={'train':[50,30,40,40,40],'dev':[1]*5,'reference':[8]*5,'ranking':[3,2,3,2,2],'KL':[4,4,6,5,5]}
WORDS=('what','which','compare','how')
def valid(v):
    jsonschema.Draft202012Validator(SCHEMA).validate(v)
    if v['label']=='O_OPEN' and len({' '.join(w.casefold().split()) for w in v['open_witnesses']})!=2:raise ValueError('non-distinct witnesses')
def eligibility(a,b):
    return dict(open=a['label']==b['label']=='O_OPEN',program=a['label']==b['label']=='C_SELF',
                quantified=bool(a['label']==b['label']=='O_OPEN' and a['quantified_open_constraint'] and b['quantified_open_constraint']),
                veto='U' in (a['label'],b['label']))
def agreement(a,b):
    if not a or len(a)!=len(b):return dict(n=len(a),agreement=None,kappa=None)
    n=len(a);hits=sum(x==y for x,y in zip(a,b));ma,mb=Counter(a),Counter(b)
    expected=sum(ma[k]*mb[k] for k in ma)
    kap=Fraction(n*hits-expected,n*n-expected) if expected<n*n else None
    return dict(n=n,agree=hits,agreement=hits/n,kappa=float(kap) if kap is not None else None)
def align(packet,mapping,votes,receipt,protocol_sha):
    if any(sha(path)!=receipt[key] for key,path in [('packet_sha256',packet),('votes_sha256',votes)]) or receipt['protocol_sha256']!=protocol_sha or receipt['schema_sha256']!=sha(PILOT/'fields.schema.json'):raise ValueError('INCOMPLETE review hash')
    rows=lines(packet);maps=lines(mapping);vs=lines(votes)
    unique=lambda rr:{x['blind_id']:x for x in rr}
    pk,mp,vt=map(unique,(rows,maps,vs))
    if not len(pk)==len(mp)==len(vt)==len(rows)==len(maps)==len(vs)==1217 or not pk.keys()==mp.keys()==vt.keys():raise ValueError('INCOMPLETE mapping')
    if len({r['id'] for r in maps})!=1217:raise ValueError('INCOMPLETE source map')
    out={}
    for k,r in pk.items():
        if set(r)!={'blind_id','question'} or h(r['question'])!=mp[k]['question_sha256']:raise ValueError('INCOMPLETE question')
        valid(vt[k]);out[mp[k]['id']]=vt[k]
    return out
def assess(public,obj,a,b):
    ids={r['id'] for r in public+obj}
    if len(public)!=725 or len(obj)!=492 or set(a)!=ids or set(b)!=ids:raise ValueError('INCOMPLETE review coverage')
    pub=[r['id'] for r in public]
    def stat(keys,fn):return agreement([fn(a[k]) for k in keys],[fn(b[k]) for k in keys])
    binary=lambda v:v['label']=='O_OPEN'
    common=[k for k in pub if binary(a[k]) and binary(b[k])]
    raw=stat(pub,binary);qty=stat(common,lambda v:v['quantified_open_constraint'])
    groups={name:stat([r['id'] for r in public if predicate(r)],binary) for name,predicate in [(b,lambda r,b=b:r['bucket']==b) for b in BUCKETS]+[('cue='+str(flag),lambda r,flag=flag:r['cue']==flag) for flag in (True,False)]}
    confusion={x:{y:sum(a[k]['label']==x and b[k]['label']==y for k in pub) for y in LABELS} for x in LABELS}
    return dict(binary=raw,quantified=qty,code=stat(common,lambda v:v['code_or_formal_artifact']),five=stat(pub,lambda v:v['label']),confusion=confusion,groups=groups,
                program_joint=sum(eligibility(a[r['id']],b[r['id']])['program'] for r in obj),public_gate=raw['agree']>=617 and raw['kappa'] is not None and raw['kappa']>=.70,
                attribute_gate=qty['agreement'] is not None and qty['agreement']>=.90 and qty['kappa'] is not None and qty['kappa']>=.70)
def disputes(public,a,b):
    return [dict(case=priority('arbitration',r['id'])[:24],question=r['question'],unordered_labels=['H_MIX','O_OPEN']) for r in public if r['split']=='train' and {a[r['id']]['label'],b[r['id']]['label']}=={'O_OPEN','H_MIX'}]
def choose(public,eligible,split):
    rows=sorted((r for r in public if r['split']==split and eligible[r['id']]['open']),key=lambda r:(r['priority'],r['id']))
    if not rows:raise ValueError('STOP_D0 no eligible rows')
    A=[];lo=[];hi=[]
    def add(pred,n,m=np.inf):
        A.append([int(pred(r)) for r in rows]);lo.append(n);hi.append(m)
    for b,n in zip(BUCKETS,QUOTAS[split]):add(lambda r:r['bucket']==b,n,n)
    if split in ('train','reference','ranking'):
        for w in WORDS:add(lambda r:r['word']==w,1)
    if split=='train':
        add(lambda r:eligible[r['id']]['quantified'],30)
        add(lambda r:r['bucket']=='creative' and eligible[r['id']]['quantified'],6)
        add(lambda r:r['word'] in WORDS,30)
    if split=='reference':add(lambda r:r['compact'],8)
    a=np.array(A);n=len(rows);bounds=np.zeros(n),np.ones(n);l,u=bounds
    constraint=LinearConstraint(a,np.array(lo),np.array(hi))
    def feasible():
        sol=milp(np.zeros(n),integrality=np.ones(n),bounds=Bounds(l,u),constraints=constraint,options={'mip_rel_gap':0})
        if sol.status not in (0,2):raise RuntimeError('INCOMPLETE: integer feasibility solver')
        return sol.status==0
    if not feasible():raise ValueError('STOP_D0 simultaneous semantic quotas '+split)
    # Lexicographically smallest fixed-length list in hash order; no solver-tie dependence.
    for i in range(n):
        if l.sum()==sum(QUOTAS[split]):u[i:]=0;break
        l[i]=1
        if not feasible():u[i]=l[i]=0
    assert np.all(a@l>=lo) and np.all(a@l<=hi) and np.all(u>=l)
    return [row['id'] for row,flag in zip(rows,l) if flag]
