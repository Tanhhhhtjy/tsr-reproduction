"""Only the existing 216 rationales. Display is private; no prose, packet or answer in derived files."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import read,pin,seen,save,R,A,F,Counter,defaultdict,h
def notes():
    pin(Path(__file__).resolve());pin(A/'REASON_PLAN.md')
    selected={x['root'] for x in read(R/'checks/cue-pairs.json') if x['arm']=='fresh_h'}
    wanted={r['top'][0]['key']:r['root'] for r in read(R/'checks/joined.json') if r['root'] in selected and r['arm']=='fresh_h' and r['head']=='N'}
    assert len(wanted)==108
    pack=read(F/'checks/q1-pack.json');table=read(F/'private/q1-map.json')
    assert pack['map_sha']==seen[str(F.relative_to(R.parent.parent))+'/private/q1-map.json']
    data=[]
    for team,names in enumerate(pack['teams']):
        for name in names:
            ids=[(bid,d) for bid,d in table[name].items() if d[1] in wanted]
            if not ids:continue
            p=F/'review'/name;ret=read(p/'receipt.json');votes=read(p/'votes.json')
            assert ret['complete'] and ret['votes']==seen[str((p/'votes.json').relative_to(R.parent.parent))]
            for bid,(sid,key) in ids:
                g,why=votes[bid]
                assert g=='N' and sid==wanted[key]
                data.append((h('20261218/analysis-order/'+bid),sid,key,team,why))
    assert len(data)==216 and len({(v[1],v[3]) for v in data})==216
    return sorted(data)
def main():
    values=notes()
    if sys.argv[1]=='view':
        for j in range(int(sys.argv[2]),int(sys.argv[3])):print(j,values[j][-1])
        return
    codes=[]
    for line in pin(R/'checks/codes.txt').decode().splitlines():
        if not line:continue
        start,text=line.split(' ',1)
        assert int(start)==len(codes),start
        codes.extend(text.replace(' ','').strip())
    assert len(codes)==len(values) and set(codes)<=set('MFIQU')
    audit=defaultdict(dict);out=[]
    for j,(tag,sid,key,team,why) in enumerate(values):
        audit[sid][team]=codes[j]
        out.append(dict(seq=j,root=sid,key=key,team=team,reason_digest=h(why),code=codes[j]))
    pair={sid:dd[0]+dd[1] for sid,dd in audit.items()}
    ct=Counter(pair.values())
    fam={c:dict(both=ct[c+c],either=sum(c in s for s in pair.values()),reasons=codes.count(c)) for c in 'MFIQU'}
    combined={t:dict(both=sum(set(s)<=set(t) for s in pair.values()),either=sum(not set(s).isdisjoint(t) for s in pair.values())) for t in ('FI','MFI')}
    stats=dict(n=len(audit),codes=fam,combined=combined,joint=ct,same=sum(k[0]==k[1] for k in pair.values()))
    save('checks/reason-hashes.json',out)
    save('checks/reason-summary.json',dict(stats=stats,pins=seen))
    print(stats)
if __name__=='__main__':main()
