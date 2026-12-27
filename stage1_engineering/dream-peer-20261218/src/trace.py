"""Secondary qualitative coding of prior notes, separate from marks, never used in selection."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import R,A,F,read,pin,seen,h,save,defaultdict,Counter
def dataset():
    pin(Path(__file__).resolve());pin(A/'CLAIM_PLAN.md')
    parts=defaultdict(list)
    for z in read(R/'checks/reason-hashes.json'):parts[z['root']].append(z['code'])
    select={k for k,w in parts.items() if w==['F','F']}
    joined={x['root']:x for x in read(R/'checks/joined.json') if x['arm']=='fresh_h' and x['root'] in select}
    assert len(select)==len(joined)==82
    walk=read(F/'run/walk.json')['visited'];votes=read(F/'run/votes.json')
    keep=set();targets=defaultdict(list);meta={}
    for i,r in joined.items():
        order=walk[i]['h']
        assert order[0]==r['top'][0]['key'] and votes[order[0]]==['N','N'] and votes[order[-1]]==['Y','Y']
        top={v['key'] for v in r['top']}
        for j,k in enumerate(order):
            if votes[k] not in (['Y','Y'],['N','N']):continue
            keep.add(k)
            if j:
                targets[order[0]].append(k)
                meta[k]=dict(grade=votes[k][0],top=k in top,position=j,root=i,first_N=(votes[k][0]=='N' and len(targets[order[0]])==1))
    notes=defaultdict(list)
    for step in range(1,8):
        key='q'+str(step)
        f=F/'private'/(key+'-map.json')
        if not f.exists():continue
        assignments=read(f);pack=read(F/'checks'/(key+'-pack.json'))
        assert pack['map_sha']==seen[str(f.relative_to(R.parent.parent))]
        for team,members in enumerate(pack['teams']):
            for name in members:
                bids=[(bid,x) for bid,(_,x) in assignments[name].items() if x in keep]
                if bids:
                    p=F/'review'/name;ret=read(p/'receipt.json');data=read(p/'votes.json')
                    assert ret['complete'] and ret['votes']==seen[str((p/'votes.json').relative_to(R.parent.parent))]
                    for bid,x in bids:
                        vote,why=data[bid]
                        assert vote==votes[x][team] and len(notes[x])==team
                        notes[x].append(why)
    assert all(len(notes[z])==2 for z in keep)
    rows=[]
    for first,options in sorted(targets.items(),key=lambda z:h('trace/20261218/'+z[0])):
        for x in sorted(options,key=lambda k:h('other/20261218/'+k)):
            rows.append((first,x,notes[first],notes[x],meta[x]))
    assert len(rows)==181
    return rows
def main():
    rows=dataset()
    if sys.argv[1]=='view':
        last=None
        for j in range(int(sys.argv[2]),int(sys.argv[3])):
            a,b,A0,B0,_=rows[j]
            if last!=a:print('•',' / '.join(A0))
            last=a;print(j,' / '.join(B0))
        return
    codes=[]
    for ln in pin(R/'checks/trace-codes.txt').decode().splitlines():
        if not ln:continue
        q,s=ln.split(' ',1)
        assert len(codes)==int(q)
        codes.extend(s.replace(' ',''))
    assert set(codes)<=set('RCTX') and len(codes)==len(rows)
    hashed=[]
    for j,(first,k,z,y,metadata) in enumerate(rows):
        hashed.append(dict(seq=j,first=first,key=k,old_rationale_hashes=list(map(h,z+y)),tag=codes[j],**metadata))
    save('checks/trace-hashes.json',hashed)
    gt=set(x['root'] for x in hashed if x['tag']=='C' and x['grade']=='Y')
    def sub(ll):
        unique={x['root'] for x in ll};rep={x['root'] for x in ll if x['tag']=='R'}
        return dict(questions=len(unique),answers=len(ll),tags=Counter(x['tag'] for x in ll),
                R_questions=len(rep),R_questions_overlap_C=len(rep&gt),C_questions_within=len(gt&unique))
    bad=[x for x in hashed if x['grade']=='N']
    good=[x for x in hashed if x['grade']=='Y']
    assert len(bad)==99 and len(good)==82 and all(x['top'] for x in good)
    result=dict(YY=sub(good),NN=sub(bad),NN_first=sub([x for x in bad if x['first_N']]),NN_top=sub([x for x in bad if x['top']]))
    save('checks/trace-summary.json',dict(results=result,pins=seen))
    print(result)
if __name__=='__main__':main()
