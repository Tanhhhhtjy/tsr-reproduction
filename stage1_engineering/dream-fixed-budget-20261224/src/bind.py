import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_local import *
from collections import Counter
from math import comb
FB='dream-fresh-20261216'; SB='dream-slots-20261221'; QB='dream-queue-20261223'; MB='dream-peer-20261218'
pins={};source={}
for folder,h in [(FB,'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'),(SB,'1205cc7cd9efb953ca881ae91bd5f34723639821101187a9bc67c358260a33f2'),(QB,'fdb2650430f02fd19ac447501e18abfc8a11a558dafb1362e641fe8983701049'),(MB,'29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9')]:
    mf=E/folder/'SHA256SUMS';assert sha(mf)==h
    pins[folder+'/SHA256SUMS']=h
    source[folder]={str(Path(row[66:])):row[:64]for row in mf.read_text().splitlines()}
def read(folder,s):
    rel=s+'.json';p=E/folder/rel
    assert sha(p)==source[folder][rel]
    pins[str(p.relative_to(E))]=sha(p)
    return json.loads(p.read_bytes())
old={r['root']:r for r in read(MB,'checks/mix-rows')}
q={r['hash']:r for r in read(QB,'checks/decks')}
items=read(SB,'checks/paired-slots');bind=read(SB,'checks/binding')
assert bind['matched_seed_input_bytes']and bind['all_stopped']and bind['draws']==3213 and bind['roots']==len(items)==459
assert sha(E/SB/'checks/paired-slots.json')==bind['rows']
v=read(FB,'checks/ballots');pre=read(FB,'checks/preblind')
ban=set(v['all_risk']);assert len(ban)==21
o=read(FB,'run/order');votes=read(FB,'run/votes');w=read(FB,'run/walk')['visited']
assert sha(E/FB/'run/votes.json')==v['vote_map']and sha(E/FB/'run/order.json')==pre['order'] and sha(E/FB/'run/walk.json')==v['walk']
assert set(old)==set(o)-ban==set(i['root']for i in items)
raw={(z['root'],z['arm'],z['slot']):z for z in read(FB,'run/slots')if z['root'] in old}
assert len(raw)==6426
def empties(h,t):return sum(comb(7-h,k)*comb(7-t,7-k) for k in (3,4))
def state(n,f,r,tier):
    # A: condition on exact first-winner status; B and B2: only success/non-success, n and f.
    if not r:return '0'
    if tier=='A':return str(n)+('y' if r==1 else 'n')
    return str(n)+'t'+str(f)
seen=set();rows=[];dist=Counter(); totals=Counter()
for rec in items:
    k=rec['root'];id=dh(k.encode())
    arms=[]
    for a,side in [('h','H'),('b','T')]:
        slots=rec[a]['slots'];assert [s['slot']for s in slots]==list(range(7))
        active=[]
        for s in slots:
            orig=raw[k,a,s['slot']]
            assert all(orig[f]==s[f] for f in ('key','chars','excluded'))
            if s['excluded']:continue
            assert s['key'] not in seen
            seen.add(s['key']);active.append(s)
        asc=[s['key'] for s in active]
        n=len(active);f=sum(s['score']==5 for s in active)
        assert f or not n
        seq=o[k][a]['order']; pos=w[k][a]
        assert set(seq)==set(asc) and len(seq)==n and pos==seq[:len(pos)]
        assert len(seq)==len(set(seq)) and seq[1:]==sorted(seq[1:],key=lambda t:dh(f'dream-fresh-extra/{a}/{k}/{t}'.encode()))
        if n:assert seq[0]==next(s['key'] for s in active if s['score']==5)
        assert all(p not in votes for p in seq[len(pos):])
        flags=[votes[x].count('Y')for x in pos]
        assert all(len(votes[x])==2 and set(votes[x])<=set('YNU') for x in pos)
        j=len(pos)if flags and flags[-1]==2 else 0
        assert 2 not in flags[:-1] and (j or len(pos)==n)
        assert q[id][side]==dict(flags=flags,first_ok=j,n=n,all5=f==n)
        arms.append((n,f,j))
        totals.update({side+'_legal':n,side+'_read':len(pos),side+'_unread':n-len(pos),side+'_hit':int(j>0)})
    n,f,j=arms[0];s,g,l=arms[1]
    dist[str(int(j>0))+str(int(l>0))]+=1
    worst=2450-empties(int(j>0),int(l>0))
    best=2450-empties(n+1-j if j else 0,s+1-l if l else 0)
    assert [worst,best]==old[k]['C']
    code={z:','.join(state(*a,z)for a in arms)for z in ('A','B')}
    rows.append(dict(id=id,ht=arms,group=code,ranks=[j,l],bounds=[worst,best]))
assert len(seen)==5592 and len({r['id'] for r in rows})==len(rows)==459
assert dist=={'00':125,'10':44,'01':23,'11':267}
assert totals==dict(H_legal=2938,T_legal=2654,H_read=1553,T_read=1389,H_hit=311,T_hit=290,H_unread=1385,T_unread=1265)
design={v:sorted(set(r['group'][v] for r in rows))for v in ('A','B')}
a=save('checks/design.json',design);b=save('checks/rows.json',rows)
out=dict(margins=dist,counts=totals,pins=pins,bounds=[sum(z['bounds'][j]for z in rows)for j in [0,1]],denominator=2450,rows=b,design=a,
         decision=sha(A/'DECISION.md'),script=sha(Path(__file__)),passed=True)
print(save('checks/binding.json',out),dist,totals,[(k,len(v))for k,v in design.items()],out['bounds'])
