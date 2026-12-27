"""Check the linked 12 through packet fingerprints, old candidate pools and existing signed ballots."""
import json,hashlib,os,sys,collections
from pathlib import Path
assert sys.flags.isolated and __debug__ and not os.environ['CUDA_VISIBLE_DEVICES']
R=Path(__file__).resolve().parents[1];E=R.parent;C=R/'checks'
h=lambda b:hashlib.sha256(b.encode()if isinstance(b,str)else b).hexdigest()
Z=json.loads((C/'explicit.json').read_bytes());used={}
def read(stem,f,expected):
    a=E/('dream-'+stem+'-20261216')
    m=(a/'SHA256SUMS').read_bytes();assert h(m)==expected
    pin={y.removeprefix('./'):x for x,y in (v.split(maxsplit=1)for v in m.decode().splitlines())}
    data=(a/f).read_bytes();assert h(data)==pin[f]
    used[str((a/f).relative_to(E.parent))]=pin[f]
    return json.loads(data)
def old(f):return read('opportunity',f,'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3')
cfg=old('protocol.json')
supply=read('supply','rows.json','0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108')
m=read('pair-shift','inputs/mapping.json','e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2')
B=read('history-read','inputs/mapping.json','801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28')
seats=[];voted={}
for panel in cfg['teams']:
    out={}
    for who in panel:
        p=f'review/{who}/'
        rows=old(p+'packet.json');rec=old(p+'receipt.json');vs=old(p+'votes.json')
        assert rec['packet']==cfg['seats'][who]['sha256'] and rec['votes']==h((E/'dream-opportunity-20261216'/(p+'votes.json')).read_bytes())
        for v in rows:
            key=tuple(h(v[x])for x in ('question','left','right'))
            assert key not in out
            out[key]=vs[v['id']][0]
    seats.append(out)
def outcome(q,l,r):
    v=[]
    for t in seats:
        assert ((q,l,r)in t)!=((q,r,l)in t)
        z=t[(q,l,r)]if(q,l,r)in t else t[(q,r,l)]
        assert z!='X'
        v.append(0 if z in ('U','T')else 1 if ((q,l,r)in t)==(z[0]=='L')else -1)
    return '+'if v==[1,1]else'-'if v==[-1,-1]else'?'
oldindex={a['i']:a for a in Z['rows']}
unpicked={(v['i'],v['identity']):v for v in json.loads((C/'peers.json').read_bytes())if not v['selected']}
prior=json.loads((C/'peers.json').read_bytes())
chosen={t['i']:t for t in prior if t['selected']}
active={i for i in chosen if chosen[i]['mark']=='NN'and any(name==i and v['mark']=='YY' for (name,k),v in unpicked.items())}
assert len(active)==28
freq=collections.Counter();fate=collections.Counter()
for ii in active:
    k=str(ii);obj=supply[k]
    v=B[k]['selectedB'];b=next(a for a in obj['B'] if a['answer']==v)
    if b['votes']=='YY':freq['no_preselected_A']+=1;continue
    li=[(abs(row['L']-b['L']),j,row) for j,row in enumerate(obj['B']+obj['H'])if row['score']==5 and row.get('votes')=='YY']
    assert li
    _,idx,y=min(li)
    if idx<len(obj['B']):freq['prior_A_other_model']+=1;continue
    shaA=y['answer'];u=unpicked[ii,shaA];z=oldindex[ii]
    answers=dict(A=shaA,B=v,R=m[k]['R'],H=m[k]['H'])
    got={t:outcome(m[k]['q'],answers[t[0]],answers[t[1]])for t in ['HR','BR','AR','AB']}
    assert got==z['ballot']
    fate[''.join(got.values())]+=1;voted[ii]=got
    for metric,w in z['delta'].items():
        D=chosen[ii];t=(D['after'][metric]-u['after'][metric])-(D['before'][metric]-u['before'][metric])
        assert abs(t-w['S'])<1e-9 and abs(t+w['T']-w['D'])<1e-9
assert dict(freq)==Z['unavailable'] and fate==Z['transitions'] and voted.keys()==oldindex.keys()
for subset,items in [('all',list(voted)),('support',[i for i,t in voted.items()if t['AR']=='+'])]:
    w=Z[subset]
    for k,x in w['wins'].items():assert sum(voted[t][k]=='+'for t in items)==x
    for k,x in w['measures'].items():
        for q,n in x['count_positive'].items():assert sum(oldindex[i]['delta'][k][q]>0 for i in items)==n
out=dict(passed=True,judge_votes=len(voted)*8,linked=len(voted),sources_verified=len(used),pins=used,code=h(Path(__file__).read_bytes()))
p=C/'independent-explicit.json';v=(json.dumps(out,sort_keys=True,indent=1)+'\n').encode()
if not p.exists():p.write_bytes(v)
assert p.read_bytes()==v
print('verified',len(voted),'cases,',out['judge_votes'],'votes')
